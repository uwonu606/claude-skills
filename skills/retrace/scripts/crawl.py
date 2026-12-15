import argparse
import fcntl
import glob
import json
import os
import plistlib
import sys
from contextlib import contextmanager
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import turns

LEDGER_NAME = "crawl.json"
LOCK_NAME = "crawl.lock"
ERRORS_NAME = "crawl.err"
SCHEDULE_LABEL = "retrace.crawl"
SECONDS_BETWEEN_SCHEDULED_RUNS = 3600
RUNS_KEPT = 50
RUNS_SHOWN = 5


def logs_root():
    return os.path.join(os.path.expanduser("~"), ".claude", "projects")


def ledger_path(home):
    return os.path.join(home, LEDGER_NAME)


def read_ledger(home):
    try:
        with open(ledger_path(home), encoding="utf-8") as source:
            return json.load(source)
    except (OSError, json.JSONDecodeError):
        return {"logs": {}, "runs": []}


def write_ledger(home, ledger):
    half_written = ledger_path(home) + ".writing"
    with open(half_written, "w", encoding="utf-8") as target:
        json.dump(ledger, target, ensure_ascii=False, indent=1)
    os.replace(half_written, ledger_path(home))


@contextmanager
def one_crawl_at_a_time(home):
    with open(os.path.join(home, LOCK_NAME), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def store_path(home, log_name):
    return os.path.join(home, turns.STORE_FOLDER, log_name)


def session_logs(root):
    return {os.path.relpath(path, root): path for path in sorted(glob.glob(os.path.join(root, "*", "*.jsonl")))}


def complete_lines_between(path, start, end=None):
    with open(path, "rb") as log:
        log.seek(start)
        unread = log.read() if end is None else log.read(end - start)
    length = unread.rfind(b"\n") + 1
    return unread[:length].decode("utf-8", errors="replace").splitlines(), start + length


def store_files(home):
    root = os.path.join(home, turns.STORE_FOLDER)
    return {os.path.relpath(path, root): path for path in glob.glob(os.path.join(root, "*", "*.jsonl"))}


def bytes_of_whole_lines(path):
    with open(path, "rb") as store:
        return store.read().rfind(b"\n") + 1


def cut_back_what_no_crawl_finished_storing(home, ledger):
    for log_name, stored in store_files(home).items():
        counted = ledger["logs"].get(log_name)
        finished = counted["stored_bytes"] if counted else bytes_of_whole_lines(stored)
        if os.path.getsize(stored) > finished:
            with open(stored, "r+b") as store:
                store.truncate(finished)


def records_each_store_holds(home):
    held, kept_in = {}, {}
    for name, path in store_files(home).items():
        lines = turns.stored_lines(path)
        held[name] = {line["uuid"] for line in lines if line["uuid"]}
        kept_in.update({line["uuid"]: name for line in lines if line["uuid"] and not turns.points_to_another_store(line)})
    return held, kept_in


def turns_among(entries):
    return [entry for entry in entries if not turns.points_to_another_store(entry)]


def nothing_read(home, log_name):
    stored = turns.stored_lines(store_path(home, log_name))
    return {"offset": 0, "stored_bytes": 0, "turns": len(turns_among(stored)), "through": stored[-1]["at"] if stored else "", "typed": None}


def crawl_one(home, log_name, log_path, counted, held, kept_in):
    rewritten = os.path.getsize(log_path) < counted["offset"]
    start, typed = (0, None) if rewritten else (counted["offset"], counted["typed"])
    lines, read_up_to = complete_lines_between(log_path, start)
    entries, typed = turns.entries_in(turns.records_with_a_time(lines), typed, held.setdefault(log_name, set()), kept_in)
    kept_in.update({entry["uuid"]: log_name for entry in turns_among(entries) if entry["uuid"]})
    stored = store_path(home, log_name)
    os.makedirs(os.path.dirname(stored), exist_ok=True)
    with open(stored, "a", encoding="utf-8") as store:
        for entry in entries:
            store.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return {
        "offset": read_up_to,
        "stored_bytes": os.path.getsize(stored),
        "turns": counted["turns"] + len(turns_among(entries)),
        "through": entries[-1]["at"] if entries else counted["through"],
        "typed": typed,
    }


def crawl(root, home):
    os.makedirs(home, exist_ok=True)
    with one_crawl_at_a_time(home):
        ledger = read_ledger(home)
        cut_back_what_no_crawl_finished_storing(home, ledger)
        logs = session_logs(root)
        grown = {
            name: path for name, path in logs.items()
            if os.path.getsize(path) != ledger["logs"].get(name, {"offset": 0})["offset"]
        }
        held, kept_in = records_each_store_holds(home) if grown else ({}, {})
        new_turns = 0
        for log_name, log_path in grown.items():
            counted = ledger["logs"].get(log_name) or nothing_read(home, log_name)
            ledger["logs"][log_name] = crawl_one(home, log_name, log_path, counted, held, kept_in)
            new_turns += ledger["logs"][log_name]["turns"] - counted["turns"]
            write_ledger(home, ledger)
        run = {"at": datetime.now().astimezone().isoformat(timespec="seconds"), "logs": len(logs), "logs_read": len(grown), "new_turns": new_turns}
        ledger["runs"] = (ledger["runs"] + [run])[-RUNS_KEPT:]
        write_ledger(home, ledger)
    return run


def print_crawl(args):
    run = crawl(args.logs, args.home)
    print(f"logs {run['logs']} · read {run['logs_read']} · new turns {run['new_turns']}")


def print_status(args):
    ledger = read_ledger(args.home)
    by_folder = {}
    for log_name, counted in ledger["logs"].items():
        sessions, kept, through = by_folder.get(os.path.dirname(log_name), (0, 0, ""))
        by_folder[os.path.dirname(log_name)] = (sessions + 1, kept + counted["turns"], max(through, counted["through"]))
    for folder, (sessions, kept, through) in sorted(by_folder.items()):
        print(f"{folder}: sessions {sessions} · turns {kept} · through {turns.to_the_second(turns.local_time(through)) if through else '-'}")
    for run in ledger["runs"][-RUNS_SHOWN:]:
        print(f"run {run['at']}: read {run['logs_read']} of {run['logs']} logs · new turns {run['new_turns']}")
    if not ledger["runs"]:
        print("never crawled")


def identity(log_name, entry):
    return (entry["uuid"] or log_name, entry["at"], entry["role"], entry["text"])


def print_compare(args):
    ledger = read_ledger(args.home)
    stored = [
        identity(log_name, line)
        for log_name in ledger["logs"]
        for line in turns_among(turns.stored_lines(store_path(args.home, log_name)))
    ]
    logs = session_logs(args.logs)
    missing = 0
    for log_name, counted in sorted(ledger["logs"].items()):
        if log_name not in logs:
            continue
        lines, _ = complete_lines_between(logs[log_name], 0, counted["offset"])
        in_log, _ = turns.entries_in(turns.records_with_a_time(lines))
        read_back = {identity(log_name, entry) for entry in turns.stored_entries(store_path(args.home, log_name))}
        absent = [entry for entry in in_log if identity(log_name, entry) not in read_back]
        if absent:
            missing += len(absent)
            print(f"{log_name}: {len(absent)} turns of the log are not stored")
    logs_gone = sum(1 for log_name in ledger["logs"] if log_name not in logs)
    twice = len(stored) - len(set(stored))
    print(f"stored turns {len(stored)} · logs gone {logs_gone} · in a log but not stored {missing} · stored twice {twice}")
    return 1 if missing or twice else 0


def print_schedule(args):
    job = {
        "Label": SCHEDULE_LABEL,
        "ProgramArguments": [sys.executable, "-I", os.path.abspath(__file__), "crawl", "--logs", args.logs, "--home", args.home],
        "StartInterval": SECONDS_BETWEEN_SCHEDULED_RUNS,
        "RunAtLoad": True,
        "ProcessType": "Background",
        "StandardErrorPath": os.path.join(args.home, ERRORS_NAME),
    }
    sys.stdout.write(plistlib.dumps(job).decode("utf-8"))


def main():
    parser = argparse.ArgumentParser(description="Copy every turn of every Claude Code session log into the notes folder once, remembering how far each log was read.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, action, help_line in (
        ("crawl", print_crawl, "read what each log gained since the last crawl"),
        ("status", print_status, "how far each log folder was read and the last runs"),
        ("compare", print_compare, "read the logs again and count turns the store lacks or holds twice"),
        ("schedule", print_schedule, "print a launchd job that crawls every hour"),
    ):
        command = commands.add_parser(name, help=help_line)
        command.add_argument("--logs", default=logs_root(), type=os.path.abspath)
        command.add_argument("--home", default=turns.notes_home(), type=os.path.abspath)
        command.set_defaults(action=action)
    args = parser.parse_args()
    return args.action(args) or 0


if __name__ == "__main__":
    sys.exit(main())
