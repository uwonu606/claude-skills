import html
import re
import sys
from pathlib import Path

FIELDS = {
    "보기": 1,
    "범위": 1,
    "핵심 문장": 2,
    "줄거리": 2,
    "하나의 예시": 2,
    "예시 한 줄": 2,
    "다음 층": 2,
}
BLOCKS = {
    "사용자가 아는 내용": 1,
    "글": 1,
    "조각 → 보이는 것 → 카드": 2,
    "카드": 2,
    "문단마다 간 자리": 2,
}
OTHER_BLOCKS = ("그림", "풀이", "출력", "요청자")
CARD_NUMBER = re.compile(r"[①-⑳]")
PARAGRAPH = re.compile(r"^(\d+)\.\s+\S")
CARD_TITLE = re.compile(r"^([①-⑳])\s*(\S.*)$")
NOTE = re.compile(r"^([①-⑳])\s*([^:]+?)\s*:\s*(\S.*)$")
PLACE = re.compile(r"^-\s*(\d+)\s*(?:→|->)\s*(.*)$")
PLACE_KINDS = ("풀이", "사용자가 아는 내용", "다음 층")
HIDDEN = re.compile(r"<!--.*?-->|<(style|script)\b.*?</\1\s*>", re.DOTALL | re.IGNORECASE)
TAG = re.compile(r"<[^>]*>")


def split_record(text):
    stripped = text.lstrip()
    if not stripped.startswith("<!--"):
        return None, ""
    end = stripped.find("-->")
    if end < 0:
        return None, ""
    lines = stripped[4:end].splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    if not lines or lines[0].strip() != "map 기록":
        return None, ""
    return lines[1:], stripped[end + 3:]


def parse_record(lines):
    fields, blocks, current = {}, {}, None
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        indented = line[0].isspace()
        is_item = indented or stripped[0] in "-" or stripped[0].isdigit() or CARD_NUMBER.match(stripped)
        name = stripped.rstrip(":").strip()
        if not is_item and (name in BLOCKS or name in OTHER_BLOCKS):
            current = name
            blocks[current] = []
        elif not is_item and ":" in stripped:
            key, value = stripped.split(":", 1)
            fields[key.strip()] = value.strip()
            current = None
        elif current is not None:
            blocks[current].append(line)
    return fields, blocks


def compact(text):
    return re.sub(r"\s+", "", text)


def visible_text(page):
    without_hidden = HIDDEN.sub(" ", page)
    return compact(html.unescape(TAG.sub("", without_hidden)))


def check_known(lines):
    items = [line.strip() for line in lines]
    if items in (["없음"], ["- 없음"]):
        return []
    return [
        f"1단계 기록: `사용자가 아는 내용` 의 줄에 근거인 사용자의 말이 없다: {item}"
        for item in items
        if item.startswith("-") and "사용자" not in item
    ]


def check_places(lines, paragraphs, cards):
    problems, seen = [], set()
    for line in lines:
        match = PLACE.match(line.strip())
        if not match:
            continue
        number, place = match.group(1), match.group(2).strip()
        seen.add(number)
        numbers_in_place = CARD_NUMBER.findall(place)
        for card in numbers_in_place:
            if card not in cards:
                problems.append(f"2단계 기록: 문단 {number} 이 간 카드 {card} 이 `카드` 에 없다")
        if not place:
            problems.append(f"2단계 기록: 문단 {number} 의 간 자리가 비었다")
        elif not numbers_in_place and not any(kind in place for kind in PLACE_KINDS):
            problems.append(f"2단계 기록: 문단 {number} 의 간 자리가 카드 번호, 풀이, 사용자가 아는 내용, 다음 층 가운데 하나가 아니다")
        elif "다음 층" in place and not compact(place.replace("다음 층", "")).strip(":—-–,.()"):
            problems.append(f"2단계 기록: 다음 층으로 간 문단 {number} 에 그 문단을 빼도 되는 까닭이 없다")
    for number in paragraphs:
        if number not in seen:
            problems.append(f"2단계 기록: `문단마다 간 자리` 에 글의 문단 {number} 이 없다")
    return problems


