import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_reply

FILLED = """**한 일**: 글자 수를 세는 `wc.py` 를 만들었다 → `python3 wc.py a.txt` 가 5 를 냈다

**결과물**: /tmp/work/wc.py · 바탕
- 확인 범위: `python3 wc.py a.txt` 를 한 번 돌려 5 가 나왔다
- 미확인 범위: 빈 파일은 돌려 보지 않았다
- 내보내기 전에: 그대로 둔다

**agent 의 결정**
- 줄바꿈은 세지 않는다 · 까닭: 사용자의 예가 그렇다 · 다르게 정했으면: 6 이 나온다

**임시 선택**
없다

**남은 결정**
- 인코딩: (가) UTF-8 만. 짧다 (나) 자동 판별. 넓다 · 권고: (가). 저장소가 UTF-8 이다 · 이 답을 기다리며 만들지 않은 부분: 없다

**남은 걸음**: 없다

**실패한 확인**: 없다

**실수**: 없다
"""


def problems(text, quick=False):
    return check_reply.check(text, quick)


class CheckReplyTest(unittest.TestCase):
    def test_filled_reply_passes(self):
        self.assertEqual(problems(FILLED), [])

    def test_missing_group(self):
        text = FILLED.replace("**실수**: 없다\n", "")
        self.assertIn("묶음 `실수` 이 없다", problems(text))

    def test_empty_group(self):
        text = FILLED.replace("**임시 선택**\n없다\n", "**임시 선택**\n")
        self.assertTrue(any("`임시 선택` 이 비었다" in p for p in problems(text)))

    def test_result_state_required(self):
        text = FILLED.replace("/tmp/work/wc.py · 바탕", "/tmp/work/wc.py")
        self.assertTrue(any("`· 바탕` 이나 `· draft`" in p for p in problems(text)))

    def test_unchecked_range_cannot_be_none(self):
        text = FILLED.replace("- 미확인 범위: 빈 파일은 돌려 보지 않았다", "- 미확인 범위: 없다")
        self.assertTrue(any("`미확인 범위` 가" in p for p in problems(text)))

    def test_result_sub_line_missing(self):
        text = FILLED.replace("- 내보내기 전에: 그대로 둔다\n", "")
        self.assertTrue(any("`- 내보내기 전에:`" in p for p in problems(text)))

    def test_failed_check_must_be_draft(self):
        text = FILLED.replace("**실패한 확인**: 없다", "**실패한 확인**: `python3 wc.py a.txt` · 4 가 나왔다 · 그때 본 내용: 없다")
        self.assertIn("`실패한 확인` 에 줄이 있는데 결과물이 바탕이다", problems(text))
        self.assertNotIn("`실패한 확인` 에 줄이 있는데 결과물이 바탕이다",
                         problems(text.replace("· 바탕", "· draft")))

    def test_quick_needs_draft_and_disclosure(self):
        found = problems(FILLED, quick=True)
        self.assertIn("`빠르게` 로 만들었는데 결과물이 바탕이다", found)
        self.assertTrue(any("밝힐 것" in p for p in found))
        quick = FILLED.replace("· 바탕", "· draft").replace(
            "- 내보내기 전에: 그대로 둔다", "- 내보내기 전에: 밝힐 것. draft 이고 다시 읽어 정리하지 않았다")
        self.assertEqual(problems(quick, quick=True), [])

    def test_remaining_decision_needs_choices(self):
        text = FILLED.replace("(나) 자동 판별. 넓다 ", "")
        self.assertTrue(any("`남은 결정` 의 줄에" in p for p in problems(text)))

    def test_nothing_built(self):
        text = FILLED.replace(
            "**결과물**: /tmp/work/wc.py · 바탕\n- 확인 범위: `python3 wc.py a.txt` 를 한 번 돌려 5 가 나왔다\n"
            "- 미확인 범위: 빈 파일은 돌려 보지 않았다\n- 내보내기 전에: 그대로 둔다",
            "**결과물**: 없다")
        self.assertEqual(problems(text), [])

    def test_placeholder_left(self):
        text = FILLED.replace("**남은 걸음**: 없다", "**남은 걸음**: <이번에 만들지 않은 것>")
        self.assertTrue(any("placeholder" in p for p in problems(text)))

    def test_placeholder_in_inline_code_is_kept(self):
        text = FILLED.replace("**남은 걸음**: 없다", "**남은 걸음**: `CAUSE-<이름>.md` 의 길 둘째")
        self.assertEqual(problems(text), [])

    def test_cli_reads_stdin(self):
        script = Path(__file__).resolve().parent / "check_reply.py"
        done = subprocess.run([sys.executable, "-I", str(script)], input=FILLED,
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stdout.strip().splitlines()[-1], "고칠 줄: 0")
        done = subprocess.run([sys.executable, "-I", str(script), "--quick"], input=FILLED,
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 1)


if __name__ == "__main__":
    unittest.main()
