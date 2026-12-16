import re
import sys
from pathlib import Path

WHY_STEP = "2단계 이유 세우기"
ANSWER_STEP = "5단계 1"
RECORD_STEP = "4단계 지도에 적기"
SHOWN_AT = re.compile(r"\s—\s*\S")
ENTRY = re.compile(r"→.*\s—\s*\S")


def split_front(text):
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, lines
    for end in range(1, len(lines)):
        if lines[end].strip() == "---":
            return parse_front(lines[1:end]), lines[end + 1:]
    return {}, lines


def parse_front(lines):
    fields = {}
    for line in lines:
        if line[:1].isspace() or ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key.strip()] = scalar(value.strip())
    return fields


def scalar(value):
    if not value:
        return ""
    if value[:1] in "\"'":
        end = value.find(value[0], 1)
        return value[1:end] if end > 0 else value[1:]
    return re.split(r"\s+#", value, maxsplit=1)[0].strip()


def heading(line, level):
    mark = "#" * level + " "
    if not line.startswith(mark):
        return None
    return re.split(r"\s+#", line[len(mark):], maxsplit=1)[0].strip()


def sections(body):
    found, current = {}, None
    for line in body:
        name = heading(line, 2)
        if name is not None:
            current = name
            found[current] = []
        elif current is not None:
            found[current].append(line)
    return found


def top_items(lines):
    return [line.strip() for line in lines if line.startswith("- ")]


def entries(lines):
    items, current = [], None
    for line in lines:
        if line.startswith("- "):
            current = (line[2:].strip(), [])
            items.append(current)
        elif current and line[:1].isspace() and line.strip().startswith("- "):
            current[1].append(line.strip()[2:].strip())
    return items


def parts(lines):
    found, current = [], None
    for line in lines:
        name = heading(line, 3)
        if name is not None:
            current = (name, [])
            found.append(current)
        elif current:
            current[1].append(line)
    return found


def check(text):
    fields, body = split_front(text)
    found = sections(body)
    problems = []
    why = fields.get("why", "")
    if not why:
        problems.append(f"{WHY_STEP}: frontmatter 에 `why` 가 없거나 비었다")
    elif why != "없음":
        answers = top_items(found.get("이유에 대한 답", []))
        if not answers:
            problems.append(f"{ANSWER_STEP}: `why` 가 있는데 `## 이유에 대한 답` 이 없거나 비었다")
        for line in answers:
            if not line.startswith("- 안 본 범위:") and not SHOWN_AT.search(line):
                problems.append(f"{ANSWER_STEP}: `## 이유에 대한 답` 의 줄에 ` — ` 뒤의 보인 곳이 없다: {line}")
    if not any(item.startswith("- 확인:") for item in top_items(found.get("큰 그림", []))):
        problems.append(f"{RECORD_STEP}: `## 큰 그림` 에 `- 확인:` 줄이 없다")
    for part, lines in parts(found.get("확대 기록", [])):
        items = entries(lines)
        if not any(ENTRY.search(head) for head, _ in items):
            problems.append(f"{RECORD_STEP}: `### {part}` 에 물음 → 답 — 근거 의 줄이 없다")
        for head, children in items:
            has_page = any(child.startswith("그림:") for child in children)
            if has_page and not any(child.startswith("확인:") for child in children):
                problems.append(f"{RECORD_STEP}: `### {part}` 의 그림을 만든 줄 아래에 `- 확인:` 줄이 없다: {head}")
    return problems


def main(argv):
    if len(argv) != 1 or not Path(argv[0]).is_file():
        print("usage: check_map_md.py <map.md>", file=sys.stderr)
        return 2
    problems = check(Path(argv[0]).read_text(encoding="utf-8"))
    for problem in problems:
        print(problem)
    print(f"고칠 줄: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
