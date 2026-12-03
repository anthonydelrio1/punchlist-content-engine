#!/usr/bin/env python3
"""Render branded graphics (cover/thumbnail 1080x1920, carousel slides 1080x1350, story 1080x1920) to PNG.

Spec file (JSON):
  {"id": "C01-C1", "type": "carousel", "slides": [{"kicker": "...", "title": "...", "body": "..."}, ...]}
  {"id": "C01-V01", "type": "cover", "title": "THE $300 LEAD IS CHEAPER", "kicker": "Cost per signed job", "photo": "thumbnails/C01-V01.frame.jpg"}

Usage: python3 engine/render.py templates/specs/C01-V01.json
Brand tokens live in brand/tokens.json (PROVISIONAL until the owner supplies logo, colors, fonts).
"""
import base64, html, json, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SIZES = {"cover": (1080, 1920), "story": (1080, 1920), "carousel": (1080, 1350)}


def esc(s):
    return html.escape(s or "").replace("\n", "<br>")


def page(tok, kind, slide, idx, total, photo_uri):
    w, h = SIZES[kind]
    bg = f"background:linear-gradient(180deg,rgba(15,27,45,.15) 30%,rgba(15,27,45,.92) 72%),url('{photo_uri}') center/cover;" if photo_uri else f"background:{tok['navy']};"
    counter = f"<div class=count>{idx}/{total}</div>" if kind == "carousel" else ""
    swipe = "<div class=swipe>Swipe →</div>" if kind == "carousel" and idx < total else ""
    title_size = 118 if kind != "carousel" else 84
    return f"""<!doctype html><html><head><meta charset=utf-8><style>
*{{margin:0;box-sizing:border-box}} body{{width:{w}px;height:{h}px;{bg}color:{tok['paper']};font-family:{tok['font']};
display:flex;flex-direction:column;justify-content:flex-end;padding:96px 84px {"260px" if kind!="carousel" else "110px"};position:relative}}
.brand{{position:absolute;top:72px;left:84px;font-weight:800;letter-spacing:.08em;font-size:28px;text-transform:uppercase}}
.brand span{{color:{tok['accent']}}}
.count{{position:absolute;top:72px;right:84px;font-size:28px;opacity:.7}}
.kicker{{display:inline-block;align-self:flex-start;background:{tok['accent']};color:{tok['navy']};font-weight:800;font-size:30px;
padding:10px 18px;border-radius:6px;text-transform:uppercase;letter-spacing:.04em;margin-bottom:28px}}
h1{{font-size:{title_size}px;line-height:1.02;font-weight:900;letter-spacing:-.02em;text-transform:{"uppercase" if kind!="carousel" else "none"}}}
p{{font-size:42px;line-height:1.3;margin-top:30px;opacity:.92;max-width:900px}}
.swipe{{position:absolute;bottom:56px;right:84px;font-size:28px;opacity:.7}}
.bar{{position:absolute;left:0;bottom:0;height:14px;width:100%;background:{tok['accent']}}}
</style></head><body><div class=brand>Punch List <span>Media</span></div>{counter}
{f"<div class=kicker>{esc(slide.get('kicker'))}</div>" if slide.get('kicker') else ""}
<h1>{esc(slide.get('title'))}</h1>{f"<p>{esc(slide.get('body'))}</p>" if slide.get('body') else ""}{swipe}<div class=bar></div></body></html>"""


def render(spec_path):
    spec = json.loads(Path(spec_path).read_text())
    tok = json.loads((ROOT / "brand/tokens.json").read_text())
    kind = spec["type"]
    slides = spec.get("slides") or [spec]
    photo_uri = None
    if spec.get("photo") and (ROOT / spec["photo"]).exists():
        photo_uri = "data:image/jpeg;base64," + base64.b64encode((ROOT / spec["photo"]).read_bytes()).decode()
    outdir = ROOT / ("carousels" if kind == "carousel" else "thumbnails")
    outdir.mkdir(exist_ok=True)
    w, h = SIZES[kind]
    written = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": w, "height": h})
        for i, s in enumerate(slides, 1):
            pg.set_content(page(tok, kind, s, i, len(slides), photo_uri if i == 1 else None))
            pg.wait_for_timeout(150)
            name = f"{spec['id']}-{i:02}.png" if kind == "carousel" else f"{spec['id']}.{kind}.png"
            pg.screenshot(path=str(outdir / name))
            written.append(str((outdir / name).relative_to(ROOT)))
        b.close()
    print("\n".join(written))
    return written


if __name__ == "__main__":
    for sp in sys.argv[1:]:
        render(sp)
