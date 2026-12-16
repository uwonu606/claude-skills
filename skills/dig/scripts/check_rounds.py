import re
import sys
from pathlib import Path

QUESTION_IN_MAP = re.compile(r"^- (Q\d+)( \(정함\))?")
ROUND_HEADING = re.compile(r"^## 차례 (\d+)")
ANSWER_ENTRY = re.compile(r"^- (Q\d+) · (.*)$")
SAME_AS_ROUND = re.compile(r"^차례 (\d+) (?:과|와) 같다")
NODE_FIELDS = ("아이디어:", "따짐:", "근거:")


def questions_in(map_text):
    questions, decided, in_questions = [], [], False
    for line in map_text.splitlines():
        if line.startswith("## "):
            in_questions = line.strip() == "## 물음"
            continue
        match = QUESTION_IN_MAP.match(line) if in_questions else None
        if match:
            questions.append(match.group(1))
            if match.group(2):
                decided.append(match.group(1))
    return questions, decided


def rounds_in(rounds_text):
    rounds, number = {}, None
    for line in rounds_text.splitlines():
        heading = ROUND_HEADING.match(line)
        if heading:
            number = int(heading.group(1))
            rounds[number] = []
        elif number is not None:
            rounds[number].append(line)
    return rounds


def section(lines, title):
    found, inside = [], False
    for line in lines:
        if line.startswith("### "):
            inside = line.strip() == f"### {title}"
            continue
        if inside:
            found.append(line)
    return found


def entries_in(chosen_lines):
    entries, current = {}, None
    for line in chosen_lines:
        entry = ANSWER_ENTRY.match(line)
        if entry:
            current = entry.group(1)
            entries[current] = (entry.group(2).strip(), [])
        elif current and line.startswith("  "):
            entries[current][1].append(line)
    return entries


def problems_in_entry(question, sentence, body):
    problems = []
    nodes = [index for index, line in enumerate(body) if line.startswith("  - 「")]
    if not nodes:
        problems.append(f"{question}: 마디(「…」)가 없다")
    for position, start in enumerate(nodes):
        end = nodes[position + 1] if position + 1 < len(nodes) else len(body)
        children = [line.strip() for line in body[start + 1:end] if line.startswith("    - ")]
        for field in NODE_FIELDS:
            if not any(child.startswith(f"- {field}") and child[len(field) + 2:].strip() for child in children):
                problems.append(f"{question}: 마디 {body[start].strip()[2:]} 에 {field[:-1]} 이 없다")
    for field in ("뒤집을 조건:", "영토:"):
        if not any(line.startswith(f"  - {field}") and line[len(field) + 4:].strip() for line in body):
            problems.append(f"{question}: {field[:-1]} 이 없다")
    if not sentence:
        problems.append(f"{question}: 고른 답 문장이 없다")
    return problems


def problems_in_answer(question, rounds, number, seen=()):
    entries = entries_in(section(rounds.get(number, []), "고른 답"))
    if question not in entries:
        return [f"{question}: 차례 {number} 의 고른 답에 없다"]
    sentence, body = entries[question]
    same = SAME_AS_ROUND.match(sentence)
    if not same:
        return problems_in_entry(question, sentence, body)
    earlier = int(same.group(1))
    if earlier in seen or earlier not in rounds:
        return [f"{question}: 차례 {number} 가 가리킨 차례 {earlier} 를 따라갈 수 없다"]
    return problems_in_answer(question, rounds, earlier, seen + (number,))


def check(topic_dir):
    questions, decided = questions_in((topic_dir / "map.md").read_text(encoding="utf-8"))
    rounds = rounds_in((topic_dir / "rounds.md").read_text(encoding="utf-8"))
    if not rounds:
        return ["rounds.md 에 차례가 없다"]
    last = max(rounds)
    problems = []
    purpose = [line for line in rounds[last] if line.startswith("- 요청의 목적:")]
    if not purpose or not purpose[0][len("- 요청의 목적:"):].strip():
        problems.append(f"차례 {last} 에 요청의 목적이 없다")
    if decided:
        for question in decided:
            problems.extend(problems_in_answer(question, rounds, last))
    else:
        answers = (topic_dir / "answers.md").read_text(encoding="utf-8") if (topic_dir / "answers.md").is_file() else ""
        headings = set(re.findall(r"^## (Q\d+)\b", answers, re.MULTILINE))
        problems.extend(f"{question}: answers.md 에 절이 없다" for question in questions if question not in headings)
    return problems


def main(argv):
    if len(argv) != 1 or not Path(argv[0]).is_dir():
        print("usage: check_rounds.py <주제 폴더>", file=sys.stderr)
        return 2
    problems = check(Path(argv[0]))
    for problem in problems:
        print(problem)
    print(f"고칠 줄: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
