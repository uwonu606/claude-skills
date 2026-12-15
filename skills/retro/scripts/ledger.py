import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "retrace", "scripts"))
import report

KINDS_TO_SORT = ("바로잡음", "설명")
ROW_BUCKETS = ("settled", "not_automatable", "once", "unknown")
PROPOSAL_KINDS = ("고친다", "만든다", "묻지 않게 한다")
PROPOSAL_FIELDS = ("kind", "title", "existing", "place", "where", "now", "change", "why", "check", "gain", "cost", "recommend", "recommend_reason")
PLACES = ("hook 과 script", "skill 의 글", "CLAUDE.md", "기억 파일")
CHOICES = ("받음", "버림", "미룸")
VERDICTS = ("들었다", "넣지 않았다", "넣었는데 다시 나왔다", "알 수 없다")
UNANSWERED = "답 없음"
ROW_MARK = ("#", "시각", "session")
WORD_MARK = ("시각", "session", "받은 말")
A_CHOICE = r"안건\s*(\d+)\s*(" + "|".join(CHOICES) + r")"
ONE_CHOICE = re.compile(A_CHOICE + r"\s*(?:\((.*)\))?$", re.S)
NEXT_CHOICE = re.compile(r"\s*[·,]\s*(?=" + A_CHOICE.replace("(", "(?:") + r")")
RETRO_NAMED = re.compile(r"회고\s+(\S+?)\s*:")
EVIDENCE_A_REPEATED_MISTAKE_NEEDS = 2


def read_json(path):
    with open(path, encoding="utf-8") as source:
        return json.load(source)


def write_json(path, value):
    half_written = path + ".writing"
    with open(half_written, "w", encoding="utf-8") as target:
        json.dump(value, target, ensure_ascii=False, indent=1)
    os.replace(half_written, path)


def read_ledger(path):
    if not os.path.exists(path):
        return {"read": {"retro": "", "row": None, "word": None}, "asked": [], "items": [], "runs": []}
    return {"asked": [], **read_json(path)}


def retro_named_by(path):
    return os.path.splitext(os.path.basename(path))[0]


def trace_parts(trace_path):
    with open(trace_path, encoding="utf-8") as trace:
        _, sections = report.split_by_heading(trace.read())
    rows = [row for row in report.table_rows(sections.get("궤적 표", [])) if row.get("#", "").isdigit()]
    listed = [row for row in report.table_rows(sections.get("받은 말", [])) if row.get("session")]
    words = [{**row, "#": f"A{position}"} for position, row in enumerate(listed, start=1)]
    return rows, words


def mark_of(entry, fields):
    return {field: entry.get(field, "") for field in fields}


def after_the_mark(entries, mark):
    if mark is None:
        return entries, True
    places = [index for index, entry in enumerate(entries) if mark_of(entry, mark) == mark]
    return (entries[places[-1] + 1:], True) if places else (entries, False)


def unread(trace_path, ledger):
    rows, words = trace_parts(trace_path)
    new_rows, row_mark_found = after_the_mark(rows, ledger["read"]["row"])
    new_words, word_mark_found = after_the_mark(words, ledger["read"]["word"])
    return new_rows, new_words, row_mark_found and word_mark_found


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(row.get(name, "")).replace("|", "\\|") for name in header) + " |" for row in rows]
    return "\n".join(lines)


def items_with(ledger, *statuses):
    return [item for item in ledger["items"] if item["status"] in statuses]


def brief(args):
    ledger = read_ledger(args.ledger)
    rows, words, mark_found = unread(args.trace, ledger)
    last_retro = ledger["read"]["retro"]
    opening = f"지난 회고({last_retro})가 읽은 곳 뒤에 쌓인 것이다." if last_retro else "장부에 지난 회고가 없다. 궤적 파일의 전부가 새 것이다."
    if not mark_found:
        opening = "지난 회고가 마지막으로 읽은 줄을 궤적 파일에서 찾지 못했다. 궤적을 처음부터 다시 세운 것일 수 있어, 궤적 파일의 전부를 새 것으로 본다."
    taken, waiting, turned_down = items_with(ledger, "받음"), items_with(ledger, UNANSWERED), items_with(ledger, "버림", "미룸")
    parts = [
        f"# 회고 brief\n\n{opening}",
        f"궤적 파일: `{os.path.abspath(args.trace)}`",
        "## 사용자의 물음\n\n" + ("\n".join(f"- {asked}" for asked in args.asked) if args.asked else "없다."),
        "## 새 개입\n\n" + (table(["#", "시각", "session", "전 → 후", "종류", "계기", "열린 skill", "근거"], rows) if rows else "없다."),
        "## 새 받은 말\n\n" + (table(["#", "시각", "session", "받은 말", "받은 구절"], words) if words else "없다."),
        "## 채점할 지난 안건 (사용자가 받은 것)\n\n" + (table(["id", "title", "check"], taken) if taken else "없다."),
        "## 답이 없던 지난 안건\n\n" + (table(["id", "title", "check"], waiting) if waiting else "없다."),
        "## 다시 올리지 않을 안건 (버림 · 미룸)\n\n" + (table(["id", "title", "status", "reason"], turned_down) if turned_down else "없다."),
    ]
    for path in (args.target, args.ledger):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(args.target, "w", encoding="utf-8") as target:
        target.write("\n\n".join(parts) + "\n")
    write_json(args.ledger, {**ledger, "asked": args.asked})
    print(f"새 개입 {len(rows)} · 새 받은 말 {len(words)} · 채점할 안건 {len(taken)} · 답 없던 안건 {len(waiting)} · 사용자의 물음 {len(args.asked)}")
    if not mark_found:
        print(opening)
    return 0


