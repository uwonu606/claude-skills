import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_note

FILLED = """# 2026-12-17 배포 지연 공유

## 사용자의 말

어제 배포가 <아마> 두 시간 늦었어. 원인은 아직 몰라.

## 초안

[공유] 12/16(화) 배포가 두 시간 늦었습니다.

## 영향

결제 화면이 14:00~16:00 에 옛 판으로 보였습니다.

## 출처 노트

사용자 말: 지연 시간과 영향 받은 화면
네 결정: 영향을 첫 줄 뒤에 둠
찾은 사실: 없음
보탠 내용: "어제"를 12/16(화)로 바꿈, Slack 공유 행
고친 낱말: 늦었어 → 늦었습니다
뺀 사실: 없음
확인할 항목: 영향 시각 14:00~16:00

## 남은 빈칸

- 원인: 독자가 둘째 줄에서 왜 늦었는지 묻는다 · 글에서: 모른다고 씀 · 다음 일: 사용자가 배포 담당에게 원인을 묻는다
"""

GAPS = Path(__file__).resolve().parent.parent / "references" / "gaps.md"


def gaps_template():
    text = GAPS.read_text(encoding="utf-8")
    return re.search(r"```\n(## 남은 빈칸\n.*?)```", text, re.DOTALL).group(1)


class CheckNoteTest(unittest.TestCase):
    def test_filled_note_passes(self):
        self.assertEqual(check_note.check(FILLED), [])

    def test_heading_inside_draft_is_not_a_section(self):
        self.assertNotIn("영향", check_note.split_sections(FILLED))

    def test_placeholder_in_user_words_is_kept(self):
        self.assertFalse(any("placeholder" in p for p in check_note.check(FILLED)))

    def test_missing_section_is_named(self):
        broken = FILLED.replace("## 초안\n", "")
        self.assertEqual(check_note.check(broken), ["절 `## 초안` 이 없다"])

    def test_missing_and_empty_note_labels_are_named(self):
        broken = FILLED.replace("뺀 사실: 없음\n", "").replace("찾은 사실: 없음", "찾은 사실:")
        self.assertEqual(
            check_note.check(broken),
            ["출처 노트에 `찾은 사실:` 줄이 없거나 비었다", "출처 노트에 `뺀 사실:` 줄이 없거나 비었다"],
        )

    def test_gap_without_next_step_is_named(self):
        broken = FILLED.replace(" · 다음 일: 사용자가 배포 담당에게 원인을 묻는다", "")
        problems = check_note.check(broken)
        self.assertEqual(len(problems), 1)
        self.assertIn("`다음 일:`", problems[0])

    def test_gap_without_name_is_named(self):
        broken = FILLED.replace("- 원인: 독자가 둘째 줄에서 왜 늦었는지 묻는다 · ", "- ")
        self.assertTrue(any("빈칸이 없다" in p for p in check_note.check(broken)))

    def test_empty_gap_section_passes(self):
        empty = FILLED.split("## 남은 빈칸")[0] + "## 남은 빈칸\n"
        self.assertEqual(check_note.check(empty), [])

    def test_gaps_template_fails_only_on_placeholders(self):
        note = FILLED.split("## 남은 빈칸")[0] + gaps_template()
        problems = check_note.check(note)
        self.assertTrue(problems)
        self.assertEqual([p for p in problems if "placeholder" not in p], [])

    def test_placeholder_in_draft_is_named(self):
        broken = FILLED.replace("두 시간 늦었습니다", "<지연 시간> 늦었습니다")
        self.assertEqual(len(check_note.check(broken)), 1)

    def test_main_without_file_returns_usage_code(self):
        self.assertEqual(check_note.main([]), 2)


if __name__ == "__main__":
    unittest.main()
