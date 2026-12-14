import argparse
import asyncio
import pathlib
import sys

from playwright.async_api import async_playwright

from export_svg import launch_chromium

SMALLEST_READABLE_FONT_PX = 12
PAGE_MARGIN_PX = 8

FIND_UNREADABLE_LABELS = """
(smallestFont) => {
  const svg = document.querySelector('svg');
  const frame = svg.getBoundingClientRect();
  const labels = [];
  const walker = document.createTreeWalker(svg, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode;
    const words = node.textContent.trim();
    if (!words) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    let box = range.getBoundingClientRect();
    if (box.width === 0 || box.height === 0) box = node.parentElement.getBoundingClientRect();
    if (box.width === 0 || box.height === 0) continue;
    labels.push({ words, box, owner: node.parentElement });
  }

  const overlapArea = (a, b) => {
    const width = Math.min(a.right, b.right) - Math.max(a.left, b.left);
    const height = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    return width > 1 && height > 1 ? width * height : 0;
  };
  const isPainted = (color) => color && color !== 'none' && color !== 'transparent' && !/rgba\\(.*,\\s*0\\)$/.test(color);
  const hasOwnBackground = (element) => {
    for (let e = element; e && e !== svg; e = e.parentElement) {
      if (isPainted(getComputedStyle(e).backgroundColor)) return true;
    }
    return false;
  };
  const lineUnder = (label) => {
    if (hasOwnBackground(label.owner)) return null;
    const { box } = label;
    for (let x = box.left + 1; x < box.right; x++) {
      for (let y = box.top + 1; y < box.bottom; y++) {
        for (const element of document.elementsFromPoint(x, y)) {
          if (!svg.contains(element) || element === svg) continue;
          if (element.contains(label.owner) || label.owner.contains(element)) continue;
          const style = getComputedStyle(element);
          if (style.visibility === 'hidden') continue;
          const shape = ['line', 'path', 'polyline', 'rect', 'ellipse', 'circle', 'polygon'].includes(element.tagName);
          if (!shape) continue;
          if (isPainted(style.fill) && element.tagName !== 'line' && element.tagName !== 'polyline') break;
          if (isPainted(style.stroke)) return { x: Math.round(x - frame.left), y: Math.round(y - frame.top) };
        }
      }
    }
    return null;
  };

  const problems = [];
  labels.forEach((label, index) => {
    const fontSize = parseFloat(getComputedStyle(label.owner).fontSize);
    if (fontSize < smallestFont) problems.push(`작은 글자: "${label.words}" ${fontSize}px`);
    const { box } = label;
    if (box.left < frame.left - 1 || box.top < frame.top - 1 || box.right > frame.right + 1 || box.bottom > frame.bottom + 1)
      problems.push(`그림 밖으로 나간 글자: "${label.words}"`);
    for (const other of labels.slice(index + 1)) {
      if (other.owner === label.owner) continue;
      if (overlapArea(box, other.box)) problems.push(`겹친 글자: "${label.words}" 와 "${other.words}"`);
    }
    const crossing = lineUnder(label);
    if (crossing) problems.push(`선에 걸린 글자: "${label.words}" (x=${crossing.x}, y=${crossing.y})`);
  });
  return { labels: labels.length, problems, width: Math.ceil(frame.width), height: Math.ceil(frame.height) };
}
"""


def page_showing(svg: str) -> str:
    return f'<html><body style="margin:{PAGE_MARGIN_PX}px;background:#fff">{svg}</body></html>'


async def check(svg_file: pathlib.Path, png_file: pathlib.Path) -> dict:
    async with async_playwright() as p:
        browser = await launch_chromium(p)
        page = await browser.new_page(viewport={"width": 1600, "height": 1200})
        await page.set_content(page_showing(svg_file.read_text()))
        await page.wait_for_selector("svg")
        found = await page.evaluate(FIND_UNREADABLE_LABELS, SMALLEST_READABLE_FONT_PX)
        await page.set_viewport_size(
            {"width": found["width"] + 2 * PAGE_MARGIN_PX, "height": found["height"] + 2 * PAGE_MARGIN_PX}
        )
        await page.screenshot(path=str(png_file), full_page=True)
        await browser.close()
    return found


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Render an SVG picture to a PNG and list labels that are too small, overlapping, crossed by a line, or outside the picture."
    )
    parser.add_argument("svg", type=pathlib.Path)
    parser.add_argument("png", type=pathlib.Path)
    args = parser.parse_args()
    found = asyncio.run(check(args.svg, args.png))
    for problem in found["problems"]:
        print(problem)
    print(f"그린 모습: {args.png}")
    print(f"글자 {found['labels']}개 가운데 읽기 어려운 자리: {len(found['problems'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