def filled(value):
    return bool(str(value or "").strip())


def problems_in_proposal(position, proposal, row_numbers, word_names):
    name = f"안건 {position}"
    found = [f"{name}: `{field}` 가 비었다" for field in PROPOSAL_FIELDS if not filled(proposal.get(field))]
    for field, allowed in (("kind", PROPOSAL_KINDS), ("place", PLACES), ("recommend", CHOICES)):
        if filled(proposal.get(field)) and proposal[field] not in allowed:
            found.append(f"{name}: `{field}` 가 {' · '.join(allowed)} 가운데 하나가 아니다")
    rows, words, mistakes = (proposal.get(key, []) for key in ("evidence_rows", "evidence_accepted", "evidence_mistakes"))
    if not rows and not words and not mistakes:
        found.append(f"{name}: 근거가 된 개입, 받은 말, 실수 줄이 없다")
    if mistakes and len(rows) + len(mistakes) < EVIDENCE_A_REPEATED_MISTAKE_NEEDS:
        found.append(f"{name}: 실수 줄 하나만으로 낸 안건이다. 되풀이된 실수만 안건으로 낸다")
    found += [f"{name}: 행 {number} 는 궤적 표에 없다" for number in rows if number not in row_numbers]
    found += [f"{name}: {word} 는 받은 말에 없다" for word in words if word not in word_names]
    return found


def problems_in(draft, trace_path, ledger):
    all_rows, all_words = trace_parts(trace_path)
    new_rows, new_words, _ = unread(trace_path, ledger)
    row_numbers = {int(row["#"]) for row in all_rows}
    word_names = {word["#"] for word in all_words}
    found, sorted_rows, grouped_words = [], set(), set()
    for position, proposal in enumerate(draft.get("proposals", []), start=1):
        found += problems_in_proposal(position, proposal, row_numbers, word_names)
        sorted_rows.update(proposal.get("evidence_rows", []))
        grouped_words.update(proposal.get("evidence_accepted", []))
    advised = [CHOICES.index(proposal["recommend"]) for proposal in draft.get("proposals", []) if proposal.get("recommend") in CHOICES]
    if advised != sorted(advised):
        found.append("안건의 차례가 받음 · 버림 · 미룸 으로 권한 차례가 아니다")
    for bucket in ROW_BUCKETS:
        for entry in draft.get(bucket, []):
            found += [f"{bucket}: 행 {number} 는 궤적 표에 없다" for number in entry.get("rows", []) if number not in row_numbers]
            sorted_rows.update(entry.get("rows", []))
    for group in draft.get("waits_kept", []):
        found += [f"waits_kept: {word} 는 받은 말에 없다" for word in group.get("accepted", []) if word not in word_names]
        grouped_words.update(group.get("accepted", []))
    found += [
        f"행 {row['#']}({row['종류']}) 이 어느 묶음에도 없다"
        for row in new_rows if row.get("종류") in KINDS_TO_SORT and int(row["#"]) not in sorted_rows
    ]
    found += [f"받은 말 {word['#']} 이 어느 묶음에도 없다" for word in new_words if word["#"] not in grouped_words]
    answers = draft.get("answers", [])
    for position, answer in enumerate(answers, start=1):
        if not filled(answer.get("asked")) or not filled(answer.get("answer")):
            found.append(f"answers {position}: `asked` 나 `answer` 가 비었다")
        if not answer.get("evidence_rows") and not filled(answer.get("evidence")):
            found.append(f"answers {position}: 가리킨 행도 그 밖의 근거도 없다")
        found += [f"answers {position}: 행 {number} 는 궤적 표에 없다" for number in answer.get("evidence_rows", []) if number not in row_numbers]
    answered = {answer.get("asked") for answer in answers}
    found += [f"사용자의 물음에 답이 없다: {question}" for question in ledger["asked"] if question not in answered]
    scores = {score.get("id"): score for score in draft.get("scores", [])}
    found += [f"지난 안건 {item['id']} 의 채점이 없다" for item in items_with(ledger, "받음") if item["id"] not in scores]
    found += [f"scores {name}: `verdict` 가 {' · '.join(VERDICTS)} 가운데 하나가 아니다" for name, score in scores.items() if score.get("verdict") not in VERDICTS]
    found += [f"scores {name}: 장부에서 사용자가 받은 안건이 아니다" for name in scores if name not in {item["id"] for item in items_with(ledger, "받음")}]
    if not filled(draft.get("summary")):
        found.append("`summary` 가 비었다")
    return found


