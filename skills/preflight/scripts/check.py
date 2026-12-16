import re
import sys
from pathlib import Path

DRAFT_TERMS = Path(__file__).resolve().parents[2] / "draft-terms" / "SKILL.md"

SECTIONS = ("남은 결정", "경계 조건", "부분별 판정", "버릴 때 남길 기록")
HEADERS = {
    "남은 결정": ("#", "부분", "선택지와 득실", "권고", "사용자의 선택"),
    "경계 조건": ("조건", "지금 아는 값", "어디서 알았나"),
    "부분별 판정": ("부분", "바탕 여부", "하기로 한 일", "이번에 돌려서 확인한 범위", "미확인 범위"),
    "버릴 때 남길 기록": ("부분", "마음에 든 생각", "드러난 고칠 점"),
}
HEAD_FIELDS = ("본 날", "가린 횟수", "가린 대화", "내보낼 대상", "목적지")
LEAD_LINES = ("**한눈에**:", "**남은 결정**:")
VERDICT_LINES = ("다시 돌려 보는 법:", "지도와의 차이:")
DISCARDING_CHOICES = ("버리고 다시 생성한다", "처음부터 제대로 다시 쓴다")
CHOICE_FORMS = (
    re.compile(r"^아직$"),
    re.compile(r"\".+\"\s*\(사용자, [^)]+\)"),
    re.compile(r"\(agent 가 정함, [^)]+\)"),
)
PLACEHOLDER = re.compile(r"<[^<>\n]*[가-힣][^<>\n]*>")
INLINE_CODE = re.compile(r"`[^`\n]*`")
CELL_SPLIT = re.compile(r"(?<!\\)\|")


def cells(line):
    return [cell.strip() for cell in CELL_SPLIT.split(line.strip())[1:-1]]


def is_separator(row):
    return all(re.fullmatch(r":?-+:?", cell) for cell in row)


def boundary_conditions(terms_text):
    names, inside = [], False
    for line in terms_text.splitlines():
        if line.startswith("## "):
            inside = line.strip() == "## 경계 조건"
            continue
        if inside and line.startswith("|"):
            row = cells(line)
            if row and row[0] != "경계 조건" and not is_separator(row):
                names.append(row[0])
    return names


def split_sections(text):
    head, sections, current = [], {}, None
    order = []
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
            order.append(current)
        elif current is None:
            head.append(line)
        else:
            sections[current].append(line)
    return head, sections, order


def first_table(lines):
    start = next((index for index, line in enumerate(lines) if line.startswith("|")), None)
    if start is None:
        return []
    end = next((index for index in range(start, len(lines)) if not lines[index].startswith("|")), len(lines))
    return lines[start:end]


def table_rows(lines):
    rows = [cells(line) for line in first_table(lines)]
    if not rows:
        return None, []
    return tuple(rows[0]), [row for row in rows[1:] if not is_separator(row)]


def placeholders(text):
    found, fenced = [], False
    for line in text.splitlines():
        if line.startswith("```"):
            fenced = not fenced
            continue
        if not fenced:
            found += PLACEHOLDER.findall(INLINE_CODE.sub("", line))
    return found


def head_problems(head):
    problems = []
    if not any(line.startswith("# 내보내기 전 보기: ") and line[len("# 내보내기 전 보기: "):].strip() for line in head):
        problems.append("제목 `# 내보내기 전 보기: <이름>` 이 없다")
    meta = next((line for line in head if line.startswith("본 날:")), "")
    fields = {}
    for part in meta.split(" · "):
        name, _, value = part.partition(":")
        fields[name.strip()] = value.strip()
    for field in HEAD_FIELDS:
        if not fields.get(field):
            problems.append(f"첫머리에 `{field}` 이 없다")
    count = fields.get("가린 횟수", "")
    if count and not re.fullmatch(r"[1-9]\d*", count):
        problems.append(f"가린 횟수가 1 이상의 정수가 아니다: {count}")
    conversation = fields.get("가린 대화", "")
    if conversation and conversation not in ("만든 대화", "다른 대화"):
        problems.append(f"가린 대화가 `만든 대화` 나 `다른 대화` 가 아니다: {conversation}")
    for lead in LEAD_LINES:
        if not any(line.startswith(lead) and line[len(lead):].strip() for line in head):
            problems.append(f"첫머리에 `{lead}` 줄이 없다")
    return problems


def check(text, condition_names):
    head, sections, order = split_sections(text)
    problems = head_problems(head)

    present = [name for name in order if name in SECTIONS]
    for name in SECTIONS:
        if name not in sections:
            problems.append(f"절 `## {name}` 이 없다")
    if present != [name for name in SECTIONS if name in sections]:
        problems.append("절의 차례가 모양과 다르다")

    tables = {}
    for name in SECTIONS:
        if name not in sections:
            continue
        header, rows = table_rows(sections[name])
        if header is None:
            if not any(line.strip() == "없다" for line in sections[name]):
                problems.append(f"`## {name}` 에 표도 `없다` 도 없다")
            tables[name] = []
            continue
        if header != HEADERS[name]:
            problems.append(f"`## {name}` 표의 칸이 모양과 다르다: {' | '.join(header)}")
        tables[name] = rows

    if "경계 조건" in sections:
        written = [row[0] for row in tables["경계 조건"] if row]
        for condition in condition_names:
            if condition not in written:
                problems.append(f"경계 조건 `{condition}` 의 줄이 없다")

    if "부분별 판정" in sections:
        for line in VERDICT_LINES:
            if not any(text_line.startswith(line) for text_line in sections["부분별 판정"]):
                problems.append(f"`## 부분별 판정` 에 `{line}` 줄이 없다")
        drafts = 0
        for row in tables["부분별 판정"]:
            verdict = row[1] if len(row) > 1 else ""
            if verdict not in ("바탕", "draft"):
                problems.append(f"바탕 여부가 `바탕` 이나 `draft` 가 아니다: {row[0] if row else ''}")
            drafts += verdict == "draft"
        if "남은 결정" in sections and len(tables["남은 결정"]) != drafts:
            problems.append(f"남은 결정의 줄 {len(tables['남은 결정'])} 개가 draft 인 부분 {drafts} 개와 다르다")

    discarded = set(row[0] for row in tables.get("버릴 때 남길 기록", []) if row)
    for row in tables.get("남은 결정", []):
        choice = row[4] if len(row) > 4 else ""
        part = row[1] if len(row) > 1 else ""
        if not any(form.search(choice) for form in CHOICE_FORMS):
            problems.append(f"사용자의 선택이 `아직`, 따옴표에 든 사용자의 말, `agent 가 정함` 가운데 무엇도 아니다: {part}")
        if any(name in choice for name in DISCARDING_CHOICES) and part not in discarded:
            problems.append(f"버리는 쪽을 고른 부분이 `## 버릴 때 남길 기록` 에 없다: {part}")

    for placeholder in placeholders(text):
        problems.append(f"placeholder 가 남았다: {placeholder}")
    return problems


def main(argv):
    if len(argv) != 1 or not Path(argv[0]).is_file():
        print("usage: check.py <PREFLIGHT-<이름>.md>", file=sys.stderr)
        return 2
    condition_names = boundary_conditions(DRAFT_TERMS.read_text(encoding="utf-8"))
    if not condition_names:
        print(f"경계 조건을 읽지 못했다: {DRAFT_TERMS}", file=sys.stderr)
        return 2
    problems = check(Path(argv[0]).read_text(encoding="utf-8"), condition_names)
    for problem in problems:
        print(problem)
    print(f"고칠 줄: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
