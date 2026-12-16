import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_rounds

MAP = "# 지도\n\n## 물음\n- Q1 (정함) 무엇을 남기나\n- Q2 무엇이 있나\n\n## 첫 표\n- Q3 (정함) 표 안의 줄은 물음이 아니다\n"

FULL_ANSWER = """- Q1 · 남긴다
  - 「남긴다」
    - 아이디어: 받은 결정 — M1
    - 따짐: 사용자의 상황에 선다
    - 근거: 받은 결정 — M1 (확인한 사람 1명, 깬 사람 0명)
  - 뒤집을 조건: 깬 사람이 나오면 바꾼다
  - 영토: M1 그대로라는 1명
  - 앞 차례: 처음
"""


def topic(folder, map_text, rounds_text, answers_text=None):
    root = Path(folder)
    (root / "map.md").write_text(map_text, encoding="utf-8")
    (root / "rounds.md").write_text(rounds_text, encoding="utf-8")
    if answers_text is not None:
        (root / "answers.md").write_text(answers_text, encoding="utf-8")
    return root


class CheckRoundsTest(unittest.TestCase):
    def test_full_answer_in_the_last_round_passes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = topic(folder, MAP, "# 차례\n\n## 차례 1 2026-12-17\n- 요청의 목적: 고친다 — \"말\"\n\n### 고른 답\n" + FULL_ANSWER)
            self.assertEqual(check_rounds.check(root), [])

    def test_missing_purpose_node_field_and_flip_condition_are_named(self):
        with tempfile.TemporaryDirectory() as folder:
            broken = FULL_ANSWER.replace("    - 따짐: 사용자의 상황에 선다\n", "").replace("  - 뒤집을 조건: 깬 사람이 나오면 바꾼다\n", "")
            root = topic(folder, MAP, "## 차례 1 2026-12-17\n- 고른 길: 새 조사\n\n### 고른 답\n" + broken)
            self.assertEqual(
                check_rounds.check(root),
                ["차례 1 에 요청의 목적이 없다", "Q1: 마디 「남긴다」 에 따짐 이 없다", "Q1: 뒤집을 조건 이 없다"],
            )

    def test_same_as_an_earlier_round_is_followed_to_that_round(self):
        with tempfile.TemporaryDirectory() as folder:
            rounds = (
                "## 차례 1 2026-12-17\n- 요청의 목적: 고친다\n\n### 고른 답\n" + FULL_ANSWER
                + "\n## 차례 2 2026-12-18\n- 요청의 목적: 차례 1 과 같다\n\n### 고른 답\n- Q1 · 차례 1 과 같다\n"
            )
            self.assertEqual(check_rounds.check(topic(folder, MAP, rounds)), [])

    def test_answer_missing_from_the_last_round_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            root = topic(folder, MAP, "## 차례 1 2026-12-17\n- 요청의 목적: 고친다\n\n### 고른 답\n- Q2 · 다른 물음\n")
            self.assertEqual(check_rounds.check(root), ["Q1: 차례 1 의 고른 답에 없다"])

    def test_without_decided_questions_every_question_needs_a_section_in_answers(self):
        with tempfile.TemporaryDirectory() as folder:
            map_text = "## 물음\n- Q1 무엇을 남기나\n- Q2 무엇이 있나\n"
            root = topic(folder, map_text, "## 차례 1 2026-12-17\n- 요청의 목적: 안다\n", "## Q1 무엇을 남기나\n")
            self.assertEqual(check_rounds.check(root), ["Q2: answers.md 에 절이 없다"])


if __name__ == "__main__":
    unittest.main(verbosity=0)
