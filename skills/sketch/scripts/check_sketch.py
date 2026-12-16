import re
import sys
from pathlib import Path

SECTIONS = ("보는 법", "시안", "지시대로 만든 부분", "가짜 부분", "미확인 부분", "만들다 드러난 사실", "처분 조건")
PLACEHOLDER = re.compile(r"<[^<>\n]*[가-힣][^<>\n]*>")
DECISION_LINES = ("**남은 결정**:", "**사용자의 선택**:")
TABLE_CELLS_REQUIRED = {"시안": 2, "가짜 부분": 2}


def sections_in(text):
    sections, title = {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            title = line[3:].strip()
            sections[title] = []
        elif title is not None:
            sections[title].append(line)
    return sections


def head_of(text):
    lines = []
    for line in text.splitlines():
        if line.startswith("## "):
            break
        lines.append(line)
    return lines


def table_rows(lines):
    rows = [line.strip().strip("|").split("|") for line in lines if line.lstrip().startswith("|")]
    return [[cell.strip() for cell in row] for row in rows[2:]]


def problems_in_head(head):
    problems = []
    if not any(line.startswith("# 시안: ") and line[len("# 시안: "):].strip() for line in head):
        problems.append("첫머리: `# 시안: <이름>` 제목이 없다")
    if not any("자리:" in line and line.split("자리:", 1)[1].strip() for line in head):
        problems.append("첫머리: `자리:` 가 없다")
    if not any(line.startswith(DECISION_LINES) for line in head):
        problems.append("첫머리: `**남은 결정**:` 이나 `**사용자의 선택**:` 줄이 없다")
    if not any(line.startswith("**견줄 기준**:") for line in head):
        problems.append("첫머리: `**견줄 기준**:` 줄이 없다")
    return problems


def problems_in_section(title, lines):
    if not any(line.strip() for line in lines):
        return [f"{title}: 비었다. 줄이 없으면 \"없다\"고 적는다"]
    problems = []
    column = TABLE_CELLS_REQUIRED.get(title)
    if column is not None:
        for row in table_rows(lines):
            if len(row) <= column or not row[column]:
                problems.append(f"{title}: `{row[0]}` 줄의 {column + 1}번째 칸이 비었다")
    if title == "시안" and not any(line.startswith("권고:") for line in lines):
        problems.append("시안: `권고:` 줄이 없다")
    if title == "미확인 부분" and not any(line.startswith("- ") for line in lines):
        problems.append("미확인 부분: `- ` 로 시작하는 줄이 하나도 없다")
    if title == "처분 조건" and not any(line.startswith("- 고르면:") for line in lines):
        problems.append("처분 조건: `- 고르면:` 줄이 없다")
    return problems


def check(text):
    problems = problems_in_head(head_of(text))
    sections = sections_in(text)
    for title in SECTIONS:
        if title not in sections:
            problems.append(f"{title}: 절이 없다")
        else:
            problems.extend(problems_in_section(title, sections[title]))
    for number, line in enumerate(text.splitlines(), start=1):
        for placeholder in PLACEHOLDER.findall(line):
            problems.append(f"{number}줄: placeholder {placeholder} 가 남았다")
    return problems


def main(argv):
    if len(argv) != 1 or not Path(argv[0]).is_file():
        print("usage: check_sketch.py <SKETCH-<이름>.md>", file=sys.stderr)
        return 2
    problems = check(Path(argv[0]).read_text(encoding="utf-8"))
    for problem in problems:
        print(problem)
    print(f"고칠 줄: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
