import argparse
import asyncio
import html
import json
import pathlib
import re
import sys

from playwright.async_api import async_playwright

VIEWER = "https://viewer.diagrams.net/js/viewer-static.min.js"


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
    view_box = f'viewBox="0 0 {width.group(1)} {height.group(1)}" width="100%" style="max-width:{width.group(1)}px;height:auto"'
    return svg.replace("<svg", f"<svg {view_box}", 1)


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
        page = await browser.new_page(viewport={"width": 1600, "height": 1200})
        await page.set_content(viewer_page(source.read_text()))
        await page.wait_for_selector(".mxgraph svg", timeout=30000)
        await page.wait_for_timeout(1500)
        svg = await page.eval_on_selector(
            ".mxgraph svg",
            "s => { s.setAttribute('xmlns','http://www.w3.org/2000/svg'); return new XMLSerializer().serializeToString(s) }",
        )
        await browser.close()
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