def check_pieces(lines, cards):
    problems = []
    for line in lines:
        item = line.strip()
        if not item.startswith("-"):
            continue
        target = item.rsplit("→", 1)[-1] if "→" in item else ""
        numbers = CARD_NUMBER.findall(target)
        if not numbers:
            problems.append(f"2단계 기록: 조각 줄에 카드 번호가 없다: {item}")
        problems.extend(
            f"2단계 기록: 조각이 간 카드 {card} 이 `카드` 에 없다" for card in numbers if card not in cards
        )
    return problems


def check_page(page, fields, cards, notes):
    text = visible_text(page)
    problems, position = [], 0
    for field in ("핵심 문장", "예시 한 줄"):
        wanted = compact(fields.get(field, ""))
        if not wanted:
            continue
        found = text.find(wanted, position)
        if found < 0:
            problems.append(f"3단계 페이지: 기록의 `{field}` 이 앞의 것 뒤에 그대로 없다")
        else:
            position = found + len(wanted)
    starts = []
    for card, title in cards.items():
        found = text.find(compact(title), position)
        if found < 0:
            problems.append(f"3단계 페이지: 카드 {card} 의 제목이 앞 카드 뒤에 그대로 없다")
            starts.append(None)
        else:
            starts.append(found)
            position = found + len(compact(title))
    numbers = list(cards)
    for card, label, body in notes:
        if card not in cards:
            continue
        index = numbers.index(card)
        start = starts[index]
        if start is None:
            continue
        later = [s for s in starts[index + 1:] if s is not None]
        end = later[0] if later else len(text)
        found = text.find(compact(body), start, end)
        if found < 0:
            problems.append(f"3단계 페이지: 카드 {card} 의 풀이 `{label}` 줄이 그 카드 안에 그대로 없다")
        elif not text[start:found].rstrip(":：·—-–").endswith(compact(label)):
            problems.append(f"3단계 페이지: 카드 {card} 의 풀이 `{label}` 줄 앞에 이름표가 없다")
    return problems


def check(text):
    lines, page = split_record(text)
    if lines is None:
        return ["1단계 기록: 파일 맨 위에 첫 줄이 `map 기록` 인 주석이 없다"]
    fields, blocks = parse_record(lines)
    problems = []
    for field, step in FIELDS.items():
        if not fields.get(field):
            problems.append(f"{step}단계 기록: `{field}:` 가 없거나 비었다")
    for block, step in BLOCKS.items():
        if not any(line.strip() for line in blocks.get(block, [])):
            problems.append(f"{step}단계 기록: `{block}` 이 없거나 비었다")
    problems.extend(check_known(blocks.get("사용자가 아는 내용", [])))
    paragraphs = [m.group(1) for line in blocks.get("글", []) if (m := PARAGRAPH.match(line.strip()))]
    if blocks.get("글") and not paragraphs:
        problems.append("1단계 기록: `글` 에 번호 붙은 문단이 없다")
    cards = {
        m.group(1): m.group(2).strip()
        for line in blocks.get("카드", [])
        if not line[0].isspace() and (m := CARD_TITLE.match(line.strip()))
    }
    notes = [m.groups() for line in blocks.get("풀이", []) if (m := NOTE.match(line.strip()))]
    problems.extend(
        f"2단계 기록: 풀이 `{label}` 줄이 간 카드 {card} 이 `카드` 에 없다" for card, label, _ in notes if card not in cards
    )
    problems.extend(check_pieces(blocks.get("조각 → 보이는 것 → 카드", []), cards))
    problems.extend(check_places(blocks.get("문단마다 간 자리", []), paragraphs, cards))
    problems.extend(check_page(page, fields, cards, notes))
    return problems


def main(argv):
    if len(argv) != 1 or not Path(argv[0]).is_file():
        print("usage: check_map.py <HTML 파일>", file=sys.stderr)
        return 2
    problems = check(Path(argv[0]).read_text(encoding="utf-8"))
    for problem in problems:
        print(problem)
    print(f"고칠 줄: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
