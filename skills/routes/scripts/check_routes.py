import re
import sys
from pathlib import Path

HEAD_FIELDS = ("갈림길", "목표", "요청의 목적", "견줄 기준", "지금 위치")
SECTIONS = ("길", "다시 내놓은 버린 길", "무엇을 보고 그렸나")
ROUTE_ROWS = ("첫 걸음", "돌려 보면 드러나는 사실", "그 뒤", "이득", "손실", "되돌릴 수 있나", "지도와의 차이")
SOURCE_ITEMS = ("지도에서 읽은 절", "실물에서 본 내용", "조사에서 온 내용", "보지 않고 예상으로 적은 칸")
PLACEHOLDER = re.compile(r"<[^<>\n]*[가-힣][^<>\n]*>")
SEPARATOR = re.compile(r"^\|\s*:?-+")


def split_sections(text):
    sections, current = {"": []}, ""
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        else:
            sections[current].append(line)
    return sections


def table_rows(lines):
    rows = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("|") and not SEPARATOR.match(stripped):
            rows.append([cell.strip() for cell in stripped.strip("|").split("|")])
    return rows


def value_after(lines, prefix):
    for line in lines:
        if line.startswith(prefix):
            return line[len(prefix):].strip()
    return None


def problems_in_head(lines):
    problems = []
    title = next((line for line in lines if line.strip()), "")
    if not re.match(r"^# 길: \S", title):
        problems.append("첫 줄이 `# 길: <갈림길의 이름>` 이 아니다")
    if not any(line.startswith("그린 날:") and "지도:" in line for line in lines):
        problems.append("`그린 날: … · 지도: …` 줄이 없다")
    for field in HEAD_FIELDS:
        if not value_after(lines, f"**{field}**:"):
            problems.append(f"`**{field}**:` 가 없거나 비었다")
    return problems


def problems_in_routes(lines):
    rows = table_rows(lines)
    if not rows:
        return ["`## 길` 에 길 표가 없다"]
    names = rows[0][1:]
    problems = []
    if len(names) < 2 or not all(names):
        problems.append("길 표의 머리에 이름 붙은 길이 둘 이상 없다")
    by_label = {row[0]: row[1:] for row in rows[1:]}
    for label in ROUTE_ROWS:
        cells = by_label.get(label)
        if cells is None:
            problems.append(f"길 표에 `{label}` 줄이 없다")
        elif len(cells) != len(names) or not all(cells):
            problems.append(f"길 표의 `{label}` 줄에 빈 칸이 있다")
    first_steps = by_label.get("첫 걸음", [])
    if len(set(first_steps)) != len(first_steps):
        problems.append("첫 걸음이 같은 길이 있다")
    advice = value_after(lines, "권고:")
    if not advice:
        problems.append("`권고:` 줄이 없거나 비었다")
    elif not any(name and name in advice for name in names):
        problems.append("`권고:` 줄에 길 표의 길 이름이 없다")
    return problems


def problems_in_reopened(lines):
    rows = table_rows(lines)[1:]
    if any(all(cell for cell in row) for row in rows):
        return []
    if any("없다" in line for line in lines if not line.strip().startswith("|")):
        return []
    return ["`## 다시 내놓은 버린 길` 에 줄도 \"없다\"도 없다"]


def problems_in_sources(lines):
    problems = []
    for item in SOURCE_ITEMS:
        value = value_after(lines, f"- {item}:")
        if not value:
            problems.append(f"`- {item}:` 가 없거나 비었다")
    guessed = value_after(lines, "- 보지 않고 예상으로 적은 칸:")
    if guessed and guessed.strip(" .\"'") == "없다":
        problems.append("`보지 않고 예상으로 적은 칸` 에 칸이 하나도 없다")
    return problems


def check(text):
    sections = split_sections(text)
    problems = problems_in_head(sections[""])
    for title in SECTIONS:
        if title not in sections:
            problems.append(f"절 `## {title}` 이 없다")
    if "길" in sections:
        problems.extend(problems_in_routes(sections["길"]))
    if "다시 내놓은 버린 길" in sections:
        problems.extend(problems_in_reopened(sections["다시 내놓은 버린 길"]))
    if "무엇을 보고 그렸나" in sections:
        problems.extend(problems_in_sources(sections["무엇을 보고 그렸나"]))
    for number, line in enumerate(text.splitlines(), start=1):
        for match in PLACEHOLDER.finditer(line):
            problems.append(f"{number}번째 줄에 placeholder 가 남았다: {match.group(0)}")
    return problems


def main(argv):
    if len(argv) != 1 or not Path(argv[0]).is_file():
        print("usage: check_routes.py <길 문서>", file=sys.stderr)
        return 2
    problems = check(Path(argv[0]).read_text(encoding="utf-8"))
    for problem in problems:
        print(problem)
    print(f"고칠 줄: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
