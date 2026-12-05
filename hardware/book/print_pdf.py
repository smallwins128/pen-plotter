"""Print a build book to an A4-landscape PDF, one page per step: the Python twin of print_pdf.js (same page CSS).

    python3 hardware/book/print_pdf.py hardware/book/frame_book.html "hardware/book/<date> Etch Frame Build Book.pdf"
    python3 hardware/book/print_pdf.py --png DIR book.html      # also a PNG per page, for checking

Uses frame_render.launch(): Playwright's Chromium, $BOOK_CHROME, /opt/pw-browsers/chromium or local Chrome.
"""
import pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from frame_render import launch  # noqa: E402

CSS = """@page{size:A4 landscape;margin:0}
html,body{margin:0;padding:0;background:#fff}
svg.page{display:block;width:297mm;height:210mm;page-break-after:always;break-after:page}"""


def main(argv):
    png_dir = None
    if argv[:1] == ["--png"]:
        png_dir, argv = pathlib.Path(argv[1]), argv[2:]
    src = pathlib.Path(argv[0])
    out = pathlib.Path(argv[1]) if len(argv) > 1 else src.with_suffix(".pdf")
    svgs = re.findall(r'<svg class="page"[\s\S]*?</svg>', src.read_text())
    html = f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{chr(10).join(svgs)}</body></html>'
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = launch(pw)
        p = b.new_page()
        p.set_content(html, wait_until="load")
        p.pdf(path=str(out), format="A4", landscape=True, print_background=True, margin=dict(top="0", right="0", bottom="0", left="0"))
        if png_dir:
            png_dir.mkdir(parents=True, exist_ok=True)
            p.set_viewport_size({"width": 1485, "height": 1050})
            for i, s in enumerate(svgs):
                p.set_content(f'<html><body style="margin:0">{s.replace("<svg ", "<svg width=1485 height=1050 ", 1)}</body></html>')
                p.screenshot(path=str(png_dir / f"p{i + 1:02d}.png"))
        b.close()
    print(len(svgs), "pages ->", out)


if __name__ == "__main__":
    main(sys.argv[1:])
