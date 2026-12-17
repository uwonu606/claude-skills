import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).with_name("verbatim_words.py")
SAID = "내가 말하는 건 방향이지 그대로 넣자는 게 아니야. 작은 일은 바로 진행해."


def transcript(directory, entries):
    path = Path(directory) / "t.jsonl"
    path.write_text("\n".join(json.dumps(entry, ensure_ascii=False) for entry in entries), encoding="utf-8")
    return str(path)


def typed(text, **extra):
    return {"type": "user", "message": {"role": "user", "content": text}, **extra}


def run_hook(transcript_path, tool_input):
    event = {"hook_event_name": "PostToolUse", "tool_name": "Write", "transcript_path": transcript_path, "tool_input": tool_input}
    result = subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps(event), capture_output=True, text=True, check=True)
    return result.stdout


class VerbatimWords(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def test_copied_sentence_is_reported(self):
        path = transcript(self.dir, [typed(SAID)])
        out = run_hook(path, {"file_path": "/repo/CLAUDE.md", "content": "- 내가 말하는 건 방향이지 그대로 넣자는 게 아니야.\n"})
        notice = json.loads(out)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("내가 말하는 건 방향이지 그대로 넣자는 게 아니야", notice)

    def test_rewritten_sentence_is_quiet(self):
        path = transcript(self.dir, [typed(SAID)])
        out = run_hook(path, {"file_path": "/repo/CLAUDE.md", "content": "방향은 사용자의 말이 뜻하는 것이고 그 글자가 아니다."})
        self.assertEqual(out, "")

    def test_intent_document_keeps_words(self):
        path = transcript(self.dir, [typed(SAID)])
        out = run_hook(path, {"file_path": "/repo/INTENT-x.md", "content": SAID})
        self.assertEqual(out, "")

    def test_edit_and_multiedit_text_is_checked(self):
        path = transcript(self.dir, [typed(SAID)])
        out = run_hook(path, {"file_path": "/repo/a.md", "edits": [{"old_string": "x", "new_string": SAID}]})
        self.assertNotEqual(out, "")

    def test_skill_text_and_tool_results_are_not_user_words(self):
        entries = [
            typed(SAID, isMeta=True),
            {"type": "user", "message": {"content": [{"type": "tool_result", "content": SAID}]}},
            typed(f"<system-reminder>{SAID}</system-reminder>짧은 말"),
        ]
        path = transcript(self.dir, entries)
        out = run_hook(path, {"file_path": "/repo/a.md", "content": SAID})
        self.assertEqual(out, "")

    def test_slash_command_arguments_are_user_words(self):
        path = transcript(self.dir, [typed(f"<command-name>/intent</command-name>\n<command-args>{SAID}</command-args>")])
        out = run_hook(path, {"file_path": "/repo/a.md", "content": SAID})
        self.assertNotEqual(out, "")

    def test_short_overlap_is_quiet(self):
        path = transcript(self.dir, [typed("claude-md/CLAUDE.md 를 고쳐줘")])
        out = run_hook(path, {"file_path": "/repo/a.md", "content": "claude-md/CLAUDE.md 를 고쳐줘 라는 요청"})
        self.assertEqual(out, "")


if __name__ == "__main__":
    unittest.main()
