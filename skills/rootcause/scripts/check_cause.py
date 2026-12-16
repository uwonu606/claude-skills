import re
import sys
from pathlib import Path

SECTIONS = (
    "무슨 일이 있었나",
    "다시 일으키는 법",
    "원인",
    "원인을 확인한 실험",
    "기각한 가설",
    "고칠 길",
    "고친 결과",
    "같은 원인이 있는 다른 위치",
    "미확인 범위",
)
HEAD_LABELS = ("무슨 일", "원인", "남은 결정")
CAUSE_STATES = ("확인됐다", "추정이다", "모른다")
TABLES = {
    "원인": (("원인", "확인한 실험"), ("추정", "그렇게 본 근거", "무엇을 보면 확인되나", "확인하지 못한 까닭")),
    "원인을 확인한 실험": (("#", "추정 원인", "실험용 고침", "바꿨을 때", "되돌렸을 때"),),
    "기각한 가설": (("추정 원인", "실험용 고침", "나온 결과"),),
    "고칠 길": (("길", "길의 종류", "이득", "손실"),),
    "고친 결과": (("고른 길", "고침", "고치기 전", "고친 뒤"),),
    "같은 원인이 있는 다른 위치": (("위치", "어떻게 봤나"),),
}
REQUIRED_TABLE = ("고친 결과", ("고른 길", "고침", "고치기 전", "고친 뒤"))
PATH_KINDS = ("원인을 없앤다", "이 경우만 돌게 한다", "추정을 먼저 확인한다", "구조를 다시 짠다", "확인을 다시 정한다", "문제를 다시 정한다")
PREMISE_LINE = "실패한 고침이 기댄 전제:"
PLACEHOLDER = re.compile(r"<[^<>\n]*[가-힣][^<>\n]*>")
INLINE_CODE = re.compile(r"`[^`\n]*`")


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
    head, sections, current = [], {}, None
    for line in lines:
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        elif current is None:
            head.append(line)
        else:
            sections[current].append(line)
    return head, sections


def cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def tables_in(body):
    tables, index = [], 0
    while index < len(body):
        if body[index].lstrip().startswith("|") and index + 1 < len(body) and re.match(r"^\s*\|[\s|:-]+\|\s*$", body[index + 1]):
            header = tuple(cells(body[index]))
            rows, index = [], index + 2
            while index < len(body) and body[index].lstrip().startswith("|"):
                rows.append(cells(body[index]))
                index += 1
            tables.append((header, rows))
        else:
            index += 1
    return tables


def head_problems(head):
    problems = []
    if not any(line.startswith("# 원인:") and line[len("# 원인:"):].strip() for line in head):
        problems.append("제목 `# 원인: <이름>` 이 없다")
    for label in HEAD_LABELS:
        found = [line for line in head if line.startswith(f"**{label}**:")]
        if not found or not found[0][len(label) + 5:].strip():
            problems.append(f"첫머리에 **{label}** 줄이 없거나 비었다")
        elif label == "원인" and not any(state in found[0] for state in CAUSE_STATES):
            problems.append("**원인** 줄에 확인됐다 · 추정이다 · 모른다 가운데 하나가 없다")
    return problems


def section_problems(sections):
    problems = []
    names = list(sections)
    expected = [name for name in SECTIONS if name in sections]
    if [name for name in names if name in SECTIONS] != expected:
        problems.append("절의 차례가 모양과 다르다")
    for name in SECTIONS:
        if name not in sections:
            problems.append(f"절 `{name}` 이 없다")
        elif not any(line.strip() for line in sections[name]):
            problems.append(f"절 `{name}` 이 비었다. 줄이 없으면 \"없다\"고 적는다")
    for name, body in sections.items():
        for header, rows in tables_in(body):
            if name in TABLES and header not in TABLES[name]:
                problems.append(f"절 `{name}` 의 표 칸이 모양과 다르다: {' | '.join(header)}")
                continue
            for row in rows:
                if len(row) != len(header):
                    problems.append(f"절 `{name}` 의 표에 칸 수가 다른 줄이 있다: {' | '.join(row)}")
                elif not all(row) and name != "고친 결과":
                    problems.append(f"절 `{name}` 의 표에 빈 칸이 있다: {' | '.join(row)}")
    return problems


