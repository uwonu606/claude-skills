#!/usr/bin/env python3
"""Run Google Antigravity CLI (`agy -p`) once and print a verdict, run metadata, and Gemini's answer.

Usage: ask.py [--cwd DIR] PROMPT [-- AGY_FLAG ...]
PROMPT '-' reads the prompt from stdin. Flags after '--' go to agy unchanged.
Exit status: 0 verdict ok, 2 verdict check, 1 verdict fail.
"""
import json
import os
import re
import shutil
import subprocess
import sys

SOFT_DENY = re.compile(r"auto-denied|denied automatically")
PLAN_LINK = re.compile(r"(/[^\s)\]`'\"]*/\.gemini/antigravity-cli/brain/[^\s)\]`'\"]*\.md)")
AGY_ERROR = re.compile(r"^AGY_ERROR: (\{.*\})$", re.M)
READ_ONLY_COMMANDS = ["ls", "git status", "git diff", "git log", "git show"]
DEFAULTS = [
    ("--model", ["--model", "gemini-4-neon"]),
    ("--effort", ["--effort", "low"]),
    ("--mode", ["--mode", "plan"]),
    ("--print-timeout", ["--print-timeout", "300s"]),
    ("--settings", ["--settings", json.dumps(
        {"permissions": {"allow": [f"command({c})" for c in READ_ONLY_COMMANDS]}})]),
]
RESERVED = ("-p", "--print", "--prompt", "--output-format", "--input-format")


def find_agy():
    path = shutil.which("agy") or os.path.expanduser("~/.local/bin/agy")
    return path if os.path.exists(path) else None


def has_flag(flags, name):
    return any(f == name or f.startswith(name + "=") for f in flags)


def flag_value(flags, name):
    for i, f in enumerate(flags):
        if f == name and i + 1 < len(flags):
            return flags[i + 1]
        if f.startswith(name + "="):
            return f.split("=", 1)[1]
    return ""


def parse_argv(argv):
    if "--" in argv:
        i = argv.index("--")
        own, agy_flags = argv[:i], argv[i + 1:]
    else:
        own, agy_flags = argv, []
    cwd = "."
    if own[:1] == ["--cwd"] and len(own) >= 2:
        cwd, own = own[1], own[2:]
    if len(own) != 1:
        return None
    return cwd, own[0], agy_flags


def agy_error_reason(payload):
    try:
        return json.loads(payload).get("reason", "")
    except (json.JSONDecodeError, AttributeError):
        return payload


def emit(verdict, reasons, meta, stderr, response, plan_files):
    print(f"verdict: {verdict}" + (" · " + " · ".join(reasons) if reasons else ""))
    print(" ".join(f"{k}={v}" for k, v in meta.items() if v not in (None, "")))
    if stderr.strip():
        print("--- stderr (last 20 lines)")
        print("\n".join(stderr.strip().splitlines()[-20:]))
    print("--- response")
    print(response.rstrip())
    for path in plan_files:
        print(f"--- plan file {path}")
        try:
            with open(path, encoding="utf-8") as f:
                print(f.read().rstrip())
        except OSError as e:
            print(f"(unreadable: {e})")
    return {"ok": 0, "check": 2, "fail": 1}[verdict]


def main():
    parsed = parse_argv(sys.argv[1:])
    if not parsed:
        print(__doc__.strip())
        return 1
    cwd, prompt, agy_flags = parsed
    reserved = [r for r in RESERVED if has_flag(agy_flags, r)]
    if reserved:
        print(f"verdict: fail · {', '.join(reserved)} is set by ask.py; remove it from the agy flags")
        return 1
    agy = find_agy()
    if not agy:
        print("verdict: fail · agy not found; install it: https://antigravity.google/docs/cli/install")
        return 1
    if prompt == "-":
        prompt = sys.stdin.read()

    model_given = has_flag(agy_flags, "--model")
    added = []
    for name, default in DEFAULTS:
        if name == "--effort" and model_given:
            continue
        if not has_flag(agy_flags, name):
            added += default
    cmd = [agy, "-p", prompt, "--output-format", "json"] + added + agy_flags

    run = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    stderr = run.stderr
    try:
        env = json.loads(run.stdout.strip().splitlines()[-1]) if run.stdout.strip() else {}
    except json.JSONDecodeError:
        env = {}

    response = env.get("response", "") or ""
    if env.get("structured_output") is not None:
        response = json.dumps(env["structured_output"], ensure_ascii=False, indent=2)
    status = env.get("status", "")
    usage = env.get("usage") or {}
    all_flags = added + agy_flags
    meta = {"exit": run.returncode, "status": status,
            "model": flag_value(all_flags, "--model"), "effort": flag_value(all_flags, "--effort"),
            "mode": flag_value(all_flags, "--mode"),
            "conversation_id": env.get("conversation_id"), "seconds": env.get("duration_seconds"),
            "turns": env.get("num_turns"), "input_tokens": usage.get("input_tokens"),
            "output_tokens": usage.get("output_tokens")}

    fails, checks = [], []
    agy_error = AGY_ERROR.search(stderr)
    if not env:
        fails.append("no JSON envelope on stdout")
    if run.returncode != 0:
        reason = env.get("error") or (agy_error_reason(agy_error.group(1)) if agy_error else "")
        fails.append(f"agy exited {run.returncode}: {reason.splitlines()[0] if reason else ''}".strip())
    soft_denied = bool(SOFT_DENY.search(stderr))
    if env and run.returncode == 0 and not response.strip():
        fails.append("empty response: a tool was auto-denied (see stderr)" if soft_denied
                     else "empty response (often quota RESOURCE_EXHAUSTED 429; run `agy usage`)")
    if env and status != "SUCCESS" and response.strip():
        checks.append(f"status {status} with a non-empty response; it may be partial")
    if soft_denied and response.strip():
        checks.append("a tool call was denied automatically; the answer may skip what that tool would have shown")
    plan_files = sorted(set(PLAN_LINK.findall(response)))
    if plan_files:
        checks.append("Gemini answered with a plan file; it may be asking for approval")

    verdict = "fail" if fails else "check" if checks else "ok"
    return emit(verdict, fails + checks, meta, stderr, response, plan_files)


if __name__ == "__main__":
    sys.exit(main())
