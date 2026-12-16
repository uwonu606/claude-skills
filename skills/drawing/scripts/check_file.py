import argparse
import base64
import re
import sys
import urllib.parse
import zlib
import xml.etree.ElementTree as ET
from pathlib import Path

SVG_NAMESPACE = "http://www.w3.org/2000/svg"
NOT_DRAWN = {"defs", "title", "desc", "style", "metadata", "script"}
NOT_WORDS = {"style", "script"}
NAMED_COLORS = {"white": (255, 255, 255), "black": (0, 0, 0)}
SVG_FRAGMENT = re.compile(r"image=data:image/svg\+xml,([^;]+)")
OUTSIDE_SOURCE = re.compile(r"^\s*(https?:)?//", re.IGNORECASE)
OUTSIDE_IN_STYLE = re.compile(r"url\(\s*['\"]?\s*(https?:)?//|@import", re.IGNORECASE)


def local_name(tag):
    return tag.rsplit("}", 1)[-1]


def number(value):
    match = re.fullmatch(r"\s*([\d.]+)\s*(px)?\s*", value or "")
    return float(match.group(1)) if match else None


def style_value(element, name):
    for declaration in (element.get("style") or "").split(";"):
        key, _, value = declaration.partition(":")
        if key.strip() == name:
            return value.strip()
    return element.get(name)


def rgb(color):
    color = (color or "").strip().lower()
    if color in NAMED_COLORS:
        return NAMED_COLORS[color]
    hex_match = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", color)
    if hex_match:
        digits = hex_match.group(1)
        if len(digits) == 3:
            digits = "".join(d * 2 for d in digits)
        return tuple(int(digits[i : i + 2], 16) for i in (0, 2, 4))
    rgb_match = re.fullmatch(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(,\s*[\d.]+\s*)?\)", color)
    if rgb_match:
        return tuple(int(rgb_match.group(i)) for i in (1, 2, 3))
    return None


def is_painted(color):
    color = (color or "").strip().lower()
    return bool(color) and color not in ("none", "transparent") and not re.search(r",\s*0(\.0*)?\s*\)$", color)


def is_dark(color):
    channels = rgb(color)
    return channels is not None and (0.299 * channels[0] + 0.587 * channels[1] + 0.114 * channels[2]) < 128


def background_color(root, width, height):
    own = style_value(root, "background-color") or style_value(root, "background")
    if is_painted(own):
        return own
    for child in root:
        if local_name(child.tag) in NOT_DRAWN:
            continue
        if local_name(child.tag) != "rect":
            return None
        fill = style_value(child, "fill")
        if not is_painted(fill):
            return None
        starts_at_corner = (number(child.get("x", "0")) or 0) <= 0 and (number(child.get("y", "0")) or 0) <= 0
        covers = all(
            child.get(side, "").strip() == "100%" or (number(child.get(side)) or 0) >= size
            for side, size in (("width", width), ("height", height))
        )
        return fill if starts_at_corner and covers else None
    return None


def drawing_problems(root):
    problems = []
    if local_name(root.tag) != "svg" or not root.tag.startswith("{" + SVG_NAMESPACE + "}"):
        problems.append(f"xmlns 가 {SVG_NAMESPACE} 인 <svg> 가 아니다")
    view_box = [number(part) for part in (root.get("viewBox") or "").replace(",", " ").split()]
    if len(view_box) != 4 or None in view_box or view_box[2] <= 0 or view_box[3] <= 0:
        problems.append("viewBox 가 '0 0 <폭> <높이>' 가 아니다")
        view_box = None
    width, height = number(root.get("width")), number(root.get("height"))
    if width is None or height is None:
        problems.append("width·height 가 px 로 적혀 있지 않다")
    elif view_box and (abs(width - view_box[2]) > 0.5 or abs(height - view_box[3]) > 0.5):
        problems.append(f"width·height({width:g}×{height:g})가 viewBox 의 폭·높이({view_box[2]:g}×{view_box[3]:g})와 다르다")
    if width is not None and height is not None:
        color = background_color(root, width, height)
        if color is None:
            problems.append("바탕색이 없다: <svg> 의 background-color 도, 그림 전체를 덮는 첫 사각형도 없다")
        elif is_dark(color):
            problems.append(f"바탕색이 어둡다: {color}")
    for element in root.iter():
        for name, value in element.attrib.items():
            if local_name(name) in ("href", "src") and OUTSIDE_SOURCE.match(value):
                problems.append(f"파일 밖에서 가져온다: <{local_name(element.tag)}> {value}")
        if OUTSIDE_IN_STYLE.search(element.get("style") or "") or (
            local_name(element.tag) == "style" and OUTSIDE_IN_STYLE.search(element.text or "")
        ):
            problems.append(f"파일 밖에서 가져온다: <{local_name(element.tag)}> 의 style")
    return problems


