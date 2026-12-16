import re
import sys
from pathlib import Path

SECTIONS = ("1. 시험", "2. 기준선", "3. 변경")
LABELS = {
    "1. 시험": ("결과", "이유", "경계", "실행 조건"),
    "2. 기준선": ("남은 시험",),
    "3. 변경": ("경계 밖에서 건드린 자료",),
}
TABLES = {
    "1. 시험": (("시험", "실패 조건", "기준선의 실패 출력", "잘못 판정될 출력"),),
    "2. 기준선": (("시험", "판정", "근거 여부", "출력 위치"),),
    "3. 변경": (
        ("변경", "확인할 시험", "넣은 상태의 판정", "뺀 상태의 판정", "결정"),
        ("뺀 변경", "들일 조건"),
    ),
}
DECISIONS = ("남김", "뺌")
PLACEHOLDER = re.compile(r"<[^<>\n]*[가-힣][^<>\n]*>")
INLINE_CODE = re.compile(r"`[^`\n]*`")
SEPARATOR = re.compile(r"^\s*\|[\s|:-]+\|\s*$")


def without_fences(text):
    kept, fenced = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            kept.append("")
            continue
        kept.append("" if fenced else line)
    return kept


def split_sections(lines):
    order, sections, current = [], {}, None
    for line in lines:
        if line.startswith("## "):
            current = line[3:].strip()
            order.append(current)
            sections.setdefault(current, [])
        elif current is not None:
            sections[current].append(line)
    return order, sections


def cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def tables_in(body):
    tables, index = {}, 0
    while index < len(body):
        if body[index].lstrip().startswith("|") and index + 1 < len(body) and SEPARATOR.match(body[index + 1]):
            header = tuple(cells(body[index]))
            rows, index = [], index + 2
            while index < len(body) and body[index].lstrip().startswith("|"):
                rows.append(cells(body[index]))
                index += 1
            tables[header] = rows
        else:
            index += 1
    return tables


def label_value(body, label):
    prefix = f"**{label}**:"
    for line in body:
        if line.startswith(prefix):
            return line[len(prefix):].strip()
    return None


def section_problems(name, body):
    problems = []
    for label in LABELS[name]:
        if not label_value(body, label):
            problems.append(f"절 `{name}` 에 **{label}** 줄이 없거나 비었다")
    tables = tables_in(body)
    for header in TABLES[name]:
        if header not in tables:
            problems.append(f"절 `{name}` 에 칸이 {' | '.join(header)} 인 표가 없다")
            continue
        for row in tables[header]:
            if len(row) != len(header) or not all(row):
                problems.append(f"절 `{name}` 의 표에 칸이 비거나 칸 수가 다른 줄이 있다: {' | '.join(row)}")
    if name == "1. 시험" and not tables.get(TABLES[name][0]):
        problems.append("절 `1. 시험` 의 표에 시험이 하나도 없다")
    return problems


def test_names(sections, name, header):
    rows = tables_in(sections.get(name, [])).get(header, [])
    return [row[0] for row in rows if row and row[0]]


def cross_problems(sections, upto):
    problems = []
    if upto >= 2 and "2. 기준선" in sections:
        measured = set(test_names(sections, "2. 기준선", TABLES["2. 기준선"][0]))
        for test in test_names(sections, "1. 시험", TABLES["1. 시험"][0]):
            if test not in measured:
                problems.append(f"시험 `{test}` 의 기준선 판정이 절 `2. 기준선` 에 없다")
    if upto >= 3 and "3. 변경" in sections:
        changes = tables_in(sections.get("3. 변경", [])).get(TABLES["3. 변경"][0], [])
        dropped = set(test_names(sections, "3. 변경", TABLES["3. 변경"][1]))
        for row in changes:
            if len(row) != 5 or not all(row):
                continue
            if row[4] not in DECISIONS:
                problems.append(f"변경 `{row[0]}` 의 결정이 남김이나 뺌이 아니다: {row[4]}")
            elif row[4] == "뺌" and row[0] not in dropped:
                problems.append(f"뺀 변경 `{row[0]}` 의 들일 조건이 없다")
    return problems


def placeholder_problems(lines):
    return [f"{number}번 줄에 placeholder `{match}` 가 남았다"
            for number, line in enumerate(lines, 1) for match in PLACEHOLDER.findall(INLINE_CODE.sub("", line))]


def check(text, upto=3):
    lines = without_fences(text)
    order, sections = split_sections(lines)
    expected = SECTIONS[:upto]
    problems = [f"절 `{name}` 이 없다" for name in expected if name not in sections]
    present = [name for name in order if name in SECTIONS]
    if present != sorted(present, key=SECTIONS.index) or len(present) != len(set(present)):
        problems.append(f"절의 차례가 {' → '.join(SECTIONS)} 가 아니다: {' → '.join(present)}")
    for name in expected:
        if name in sections:
            problems += section_problems(name, sections[name])
    return problems + cross_problems(sections, upto) + placeholder_problems(lines)


def main(argv):
    upto = 3
    if len(argv) == 3 and argv[1] == "--step" and argv[2] in ("1", "2", "3"):
        upto = int(argv[2])
    elif len(argv) != 1:
        argv = []
    if not argv or not Path(argv[0]).is_file():
        print("usage: check_plan.py <plan.md> [--step 1|2|3]", file=sys.stderr)
        return 2
    problems = check(Path(argv[0]).read_text(encoding="utf-8"), upto)
    for problem in problems:
        print(problem)
    print(f"고칠 줄: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
