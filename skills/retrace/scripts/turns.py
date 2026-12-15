import argparse
import glob
import json
import os
import re
import sys
from datetime import datetime

SKILL_BODY_PREFIX = "Base directory for this skill:"
COMMAND_NAME = re.compile(r"<command-name>(.*?)</command-name>", re.S)
COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
QUOTED = re.compile(r'"([^"]+)"')
TRACE_TABLE_HEADING = "## 궤적 표"
NUMBERED_ROW = re.compile(r"^\|\s*(\d+)\s*\|")
ELISION = "…"
LINE_BREAK_AS_PRINTED = " / "
STORE_FOLDER = "turns"
BARE_COMMAND = re.compile(r"^/[\w:-]+$")
INTERRUPTION_MARK = "[Request interrupted by user"
SAID, ANSWERED, SKILL_LOADED, SKILL_CALLED = "U", "A", "S", "O"
STORE_HOLDING_THE_TURN = "kept_in"


def local_time(timestamp):
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone().replace(microsecond=0)


def moment_argument(text):
    try:
        return datetime.fromisoformat(text).astimezone()
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a local time like '2026-12-10 16:47:31': {text!r}")


def message_text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") == "text")
    return ""


def written_by_a_person(record):
    if record.get("isCompactSummary"):
        return False
    origin = record.get("origin")
    return origin is None or origin.get("kind") == "human"


def as_user_turn(record):
    if record.get("type") != "user" or record.get("isSidechain") or record.get("isMeta"):
        return None
    if not written_by_a_person(record):
        return None
    text = message_text(record.get("message", {}).get("content")).strip()
    if not text or text.startswith((SKILL_BODY_PREFIX, "<local-command", INTERRUPTION_MARK)):
        return None
    name = COMMAND_NAME.search(text)
    if name:
        args = COMMAND_ARGS.search(text)
        text = f"{name.group(1)} {args.group(1).strip() if args else ''}".strip()
    return text


def as_word_sent_while_the_agent_worked(record):
    queued = record.get("attachment")
    if record.get("type") != "attachment" or record.get("isSidechain") or not isinstance(queued, dict):
        return None
    if queued.get("type") != "queued_command" or (queued.get("origin") or {}).get("kind") != "human":
        return None
    return message_text(queued.get("prompt")).strip() or None


def as_assistant_turn(record):
    if record.get("type") != "assistant" or record.get("isSidechain"):
        return None
    return message_text(record.get("message", {}).get("content")).strip() or None


def records_with_a_time(lines):
    for line in lines:
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict) and record.get("timestamp"):
            yield record


def timestamped_records(path):
    with open(path, encoding="utf-8") as log:
        yield from records_with_a_time(log)


def skills_the_agent_opened(record):
    if record.get("type") != "assistant" or record.get("isSidechain"):
        return []
    content = record.get("message", {}).get("content")
    if not isinstance(content, list):
        return []
    opened = [
        part.get("input", {}).get("skill", "?")
        for part in content
        if isinstance(part, dict) and part.get("type") == "tool_use" and part.get("name") == "Skill"
    ]
    return list(dict.fromkeys(opened))


def command_the_user_typed(record):
    text = as_user_turn(record)
    return text.split()[0] if text and text.startswith("/") else None


def skill_whose_body_was_loaded(record):
    if record.get("type") != "user":
        return None
    text = message_text(record.get("message", {}).get("content")).strip()
    if not text.startswith(SKILL_BODY_PREFIX):
        return None
    return os.path.basename(text.splitlines()[0][len(SKILL_BODY_PREFIX):].strip().rstrip("/"))


def opened_by(typed, skill):
    return "user" if typed and typed.lstrip("/").split(":")[-1] == skill else "agent"


def entries_in(records, typed=None, records_already_read=None, kept_by_another_store=None):
    already_read = set() if records_already_read is None else records_already_read
    entries = []
    for record in records:
        if record.get("isSidechain"):
            continue
        found = []
        said = as_user_turn(record) or as_word_sent_while_the_agent_worked(record)
        answered = None if said else as_assistant_turn(record)
        if said:
            found.append({"role": SAID, "text": said})
        if answered:
            found.append({"role": ANSWERED, "text": answered})
        found += [{"role": SKILL_CALLED, "text": skill} for skill in skills_the_agent_opened(record)]
        loaded = skill_whose_body_was_loaded(record)
        if loaded:
            found.append({"role": SKILL_LOADED, "text": loaded, "opener": opened_by(typed, loaded)})
        if record.get("type") == "assistant":
            typed = None
        elif record.get("type") == "user" and not loaded:
            typed = command_the_user_typed(record) or typed
        uuid = record.get("uuid") or ""
        if not found:
            continue
        if uuid:
            if uuid in already_read:
                continue
            already_read.add(uuid)
        if kept_by_another_store and uuid in kept_by_another_store:
            entries.append({"at": record["timestamp"], "uuid": uuid, STORE_HOLDING_THE_TURN: kept_by_another_store[uuid]})
            continue
        entries += [{"at": record["timestamp"], "uuid": uuid, **entry} for entry in found]
    return entries, typed