def table(sections, name, header):
    for found, rows in tables_in(sections.get(name, [])):
        if found == header:
            return rows
    return None


def confirmed_cause_problems(sections):
    problems = []
    causes = table(sections, "원인", TABLES["원인"][0]) or []
    experiments = table(sections, "원인을 확인한 실험", TABLES["원인을 확인한 실험"][0]) or []
    both_ways = {row[0] for row in experiments if len(row) == 5 and row[3] and row[4]}
    for row in causes:
        numbers = re.findall(r"\d+", row[1]) if len(row) == 2 else []
        if not numbers:
            problems.append(f"확인된 원인 `{row[0]}` 이 실험 번호를 가리키지 않는다")
        for number in numbers:
            if number not in both_ways:
                problems.append(f"확인된 원인 `{row[0]}` 이 가리킨 실험 {number} 에 바꿨을 때와 되돌렸을 때가 다 있지 않다")
    return problems


def fix_path_problems(sections):
    problems = []
    paths = table(sections, "고칠 길", TABLES["고칠 길"][0]) or []
    for row in paths:
        if len(row) == 4 and row[1] not in PATH_KINDS:
            problems.append(f"고칠 길 `{row[0]}` 의 길의 종류 `{row[1]}` 가 정한 여섯 가운데 하나가 아니다")
    if paths and not any(line.startswith("권고:") and line[3:].strip() for line in sections.get("고칠 길", [])):
        problems.append("절 `고칠 길` 에 `권고:` 줄이 없다")
    return problems


def fix_result_problems(sections):
    name, header = REQUIRED_TABLE
    rows = table(sections, name, header)
    if rows is None:
        return [f"절 `{name}` 에 칸이 {' | '.join(header)} 인 표가 없다"]
    problems = [f"고친 결과의 `고친 뒤` 가 통과나 실패로 시작하지 않는다: {' | '.join(row)}"
                for row in rows if len(row) == 4 and not row[3].startswith(("통과", "실패"))]
    failed = any(len(row) == 4 and row[3].startswith("실패") for row in rows)
    premise = [line for line in sections[name] if line.startswith(PREMISE_LINE)]
    if failed and not (premise and premise[0][len(PREMISE_LINE):].strip()):
        problems.append(f"실패한 줄이 있는데 `{PREMISE_LINE}` 줄이 없거나 비었다")
    if not failed and premise:
        problems.append(f"실패한 줄이 없는데 `{PREMISE_LINE}` 줄이 있다")
    return problems


def placeholder_problems(lines):
    return [f"{number}번 줄에 placeholder `{match}` 가 남았다"
            for number, line in enumerate(lines, 1) for match in PLACEHOLDER.findall(INLINE_CODE.sub("", line))]


def check(text):
    lines = without_fences(text)
    head, sections = split_sections(lines)
    problems = head_problems(head) + section_problems(sections)
    if "원인" in sections and "원인을 확인한 실험" in sections:
        problems += confirmed_cause_problems(sections)
    if "고칠 길" in sections:
        problems += fix_path_problems(sections)
    if "고친 결과" in sections:
        problems += fix_result_problems(sections)
    return problems + placeholder_problems(lines)


def main(argv):
    if len(argv) != 1 or not Path(argv[0]).is_file():
        print("usage: check_cause.py <CAUSE-<이름>.md>", file=sys.stderr)
        return 2
    problems = check(Path(argv[0]).read_text(encoding="utf-8"))
    for problem in problems:
        print(problem)
    print(f"고칠 줄: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