def check(args):
    found = problems_in(read_json(args.draft), args.trace, read_ledger(args.ledger))
    print("\n".join(found) if found else "ok")
    return 1 if found else 0


def close(args):
    ledger = read_ledger(args.ledger)
    draft = read_json(args.draft)
    retro = retro_named_by(args.draft)
    if any(run["retro"] == retro for run in ledger["runs"]):
        print(f"장부에 이미 {retro} 회고가 있다. 회고 파일의 이름을 바꿔 닫는다")
        return 1
    found = problems_in(draft, args.trace, ledger)
    if found:
        print("\n".join(found))
        return 1
    rows, words, _ = unread(args.trace, ledger)
    by_id = {item["id"]: item for item in ledger["items"]}
    for score in draft.get("scores", []):
        by_id[score["id"]].setdefault("verdicts", []).append({"retro": retro, "verdict": score["verdict"], "evidence": score.get("evidence", "")})
    for position, proposal in enumerate(draft.get("proposals", []), start=1):
        ledger["items"].append({
            "id": f"{retro}-{position}", "retro": retro, "position": position, "title": proposal["title"],
            "kind": proposal["kind"], "check": proposal["check"], "status": UNANSWERED, "reason": "",
        })
    ledger["read"] = {
        "retro": retro,
        "row": mark_of(rows[-1], ROW_MARK) if rows else ledger["read"]["row"],
        "word": mark_of(words[-1], WORD_MARK) if words else ledger["read"]["word"],
    }
    ledger["runs"].append({"retro": retro, "asked": ledger["asked"], "rows": [int(row["#"]) for row in rows], "accepted": [word["#"] for word in words]})
    write_json(args.ledger, {**ledger, "asked": []})
    print(f"ok: 안건 {len(draft.get('proposals', []))}개를 장부에 넣었고, 개입 {len(rows)}개와 받은 말 {len(words)}개를 읽은 것으로 적었다")
    return 0


def choices_in(answer):
    named = RETRO_NAMED.match(answer.strip())
    said_about_proposals = answer.strip()[named.end():] if named else answer
    chosen, not_read = [], []
    for part in NEXT_CHOICE.split(said_about_proposals):
        choice = ONE_CHOICE.match(part.strip())
        if choice:
            chosen.append((int(choice.group(1)), choice.group(2), (choice.group(3) or "").strip()))
        elif part.strip():
            not_read.append(f"'{part.strip()}'")
    return chosen, not_read


def decide(args):
    ledger = read_ledger(args.ledger)
    named = RETRO_NAMED.match(args.answer.strip())
    if not named and not ledger["runs"]:
        print("적지 않았다. 장부에 닫은 회고가 없다")
        return 1
    retro = named.group(1) if named else ledger["runs"][-1]["retro"]
    by_position = {item["position"]: item for item in ledger["items"] if item["retro"] == retro}
    chosen, not_read = choices_in(args.answer)
    if not_read:
        print("적지 않았다. 답은 '안건 1 받음 · 안건 2 버림 (까닭)' 의 모양으로 읽는다. 읽지 못한 글: " + ", ".join(not_read))
        return 1
    unknown = [position for position, _, _ in chosen if position not in by_position]
    if not chosen or unknown:
        print(f"적지 않았다. 답에서 고른 안건을 읽지 못했거나 {retro} 회고에 없는 안건이 있다: {unknown or args.answer}")
        return 1
    for position, choice, reason in chosen:
        by_position[position]["status"], by_position[position]["reason"] = choice, reason
    write_json(args.ledger, ledger)
    print(f"회고 {retro}")
    for position, choice, reason in chosen:
        print(f"안건 {position}: {choice}" + (f" ({reason})" if reason else ""))
    left = sorted(position for position, item in by_position.items() if item["status"] == UNANSWERED)
    print("답이 없는 안건: " + (", ".join(str(position) for position in left) if left else "없다"))
    return 0


def main():
    parser = argparse.ArgumentParser(description="The retro ledger: what the last retro read of the trace and what became of each proposal.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, action, more in (("brief", brief, ("target",)), ("check", check, ("draft",)), ("close", close, ("draft",))):
        command = commands.add_parser(name)
        for argument in ("ledger", "trace", *more):
            command.add_argument(argument)
        command.set_defaults(action=action)
    commands.choices["brief"].add_argument("--asked", action="append", default=[], help="a question the user asked, word for word; repeat for each")
    command = commands.add_parser("decide")
    for argument in ("ledger", "answer"):
        command.add_argument(argument)
    command.set_defaults(action=decide)
    args = parser.parse_args()
    return args.action(args)


if __name__ == "__main__":
    sys.exit(main())