def notes_home():
    return os.environ.get("RETRACE_HOME") or os.path.join(os.path.expanduser("~"), "retrace-notes")


def points_to_another_store(line):
    return STORE_HOLDING_THE_TURN in line


def readable(line):
    if not isinstance(line, dict) or not isinstance(line.get("uuid"), str):
        return False
    try:
        local_time(line["at"])
    except (KeyError, AttributeError, TypeError, ValueError):
        return False
    if points_to_another_store(line):
        return isinstance(line[STORE_HOLDING_THE_TURN], str)
    if line.get("role") not in (SAID, ANSWERED, SKILL_LOADED, SKILL_CALLED) or not isinstance(line.get("text"), str):
        return False
    return line["role"] != SKILL_LOADED or isinstance(line.get("opener"), str)


def stored_lines(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as stored:
            written = list(stored)
    except OSError:
        return []
    lines = []
    for text in written:
        try:
            line = json.loads(text)
        except ValueError:
            continue
        if readable(line):
            lines.append(line)
    return lines


def turns_by_uuid(path):
    by_uuid = {}
    for line in stored_lines(path):
        if not points_to_another_store(line):
            by_uuid.setdefault(line["uuid"], []).append(line)
    return by_uuid


def stored_entries(path):
    store_root = os.path.dirname(os.path.dirname(os.path.abspath(path)))
    other_stores = {}
    entries = []
    for line in stored_lines(path):
        if not points_to_another_store(line):
            entries.append(line)
            continue
        name = line[STORE_HOLDING_THE_TURN]
        if name not in other_stores:
            other_stores[name] = turns_by_uuid(os.path.join(store_root, name))
        entries += other_stores[name].get(line["uuid"], [])
    return entries


def session_entries(directory):
    by_session = {}
    for path in glob.glob(os.path.join(directory, "*.jsonl")):
        by_session[os.path.basename(path)[:-len(".jsonl")]], _ = entries_in(timestamped_records(path))
    crawled = os.path.join(notes_home(), STORE_FOLDER, os.path.basename(os.path.normpath(directory)), "*.jsonl")
    for path in glob.glob(crawled):
        by_session.setdefault(os.path.basename(path)[:-len(".jsonl")], stored_entries(path))
    return by_session


def turns_of(entries):
    return [(entry["role"], local_time(entry["at"]), entry["text"]) for entry in entries if entry["role"] in (SAID, ANSWERED)]


def skills_loaded_in(entries):
    return [(local_time(entry["at"]), entry["opener"], entry["text"]) for entry in entries if entry["role"] == SKILL_LOADED]


def skill_loaded_last_before(moment, loaded):
    earlier = [skill for skill in loaded if skill[0] <= moment]
    if not earlier:
        return "(none in this session)"
    opened, opener, name = earlier[-1]
    return f"{name} ({opener} opened {stamp(opened)})"


def sessions(directory):
    found = []
    for session, entries in session_entries(directory).items():
        turns = turns_of(entries)
        if turns:
            found.append((turns[0][1], session[:8], turns))
    return sorted(found)


def skills_loaded_by_session(directory):
    return {session[:8]: skills_loaded_in(entries) for session, entries in session_entries(directory).items()}


def stamp(moment):
    return moment.strftime("%m-%d %H:%M")


def to_the_second(moment):
    return moment.strftime("%Y-%m-%d %H:%M:%S")


def user_turns(turns, after):
    return [turn for turn in turns if turn[0] == "U" and (after is None or turn[1] > after)]


def with_user_turns(found, after):
    listed = [(started, session_id, user_turns(turns, after)) for started, session_id, turns in found]
    if after is None:
        return listed
    return [session for session in listed if session[2]]


def read_span(listed):
    moments = [moment for _, _, users in listed for _, moment, _ in users]
    if not moments:
        return "# read nothing"
    return f"# read {to_the_second(min(moments))} ~ {to_the_second(max(moments))} ({len(moments)} user turns)"


def answer_each_user_turn_followed(turns):
    followed = {}
    last_answer = ""
    for index, (role, _, text) in enumerate(turns):
        if role == "A":
            last_answer = text
        else:
            followed[index] = last_answer
    return [followed[index] for index, turn in enumerate(turns) if turn[0] == "U"]


def print_user_turns(directory, width, after, answer_width):
    found = sessions(directory)
    zone = found[0][0].strftime("%Z") if found else ""
    listed = with_user_turns(found, after)
    answers = {session_id: answer_each_user_turn_followed(turns) for _, session_id, turns in found}
    loaded = skills_loaded_by_session(directory)
    print(f"# times in {zone}")
    print(read_span(listed))
    for started, session_id, users in listed:
        print(f"\n## {session_id} {started.strftime('%Y-%m-%d %H:%M')} ({len(users)} user turns)")
        skipped = len(answers[session_id]) - len(users)
        for position, (_, moment, text) in enumerate(users):
            answer = answers[session_id][skipped + position]
            if answer_width:
                print(f"\n    skill before: {skill_loaded_last_before(moment, loaded.get(session_id, []))}")
                print(f"    agent before: {as_printed(answer)[-answer_width:] or '(none in this session)'}")
            print(f"[{stamp(moment)}] {session_id} | {text.replace(chr(10), ' / ')[:width]}")


def print_around(directory, session_id, pattern, before, after, width):
    turns = next((turns for _, found_id, turns in sessions(directory) if found_id == session_id[:8]), [])
    for index, (role, _, text) in enumerate(turns):
        if role == "U" and pattern in text:
            for role_near, moment, text_near in turns[max(0, index - before): index + after + 1]:
                print(f"--- {role_near} [{stamp(moment)} {moment.strftime('%Z')}] {session_id}\n{text_near[:width]}\n")
            return
    print(f"no user turn in {session_id} contains {pattern!r}")


def skill_openings(directory, after):
    openings = []
    for session, entries in session_entries(directory).items():
        for entry in entries:
            moment = local_time(entry["at"])
            if after is not None and moment <= after:
                continue
            if entry["role"] == SAID and entry["text"].startswith("/"):
                openings.append((moment, session[:8], "user", entry["text"].split()[0]))
            elif entry["role"] == SKILL_CALLED:
                openings.append((moment, session[:8], "agent", entry["text"]))
    return sorted(openings)


def print_skill_openings(directory, after):
    openings = skill_openings(directory, after)
    by_agent = sum(1 for opening in openings if opening[2] == "agent")
    print(f"# skills {by_agent} opened by agent, {len(openings) - by_agent} commands typed by user")
    for moment, session_id, opener, name in openings:
        print(f"[{stamp(moment)}] {session_id} | {opener} | {name}")


def quoted_in_trace_table(trace_path):
    quotes = []
    in_table = False
    for line in open(trace_path, encoding="utf-8"):
        if line.startswith("## "):
            in_table = line.strip() == TRACE_TABLE_HEADING
            continue
        row = NUMBERED_ROW.match(line) if in_table else None
        if row:
            quotes.extend((row.group(1), quote) for quote in QUOTED.findall(line))
    return quotes


def as_printed(text):
    return " ".join(text.replace("\n", LINE_BREAK_AS_PRINTED).split())


def said_by_the_user(quote, user_texts):
    pieces = [as_printed(piece) for piece in quote.split(ELISION) if piece.strip()]
    return any(all(piece in text for piece in pieces) for text in user_texts)


def print_quotes_missing_from_logs(trace_path, directories):
    user_texts = [
        as_printed(text)
        for directory in directories
        for _, _, turns in sessions(directory)
        for role, _, text in turns
        if role == "U"
    ]
    quotes = quoted_in_trace_table(trace_path)
    missing = [(row, quote) for row, quote in quotes if not said_by_the_user(quote, user_texts)]
    print(f"# quotes {len(quotes)} in the trace table, {len(user_texts)} user turns read")
    for row, quote in missing:
        print(f'row {row}: "{quote}"')
    print(f"log 에 없는 따옴표: {len(missing)}")


def main():
    parser = argparse.ArgumentParser(description="Claude Code session transcripts as timestamped turns in local time.")
    sub = parser.add_subparsers(dest="command", required=True)
    users = sub.add_parser("users", help="every user turn of every session, oldest session first")
    users.add_argument("directory")
    users.add_argument("--width", type=int, default=600)
    users.add_argument(
        "--answers",
        type=int,
        default=0,
        metavar="CHARACTERS",
        help="above each user turn, the skill loaded last before it and the last CHARACTERS of the agent answer it followed",
    )
    users.add_argument(
        "--after",
        type=moment_argument,
        metavar="'YYYY-MM-DD HH:MM:SS'",
        help="only user turns later than this local time, as printed on the '# read' line; sessions without one are left out",
    )
    around = sub.add_parser("around", help="turns around the first user turn containing PATTERN")
    around.add_argument("directory")
    around.add_argument("session_id")
    around.add_argument("pattern")
    around.add_argument("--before", type=int, default=1)
    around.add_argument("--after", type=int, default=2)
    around.add_argument("--width", type=int, default=2000)
    skills = sub.add_parser("skills", help="every skill the agent opened and every slash command the user typed")
    skills.add_argument("directory")
    skills.add_argument("--after", type=moment_argument, metavar="'YYYY-MM-DD HH:MM:SS'")
    quotes = sub.add_parser("quotes", help="quoted words in the trace table that no user turn in the logs contains")
    quotes.add_argument("trace")
    quotes.add_argument("directories", nargs="+")
    args = parser.parse_args()
    if args.command == "users":
        print_user_turns(args.directory, args.width, args.after, args.answers)
    elif args.command == "skills":
        print_skill_openings(args.directory, args.after)
    elif args.command == "quotes":
        print_quotes_missing_from_logs(args.trace, args.directories)
    else:
        print_around(args.directory, args.session_id, args.pattern, args.before, args.after, args.width)


if __name__ == "__main__":
    main()
