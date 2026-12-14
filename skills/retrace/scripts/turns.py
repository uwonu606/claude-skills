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
SAID_FILE_NAME = "said.jsonl"
TRANSCRIPT_TAIL_BYTES = 400_000
ANSWER_TAIL_CHARACTERS = 1500
BARE_COMMAND = re.compile(r"^/[\w:-]+$")
INTERRUPTION_MARK = "[Request interrupted by user"
OPENINGS_THE_HARNESS_WRITES = (
    "<task-notification>",
    "Another Claude session sent a message",
    INTERRUPTION_MARK,
    "[SYSTEM NOTIFICATION",
)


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


def timestamped_records(path):
    for line in open(path, encoding="utf-8"):
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if record.get("timestamp"):
            yield record


def skills_the_agent_opened(record):
    if record.get("type") != "assistant" or record.get("isSidechain"):
        return []
    content = record.get("message", {}).get("content")
    if not isinstance(content, list):
        return []
    return [
        part.get("input", {}).get("skill", "?")
        for part in content
        if isinstance(part, dict) and part.get("type") == "tool_use" and part.get("name") == "Skill"
    ]


def command_the_user_typed(record):
    text = as_user_turn(record)
    return text.split()[0] if text and text.startswith("/") else None


def skills_loaded(path):
    loaded = []
    typed = None
    for record in timestamped_records(path):
        if record.get("isSidechain"):
            continue
        if record.get("type") == "assistant":
            typed = None
            continue
        if record.get("type") != "user":
            continue
        text = message_text(record.get("message", {}).get("content")).strip()
        if text.startswith(SKILL_BODY_PREFIX):
            name = os.path.basename(text.splitlines()[0][len(SKILL_BODY_PREFIX):].strip().rstrip("/"))
            opener = "user" if typed and typed.lstrip("/").split(":")[-1] == name else "agent"
            loaded.append((local_time(record["timestamp"]), opener, name))
            continue
        typed = command_the_user_typed(record) or typed
    return loaded


def skill_loaded_last_before(moment, loaded):
    earlier = [skill for skill in loaded if skill[0] <= moment]
    if not earlier:
        return "(none in this session)"
    opened, opener, name = earlier[-1]
    return f"{name} ({opener} opened {stamp(opened)})"


def read_session(path):
    turns = []
    for record in timestamped_records(path):
        timestamp = record["timestamp"]
        user_text = as_user_turn(record) or as_word_sent_while_the_agent_worked(record)
        if user_text:
            turns.append(("U", local_time(timestamp), user_text))
            continue
        assistant_text = as_assistant_turn(record)
        if assistant_text:
            turns.append(("A", local_time(timestamp), assistant_text))
    return turns


def sessions(directory):
    found = []
    for path in glob.glob(os.path.join(directory, "*.jsonl")):
        turns = read_session(path)
        if turns:
            found.append((turns[0][1], os.path.basename(path)[:8], turns))
    return sorted(found + sessions_whose_log_is_gone(directory))


def said_file():
    home = os.environ.get("RETRACE_HOME") or os.path.join(os.path.expanduser("~"), "retrace-notes")
    return os.path.join(home, SAID_FILE_NAME)


def last_answer_in(transcript_path):
    try:
        with open(transcript_path, "rb") as transcript:
            transcript.seek(0, os.SEEK_END)
            transcript.seek(max(0, transcript.tell() - TRANSCRIPT_TAIL_BYTES))
            lines = transcript.read().decode("utf-8", errors="ignore").splitlines()
    except OSError:
        return ""
    for line in reversed(lines):
        try:
            answer = as_assistant_turn(json.loads(line))
        except (json.JSONDecodeError, AttributeError):
            continue
        if answer:
            return answer[-ANSWER_TAIL_CHARACTERS:]
    return ""


def record_what_the_user_said(hook_input, moment):
    said = (hook_input.get("prompt") or "").strip()
    if not said or BARE_COMMAND.match(said) or said.startswith(OPENINGS_THE_HARNESS_WRITES):
        return None
    transcript_path = hook_input.get("transcript_path") or ""
    entry = {
        "time": moment.isoformat(timespec="seconds"),
        "session": hook_input.get("session_id") or "",
        "cwd": hook_input.get("cwd") or "",
        "log_folder": os.path.basename(os.path.dirname(transcript_path)),
        "said": said,
        "before": last_answer_in(transcript_path),
    }
    path = said_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as record_file:
        record_file.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def record_from_hook():
    try:
        record_what_the_user_said(json.load(sys.stdin), datetime.now().astimezone().replace(microsecond=0))
    except Exception as problem:
        print(f"retrace record skipped: {problem}", file=sys.stderr)


def recorded_entries():
    try:
        lines = open(said_file(), encoding="utf-8").read().splitlines()
    except OSError:
        return []
    entries = []
    for line in lines:
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict):
            entries.append(entry)
    return entries


def moment_recorded(entry):
    try:
        return datetime.fromisoformat(entry["time"]).astimezone()
    except (KeyError, TypeError, ValueError):
        return None


def sessions_whose_log_is_gone(directory):
    by_session = {}
    for entry in recorded_entries():
        session = entry.get("session") or ""
        if entry.get("log_folder") != os.path.basename(os.path.normpath(directory)) or not session:
            continue
        if os.path.exists(os.path.join(directory, session + ".jsonl")):
            continue
        moment = moment_recorded(entry)
        if moment is None or not entry.get("said"):
            continue
        turns = by_session.setdefault(session, [])
        if entry.get("before"):
            turns.append(("A", moment, entry["before"]))
        turns.append(("U", moment, entry["said"]))
    return sorted((turns[0][1], session[:8], turns) for session, turns in by_session.items())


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
    loaded = {os.path.basename(path)[:8]: skills_loaded(path) for path in glob.glob(os.path.join(directory, "*.jsonl"))}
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
    for path in glob.glob(os.path.join(directory, "*.jsonl")):
        session_id = os.path.basename(path)[:8]
        for record in timestamped_records(path):
            moment = local_time(record["timestamp"])
            if after is not None and moment <= after:
                continue
            command = command_the_user_typed(record)
            if command:
                openings.append((moment, session_id, "user", command))
            for skill in skills_the_agent_opened(record):
                openings.append((moment, session_id, "agent", skill))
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
    sub.add_parser("record", help="UserPromptSubmit hook: append what the user just said to the record file")
    quotes = sub.add_parser("quotes", help="quoted words in the trace table that no user turn in the logs contains")
    quotes.add_argument("trace")
    quotes.add_argument("directories", nargs="+")
    args = parser.parse_args()
    if args.command == "record":
        record_from_hook()
    elif args.command == "users":
        print_user_turns(args.directory, args.width, args.after, args.answers)
    elif args.command == "skills":
        print_skill_openings(args.directory, args.after)
    elif args.command == "quotes":
        print_quotes_missing_from_logs(args.trace, args.directories)
    else:
        print_around(args.directory, args.session_id, args.pattern, args.before, args.after, args.width)


if __name__ == "__main__":
    main()
