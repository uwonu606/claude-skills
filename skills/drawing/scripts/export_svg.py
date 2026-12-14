import argparse
import asyncio
import html
import json
import pathlib
import re
import sys

from playwright.async_api import async_playwright

VIEWER = "https://viewer.diagrams.net/js/viewer-static.min.js"
WIDEST_DRAWING = 8000
LIGHT_BACKGROUND = "color-scheme: light; background-color: #ffffff"


def viewer_page(drawio_xml: str) -> str:
    config = json.dumps({"xml": drawio_xml, "highlight": "none", "nav": False, "toolbar": "", "resize": True})
    return (
        '<html><body style="margin:0;background:#fff">'
        f'<div class="mxgraph" data-mxgraph="{html.escape(config)}"></div>'
        f'<script src="{VIEWER}"></script></body></html>'
    )


def make_inline_ready(svg: str) -> str:
    width = re.search(r"min-width:\s*([\d.]+)px", svg)
    height = re.search(r"min-height:\s*([\d.]+)px", svg)
    if not (width and height):
        return svg
    svg = re.sub(r'\sstyle="[^"]*"', "", svg, count=1)
    view_box = f'viewBox="0 0 {width.group(1)} {height.group(1)}" width="{width.group(1)}" height="{height.group(1)}"'
    return svg.replace("<svg", f'<svg {view_box} style="{LIGHT_BACKGROUND}"', 1)


def rendered_scale(svg: str) -> float:
    scale = re.search(r"scale\(([\d.]+)\)", svg)
    return float(scale.group(1)) if scale else 1.0


def installed_chromium_builds() -> list[pathlib.Path]:
    cache = pathlib.Path.home() / ".cache" / "ms-playwright"
    patterns = ["chromium_headless_shell-*/*/chrome-headless-shell", "chromium-*/*/chrome"]
    return sorted((path for pattern in patterns for path in cache.glob(pattern)), reverse=True)


async def launch_chromium(p):
    try:
        return await p.chromium.launch()
    except Exception:
        for executable in installed_chromium_builds():
            try:
                return await p.chromium.launch(executable_path=str(executable))
            except Exception:
                continue
        raise


async def export(source: pathlib.Path, target: pathlib.Path) -> None:
    async with async_playwright() as p:
        browser = await launch_chromium(p)
        page = await browser.new_page(viewport={"width": WIDEST_DRAWING, "height": 1200})
        await page.set_content(viewer_page(source.read_text()))
        await page.wait_for_selector(".mxgraph svg", timeout=30000)
        await page.wait_for_timeout(1500)
        svg = await page.eval_on_selector(
            ".mxgraph svg",
            "s => { s.setAttribute('xmlns','http://www.w3.org/2000/svg'); return new XMLSerializer().serializeToString(s) }",
        )
        await browser.close()
    if rendered_scale(svg) < 1:
        raise SystemExit(
            f"{source}: 그림이 {WIDEST_DRAWING}px 보다 넓어서 {rendered_scale(svg):.2f}배로 줄어든다. 그림을 좁혀 다시 그린다"
        )
    target.write_text(make_inline_ready(svg))


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a .drawio file with the diagrams.net viewer and save an SVG that can be inlined in HTML.")
    parser.add_argument("drawio", type=pathlib.Path)
    parser.add_argument("svg", type=pathlib.Path)
    args = parser.parse_args()
    asyncio.run(export(args.drawio, args.svg))
    print(args.svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
