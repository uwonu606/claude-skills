import re
import sys
from pathlib import Path

SECTIONS = ("목적", "성공 기준", "범위 밖", "받아들인 짐작", "물리친 짐작", "남은 물음")
TABLES = {
    "받아들인 짐작": ("짐작", "판단할 정보", "사용자의 답"),
    "물리친 짐작": ("짐작", "까닭"),
}
LISTED = ("성공 기준", "범위 밖")
RESTATED = "다시 말한 문단:"
PROPOSAL = "[제안:"
OPEN_QUOTES = {'"': '"', "“": "”"}
BARE_AGREEMENTS = {
    "맞다", "맞아", "맞아요", "맞습니다", "맞네", "맞네요", "다맞아", "다맞아요",
    "네", "넵", "예", "응", "어", "웅",
    "좋다", "좋아", "좋아요", "좋습니다", "좋네요", "다좋아", "다좋아요",
    "그래", "그래요", "그렇다", "그렇죠", "그렇네요", "ㅇㅇ", "ok", "okay", "오케이", "yes",
}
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


def quoted(text):
    spans, index = [], 0
    while index < len(text):
        close = OPEN_QUOTES.get(text[index])
        if close is None:
            index += 1
            continue
        end = text.find(close, index + 1)
        if end == -1:
            return spans, False
        spans.append(text[index + 1:end])
        index = end + 1
    return spans, True


def has_quote(text):
    spans, _ = quoted(text)
    return any(span.strip() for span in spans)


def sentences(paragraph):
    found, start, index, quote_close, depth = [], 0, 0, None, 0
    while index < len(paragraph):
        char = paragraph[index]
        if quote_close:
            if char == quote_close:
                quote_close = None
        elif char in OPEN_QUOTES:
            quote_close = OPEN_QUOTES[char]
        elif paragraph.startswith(PROPOSAL, index):
            depth += 1
        elif char == "[" and depth:
            depth += 1
        elif char == "]" and depth:
            depth -= 1
            if depth == 0:
                found.append(paragraph[start:index + 1])
                start = index + 1
        elif char in ".?!" and not depth and (index + 1 == len(paragraph) or paragraph[index + 1].isspace()):
            found.append(paragraph[start:index + 1])
            start = index + 1
        index += 1
    found.append(paragraph[start:])
    return [sentence.strip() for sentence in found if sentence.strip()]


def cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def tables_in(body):
    tables, index = [], 0
    while index < len(body):
        if body[index].lstrip().startswith("|") and index + 1 < len(body) and SEPARATOR.match(body[index + 1]):
            header = tuple(cells(body[index]))
            rows, index = [], index + 2
            while index < len(body) and body[index].lstrip().startswith("|"):
                rows.append(cells(body[index]))
                index += 1
            tables.append((header, rows))
        else:
            index += 1
    return tables


def is_bare_agreement(answer):
    spans, _ = quoted(answer)
    words = [re.sub(r"[\s.,!?~…·]", "", span).lower() for span in spans]
    words = [word for word in words if word]
    return bool(words) and all(word in BARE_AGREEMENTS for word in words)


def head_problems(head):
    problems = []
    if not any(line.startswith("# 의도:") and line[len("# 의도:"):].strip() for line in head):
        problems.append("[4단계] 제목 `# 의도: <주제>` 가 없다")
    first_words = [line for line in head if "처음 말:" in line]
    if not first_words or not has_quote(first_words[0].split("처음 말:", 1)[1]):
        problems.append("[1단계] 첫머리의 `처음 말:` 에 사용자의 말이 따옴표로 없다")
    return problems


def section_problems(sections):
    problems = []
    present = [name for name in sections if name in SECTIONS]
    if present != [name for name in SECTIONS if name in sections]:
        problems.append("[4단계] 절의 차례가 모양과 다르다")
    for name in SECTIONS:
        if name not in sections:
            problems.append(f"[4단계] 절 `{name}` 이 없다")
        elif not any(line.strip() for line in sections[name]):
            problems.append(f"[4단계] 절 `{name}` 이 비었다. 줄이 없으면 \"없다\"고 적는다")
    for name, header in TABLES.items():
        for found, rows in tables_in(sections.get(name, [])):
            if found != header:
                problems.append(f"[4단계] 절 `{name}` 의 표 칸이 모양과 다르다: {' | '.join(found)}")
                continue
            for row in rows:
                if len(row) != len(header) or not all(row):
                    problems.append(f"[4단계] 절 `{name}` 의 표에 빈 칸이나 칸 수가 다른 줄이 있다: {' | '.join(row)}")
    return problems


def purpose_problems(body):
    restated = [index for index, line in enumerate(body) if line.startswith(RESTATED)]
    before = body[:restated[0]] if restated else body
    paragraph = " ".join(line.strip() for line in before if line.strip())
    problems = []
    if not paragraph:
        problems.append("[3단계] 목적 문단이 없다")
    _, closed = quoted(paragraph)
    if not closed:
        problems.append("[3단계] 목적 문단에 닫히지 않은 따옴표가 있다")
    for sentence in sentences(paragraph):
        if sentence.startswith(PROPOSAL):
            if " — " not in sentence:
                problems.append(f"[3단계] 목적 문단의 제안에 ` — <까닭>` 이 없다: {sentence}")
        elif PROPOSAL not in sentence and not has_quote(sentence):
            problems.append(f"[3단계] 목적 문단의 문장이 사용자의 말 따옴표도 `[제안: …]` 도 아니다: {sentence}")
    if not restated or not has_quote(body[restated[0]][len(RESTATED):]):
        problems.append(f"[3단계] 목적 절에 `{RESTATED} \"…\"` 줄이 없다")
    return problems


def listed_problems(sections):
    return [f"[3단계] 절 `{name}` 의 줄에 사용자의 말 따옴표도 `[제안: …]` 도 없다: {line.strip()}"
            for name in LISTED for line in sections.get(name, [])
            if line.lstrip().startswith("- ") and line.strip()[2:].strip(" .") != "없다"
            and PROPOSAL not in line and not has_quote(line)]


def accepted_problems(body):
    problems = []
    for found, rows in tables_in(body):
        if found != TABLES["받아들인 짐작"]:
            continue
        for row in rows:
            if len(row) != 3:
                continue
            if not has_quote(row[2]):
                problems.append(f"[2단계] 받아들인 짐작의 사용자의 답이 따옴표에 든 사용자의 말이 아니다: {row[0]}")
            elif is_bare_agreement(row[2]):
                problems.append(f"[2단계] 받아들인 짐작의 사용자의 답이 맞다·네·좋아요 같은 말뿐이다: {row[0]}")
    return problems


def placeholder_problems(lines):
    return [f"[4단계] {number}번 줄에 placeholder `{match}` 가 남았다"
            for number, line in enumerate(lines, 1) for match in PLACEHOLDER.findall(INLINE_CODE.sub("", line))]


def check(text):
    lines = without_fences(text)
    head, sections = split_sections(lines)
    problems = head_problems(head) + section_problems(sections)
    if "목적" in sections:
        problems += purpose_problems(sections["목적"])
    problems += listed_problems(sections)
    if "받아들인 짐작" in sections:
        problems += accepted_problems(sections["받아들인 짐작"])
    return problems + placeholder_problems(lines)


def main(argv):
    if len(argv) != 1 or not Path(argv[0]).is_file():
        print("usage: check_intent.py <INTENT-<이름>.md>", file=sys.stderr)
        return 2
    problems = check(Path(argv[0]).read_text(encoding="utf-8"))
    for problem in problems:
        print(problem)
    print(f"고칠 줄: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
