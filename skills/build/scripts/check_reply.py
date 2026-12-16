import re
import sys
from pathlib import Path

GROUPS = ("한 일", "결과물", "agent 의 결정", "임시 선택", "남은 결정", "남은 걸음", "실패한 확인", "실수")
RESULT_LINES = ("확인 범위", "미확인 범위", "내보내기 전에")
RESULT_STATES = ("바탕", "draft")
NONE = "없다"
DISCLOSE = "밝힐 것"
CHOICES = ("(가)", "(나)", "권고:")
GROUP_HEAD = re.compile(r"^\*\*(.+?)\*\*:?\s*(.*)$")
PLACEHOLDER = re.compile(r"<[^<>\n]*[가-힣][^<>\n]*>")
INLINE_CODE = re.compile(r"`[^`\n]*`")


def split_groups(text):
    heads, bodies, current = {}, {}, None
    for line in text.splitlines():
        head = GROUP_HEAD.match(line.strip())
        if head and head.group(1) in GROUPS:
            current = head.group(1)
            heads[current], bodies[current] = head.group(2).strip(), []
        elif current is not None and line.strip():
            bodies[current].append(line.rstrip())
    return heads, bodies


def content(heads, bodies, name):
    return ([heads[name]] if heads[name] else []) + bodies[name]


def is_none(lines):
    return [line.strip().lstrip("- ").strip() for line in lines] == [NONE]


def result_lines(lines):
    found, current = {}, None
    for line in lines:
        stripped = line.strip()
        named = next((name for name in RESULT_LINES if stripped.startswith(f"- {name}:")), None)
        if named and not line.startswith((" ", "\t")):
            current = named
            rest = stripped[len(f"- {named}:"):].strip()
            found[current] = [rest] if rest else []
        elif current is not None:
            found[current].append(stripped)
    return found


def result_problems(heads, bodies, quick):
    if "결과물" not in heads or is_none(content(heads, bodies, "결과물")):
        return []
    problems = []
    head = heads["결과물"]
    state = head.rsplit("·", 1)[-1].strip() if "·" in head else ""
    if state not in RESULT_STATES:
        problems.append("`결과물` 줄이 `· 바탕` 이나 `· draft` 로 끝나지 않는다")
    sub = result_lines(bodies["결과물"])
    for name in RESULT_LINES:
        if name not in sub or not sub[name]:
            problems.append(f"`결과물` 아래에 `- {name}:` 줄이 없거나 비었다")
    if sub.get("미확인 범위") and is_none(sub["미확인 범위"]):
        problems.append("`미확인 범위` 가 \"없다\"다. 줄이 하나 이상 있어야 한다")
    failed = content(heads, bodies, "실패한 확인") if "실패한 확인" in heads else []
    if failed and not is_none(failed) and state == "바탕":
        problems.append("`실패한 확인` 에 줄이 있는데 결과물이 바탕이다")
    if quick:
        if state == "바탕":
            problems.append("`빠르게` 로 만들었는데 결과물이 바탕이다")
        if not " ".join(sub.get("내보내기 전에", [])).startswith(DISCLOSE):
            problems.append("`빠르게` 로 만들었는데 `내보내기 전에` 가 \"밝힐 것\"으로 시작하지 않는다")
    return problems


def decision_problems(heads, bodies):
    lines = content(heads, bodies, "남은 결정") if "남은 결정" in heads else []
    if is_none(lines):
        return []
    return [f"`남은 결정` 의 줄에 (가), (나), 권고: 가운데 빠진 것이 있다: {line.strip()}"
            for line in lines if line.startswith("- ") and not all(mark in line for mark in CHOICES)]


def check(text, quick=False):
    heads, bodies = split_groups(text)
    problems = []
    for name in GROUPS:
        if name not in heads:
            problems.append(f"묶음 `{name}` 이 없다")
        elif not content(heads, bodies, name):
            problems.append(f"묶음 `{name}` 이 비었다. 줄이 없으면 \"없다\"고 적는다")
    problems += result_problems(heads, bodies, quick)
    problems += decision_problems(heads, bodies)
    problems += [f"{number}번 줄에 placeholder `{match}` 가 남았다"
                 for number, line in enumerate(text.splitlines(), 1)
                 for match in PLACEHOLDER.findall(INLINE_CODE.sub("", line))]
    return problems


def main(argv):
    quick = "--quick" in argv
    paths = [arg for arg in argv if arg != "--quick"]
    if len(paths) > 1 or (paths and not Path(paths[0]).is_file()):
        print("usage: check_reply.py [--quick] [<응답 파일>]  (파일이 없으면 stdin)", file=sys.stderr)
        return 2
    text = Path(paths[0]).read_text(encoding="utf-8") if paths else sys.stdin.read()
    problems = check(text, quick)
    for problem in problems:
        print(problem)
    print(f"고칠 줄: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
