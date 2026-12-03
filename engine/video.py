#!/usr/bin/env python3
"""Video pipeline: raw talking-head/voiceover footage -> 9:16 draft for human review.

Steps (each reliable and non-destructive; originals are never modified):
  1. probe      ffprobe metadata
  2. audio      EBU R128 loudness normalization to -14 LUFS (social standard)
  3. transcribe faster-whisper -> SRT (only if a model is available; else supply --srt)
  4. silences   detect gaps >= --min-silence; cut ONLY those gaps (no words removed)
  5. reframe    scale/crop to 1080x1920
  6. captions   burn SRT (re-timed after silence cuts) in brand style
  7. thumbnail  frame grab at --thumb-at seconds
Output is a DRAFT. A human must review it before status moves to OWNER_REVIEW_FINAL.

Usage:
  python3 engine/video.py raw-footage/C01-V01.mp4 --id C01-V01 [--srt transcripts/C01-V01.srt]
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"command failed: {' '.join(cmd[:4])}...\n{r.stderr[-1500:]}")
    return r


def probe(src):
    r = run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(src)])
    return json.loads(r.stdout)


def detect_silences(src, noise_db, min_s):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af", f"silencedetect=noise={noise_db}dB:d={min_s}",
                        "-f", "null", "-"], capture_output=True, text=True)
    out, start = [], None
    for kind, val in re.findall(r"silence_(start|end): ([\d.]+)", r.stderr):  # events in order
        if kind == "start":
            start = float(val)
        elif start is not None:
            out.append((start, float(val))); start = None
    return out


def keep_segments(duration, silences, pad):
    """Speech segments to keep. Each silence is shortened by `pad` on both sides so word edges are never clipped."""
    keep, cur = [], 0.0
    for s, e in silences:
        cut_s, cut_e = s + pad, e - pad
        if cut_e - cut_s <= 0.05:
            continue
        if cut_s > cur:
            keep.append((cur, cut_s))
        cur = cut_e
    if cur < duration:
        keep.append((cur, duration))
    return keep


def safe_srt(p):
    """ffmpeg's subtitles filter breaks on paths with : , ' or spaces. Copy to a plain temp path."""
    import tempfile
    dst = Path(tempfile.gettempdir()) / ("pl_" + re.sub(r"[^A-Za-z0-9_.-]", "_", p.name))
    dst.write_bytes(Path(p).read_bytes())
    return str(dst)


def srt_time(t):
    h, rem = divmod(max(t, 0), 3600); m, s = divmod(rem, 60)
    return f"{int(h):02}:{int(m):02}:{int(s):02},{int(round((s % 1) * 1000)) % 1000:03}"


def parse_srt(text):
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = block.strip().splitlines()
        if len(lines) < 3:
            continue
        a, b = lines[1].split(" --> ")
        conv = lambda x: sum(float(p) * f for p, f in zip(x.replace(",", ".").split(":"), (3600, 60, 1)))
        out.append((conv(a), conv(b), " ".join(lines[2:])))
    return out


def remap(t, keep):
    """Map an original timestamp onto the cut timeline. Times inside removed gaps snap to the next kept segment."""
    acc = 0.0
    for s, e in keep:
        if t < s:
            return acc
        if t <= e:
            return acc + (t - s)
        acc += e - s
    return acc


def write_srt(cues, path):
    path.write_text("\n".join(f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{txt}\n" for i, (a, b, txt) in enumerate(cues, 1)),
                    encoding="utf-8")


def chunk(cues, max_words=4):
    """Split long caption cues into short on-screen chunks, timing each by its share of characters."""
    out = []
    for a, b, text in cues:
        words = text.split()
        groups = [words[i:i + max_words] for i in range(0, len(words), max_words)] or [[]]
        total = sum(len(" ".join(g)) for g in groups) or 1
        t = a
        for g in groups:
            d = (b - a) * len(" ".join(g)) / total
            out.append((t, t + d, " ".join(g))); t += d
    return out


def transcribe(src, out_srt, model_name):
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel(model_name, device="cpu", compute_type="int8")
    except Exception as e:  # model download blocked or package missing
        return f"transcription unavailable ({type(e).__name__}); supply --srt"
    segs, _ = model.transcribe(str(src), vad_filter=True)
    write_srt([(s.start, s.end, s.text.strip()) for s in segs], out_srt)
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("src"); p.add_argument("--id", required=True)
    p.add_argument("--srt", help="existing transcript (SRT) of the RAW footage")
    p.add_argument("--model", default="small.en")
    p.add_argument("--noise", type=float, default=-35); p.add_argument("--min-silence", type=float, default=0.9)
    p.add_argument("--mode", choices=["crop", "pad", "blur"], default="crop",
                   help="crop: fill 9:16 (vertical/talking head). pad or blur: keep full frame (whiteboard, screen recordings)")
    p.add_argument("--words", type=int, default=4, help="max words per caption chunk")
    p.add_argument("--pad", type=float, default=0.12); p.add_argument("--thumb-at", type=float, default=1.0)
    p.add_argument("--no-cut", action="store_true", help="skip silence removal")
    a = p.parse_args()

    src = Path(a.src)
    edit = ROOT / "editing" / a.id; edit.mkdir(parents=True, exist_ok=True)
    for d in ("transcripts", "final-videos", "thumbnails"):
        (ROOT / d).mkdir(exist_ok=True)
    log = {"id": a.id, "src": str(src), "warnings": []}

    info = probe(src)
    duration = float(info["format"]["duration"])
    has_audio = any(s["codec_type"] == "audio" for s in info["streams"])
    log["duration_in"] = round(duration, 2)

    # transcript of RAW footage
    raw_srt = ROOT / "transcripts" / f"{a.id}.raw.srt"
    if a.srt:
        raw_srt.write_text(Path(a.srt).read_text(encoding="utf-8"), encoding="utf-8")
    elif has_audio:
        w = transcribe(src, raw_srt, a.model)
        if w:
            log["warnings"].append(w)

    # silence removal (only gaps; never words)
    silences = [] if (a.no_cut or not has_audio) else detect_silences(src, a.noise, a.min_silence)
    keep = keep_segments(duration, silences, a.pad) if silences else [(0.0, duration)]
    log["silences_removed"] = len(keep) - 1 if silences else 0

    select = "+".join(f"between(t,{s:.3f},{e:.3f})" for s, e in keep)
    frame = {
        "crop": "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        "pad": "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=0x0F1B2D",
        "blur": "split[bg][fg];[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30[bg2];"
                "[fg]scale=1080:1920:force_original_aspect_ratio=decrease[fg2];[bg2][fg2]overlay=(W-w)/2:(H-h)/2",
    }[a.mode]
    # fps=30 first: phone footage is variable frame rate, and select/setpts needs constant frames to stay in sync
    vf = f"fps=30,select='{select}',setpts=N/FRAME_RATE/TB,{frame},setsar=1"
    af = f"aselect='{select}',asetpts=N/SR/TB,loudnorm=I=-14:TP=-1.5:LRA=11"

    cut = edit / "cut.mp4"
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-vf", vf]
    cmd += (["-af", af] if has_audio else ["-an"])
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(cut)]
    run(cmd)

    final = ROOT / "final-videos" / f"{a.id}.draft.mp4"
    if raw_srt.exists():
        cues = [(remap(s, keep), remap(e, keep), t) for s, e, t in parse_srt(raw_srt.read_text(encoding="utf-8"))]
        cues = chunk([(s, e, t) for s, e, t in cues if e - s > 0.05], a.words)
        cut_srt = ROOT / "transcripts" / f"{a.id}.srt"
        write_srt(cues, cut_srt)
        style = ("FontName=Inter,FontSize=13,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&H002D1B0F,"
                 "BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=110")
        run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(cut), "-vf",
             f"subtitles=filename={safe_srt(cut_srt)}:force_style='{style}'", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-c:a", "copy", str(final)])
        log["captions"] = str(cut_srt.relative_to(ROOT))
    else:
        final.write_bytes(cut.read_bytes())
        log["warnings"].append("no transcript: exported without captions")

    thumb = ROOT / "thumbnails" / f"{a.id}.frame.jpg"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", str(min(a.thumb_at, duration / 2)), "-i", str(final),
         "-frames:v", "1", "-q:v", "2", str(thumb)])

    out = probe(final)
    v = next(s for s in out["streams"] if s["codec_type"] == "video")
    log.update(duration_out=round(float(out["format"]["duration"]), 2), resolution=f"{v['width']}x{v['height']}",
               final=str(final.relative_to(ROOT)), thumbnail_frame=str(thumb.relative_to(ROOT)),
               next_step="HUMAN REVIEW: watch the full draft, check every caption against the audio, then set status OWNER_REVIEW_FINAL")
    (edit / "log.json").write_text(json.dumps(log, indent=2))
    print(json.dumps(log, indent=2))


if __name__ == "__main__":
    main()
