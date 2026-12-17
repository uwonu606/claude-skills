#!/usr/bin/env python3
"""PostToolUse hook: Write·Edit·MultiEdit 가 쓴 글에 이 session 의 사용자 말이 길게 그대로 들어갔으면 agent 에게 알린다.

막지 않고 알리기만 한다. Claude Code hook 계약: stdin 으로 JSON 을 받고, stdout 의 JSON 에
hookSpecificOutput.additionalContext 를 두면 agent 의 context 에 실린다.
https://docs.claude.com/en/docs/claude-code/hooks
"""
import json
import re
import sys
from pathlib import Path

MIN_CHARS = 25
MIN_WORDS = 4
KEEP_VERBATIM = (
    re.compile(r"(^|/)INTENT-[^/]*\.md$"),
    re.compile(r"/\.claude/projects/[^/]+/memory/"),
    re.compile(r"/co-write/"),
)
DROPPED_BLOCKS = re.compile(
    r"<(system-reminder|local-command-[a-z-]+|command-name|command-message)>.*?</\1>",
    re.DOTALL,
)


def squeeze(text):
    return re.sub(r"\s+", " ", text).strip()


def written_text(tool_input):
    parts = [tool_input.get("content"), tool_input.get("new_string")]
    parts += [edit.get("new_string") for edit in tool_input.get("edits") or []]
    return "\n".join(part for part in parts if part)


def typed_text(entry):
    if entry.get("type") != "user" or entry.get("isMeta"):
        return ""
    content = entry.get("message", {}).get("content")
    if isinstance(content, list):
        if any(part.get("type") == "tool_result" for part in content):
            return ""
        content = "\n".join(part.get("text", "") for part in content if part.get("type") == "text")
    if not isinstance(content, str):
        return ""
    return DROPPED_BLOCKS.sub("", content).replace("<command-args>", "").replace("</command-args>", "")


def user_messages(transcript_path):
    messages = []
    try:
        lines = Path(transcript_path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return messages
    for line in lines:
        try:
            text = squeeze(typed_text(json.loads(line)))
        except (json.JSONDecodeError, AttributeError):
            continue
        if text:
            messages.append(text)
    return messages


def longest_shared(message, written):
    best = ""
    start = 0
    while start + MIN_CHARS <= len(message):
        if message[start:start + MIN_CHARS] not in written:
            start += 1
            continue
        end = start + MIN_CHARS
        while end < len(message) and message[start:end + 1] in written:
            end += 1
        if end - start > len(best):
            best = message[start:end]
        start = end
    return best


def copied_passages(messages, written):
    written = squeeze(written)
    found = []
    for message in messages:
        shared = longest_shared(message, written)
        if len(shared.split()) >= MIN_WORDS and shared not in found:
            found.append(shared)
    return found


def main():
    event = json.load(sys.stdin)
    tool_input = event.get("tool_input") or {}
    path = tool_input.get("file_path", "")
    if any(pattern.search(path) for pattern in KEEP_VERBATIM):
        return
    passages = copied_passages(user_messages(event.get("transcript_path", "")), written_text(tool_input))
    if not passages:
        return
    quoted = "\n".join(f'- "{passage}"' for passage in passages)
    notice = (
        f"방금 {path} 에 쓴 글에 사용자의 말이 그대로 들어갔다:\n{quoted}\n"
        "사용자의 말은 방향이다. 사용자가 그대로 쓰라고 한 말이나 말을 남기는 것이 일인 기록이 아니면, "
        "그 뜻을 이루는 더 나은 문장으로 다시 쓴다. 그대로 둔다면 까닭을 답의 `agent 의 결정`에 적는다."
    )
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": notice}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