def words_in(root):
    pieces = []

    def collect(element):
        if local_name(element.tag) in NOT_WORDS:
            return
        pieces.append(element.text or "")
        for child in element:
            collect(child)
            pieces.append(child.tail or "")

    collect(root)
    return "".join("".join(pieces).split())


def missing_words(root, expected):
    found = words_in(root)
    return [f'빠진 글자: "{words}"' for words in expected if "".join(words.split()) not in found]


def diagram_models(source_root):
    if local_name(source_root.tag) == "mxGraphModel":
        return [source_root]
    models = []
    for diagram in source_root.iter("diagram"):
        model = diagram.find("mxGraphModel")
        if model is None:
            packed = base64.b64decode((diagram.text or "").strip())
            model = ET.fromstring(urllib.parse.unquote(zlib.decompress(packed, -15).decode("utf-8")))
        models.append(model)
    return models


def cells_by_id(model):
    cells = {}
    for element in model.iter():
        if local_name(element.tag) == "mxCell" and element.get("id"):
            cells[element.get("id")] = element
        elif local_name(element.tag) in ("UserObject", "object") and element.find("mxCell") is not None:
            cells[element.get("id")] = element.find("mxCell")
    return cells


def source_problems(source_file):
    try:
        source_root = ET.parse(source_file).getroot()
        models = diagram_models(source_root)
    except (ET.ParseError, OSError, ValueError, zlib.error) as error:
        return [f"원본을 mxfile XML 로 읽지 못한다: {error}"]
    if local_name(source_root.tag) not in ("mxfile", "mxGraphModel") or not models:
        return ["원본이 mxfile XML 이 아니다"]
    problems = []
    for model in models:
        cells = cells_by_id(model)
        for cell_id, cell in cells.items():
            if cell.get("edge") == "1":
                for end in ("source", "target"):
                    other = cells.get(cell.get(end) or "")
                    if other is None or other.get("vertex") != "1" or other.get("visible") == "0":
                        problems.append(f"{end} 가 보이는 상자에 걸리지 않은 선: id={cell_id}")
            for fragment in SVG_FRAGMENT.findall(cell.get("style") or ""):
                try:
                    inner = base64.b64decode(urllib.parse.unquote(fragment)).decode("utf-8", "replace")
                except ValueError:
                    problems.append(f"SVG 조각을 base64 로 읽지 못한다: id={cell_id}")
                    continue
                if "<text" in inner:
                    problems.append(f"SVG 조각 안에 <text> 가 있다: id={cell_id}")
    return problems


def main():
    parser = argparse.ArgumentParser(
        description="Check that a picture file has the required SVG shape and the requested words, and that a draw.io source keeps every edge attached."
    )
    parser.add_argument("svg", type=Path)
    parser.add_argument("--text", action="append", default=[], help="words the request asked to put in the picture; repeat for each")
    parser.add_argument("--source", type=Path, help="the .drawio source drawn next to the picture")
    args = parser.parse_args()

    try:
        root = ET.parse(args.svg).getroot()
        problems = drawing_problems(root) + missing_words(root, args.text)
    except (ET.ParseError, OSError) as error:
        problems = [f"그림 파일을 SVG 로 읽지 못한다: {error}"]
    if args.source:
        problems += source_problems(args.source)
    for problem in problems:
        print(problem)
    print(f"어긋난 항목: {len(problems)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
