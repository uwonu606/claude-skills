import re
import sys
from pathlib import Path

SECTIONS = ("사용자의 말", "초안", "출처 노트", "남은 빈칸")
NOTE_LABELS = ("사용자 말", "네 결정", "찾은 사실", "보탠 내용", "고친 낱말", "뺀 사실", "확인할 항목")
GAP_PARTS = ("글에서", "다음 일")
PLACEHOLDER = re.compile(r"<[^<>\n]*[가-힣][^<>\n]*>")


def split_sections(text):
    sections, current = {"": []}, ""
    for line in text.splitlines():
        title = line[3:].strip() if line.startswith("## ") else None
        if title in SECTIONS:
            current = title
            sections[current] = []
        else:
            sections[current].append(line)
    return sections


def problems_in_note(lines):
    problems = []
    for label in NOTE_LABELS:
        pattern = re.compile(rf"^(?:[-*]\s*)?{re.escape(label)}:\s*\S")
        if not any(pattern.match(line.strip()) for line in lines):
            problems.append(f"출처 노트에 `{label}:` 줄이 없거나 비었다")
    return problems


def problems_in_gaps(lines):
    problems = []
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("- "):
            continue
        parts = [part.strip() for part in stripped[2:].split(" · ")]
        if not parts[0] or parts[0].startswith(tuple(f"{name}:" for name in GAP_PARTS)):
            problems.append(f"남은 빈칸 항목에 빈칸이 없다: {stripped}")
        values = {}
        for part in parts[1:]:
            name, _, value = part.partition(":")
            values[name.strip()] = value.strip()
        for name in GAP_PARTS:
            if not values.get(name):
                problems.append(f"남은 빈칸 항목에 `{name}:` 가 없거나 비었다: {stripped}")
    return problems


def check(text):
    sections = split_sections(text)
    problems = [f"절 `## {title}` 이 없다" for title in SECTIONS if title not in sections]
    if "출처 노트" in sections:
        problems.extend(problems_in_note(sections["출처 노트"]))
    if "남은 빈칸" in sections:
        problems.extend(problems_in_gaps(sections["남은 빈칸"]))
    current = ""
    for number, line in enumerate(text.splitlines(), start=1):
        if line.startswith("## ") and line[3:].strip() in SECTIONS:
            current = line[3:].strip()
            continue
        if current == "사용자의 말":
            continue
        for match in PLACEHOLDER.finditer(line):
            problems.append(f"{number}번째 줄에 placeholder 가 남았다: {match.group(0)}")
    return problems


def main(argv):
    if len(argv) != 1 or not Path(argv[0]).is_file():
        print("usage: check_note.py <날짜>-<slug>.md", file=sys.stderr)
        return 2
    problems = check(Path(argv[0]).read_text(encoding="utf-8"))
    for problem in problems:
        print(problem)
    print(f"고칠 줄: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
