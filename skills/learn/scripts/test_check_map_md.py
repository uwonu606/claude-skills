import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_map_md

FORMAT = Path(__file__).resolve().parent.parent / "references" / "map-format.md"


def example():
    text = FORMAT.read_text(encoding="utf-8")
    return re.search(r"```markdown\n(---\n.*?)```", text, re.DOTALL).group(1)


class CheckMapMdTest(unittest.TestCase):
    def test_example_in_map_format_passes(self):
        self.assertEqual(check_map_md.check(example()), [])

    def test_missing_why_is_named(self):
        broken = re.sub(r"^why:.*\n", "", example(), flags=re.MULTILINE)
        self.assertEqual(
            check_map_md.check(broken),
            ["2단계 이유 세우기: frontmatter 에 `why` 가 없거나 비었다"],
        )

    def test_skipped_why_needs_no_answer(self):
        skipped = re.sub(r"^why:.*$", "why: 없음", example(), flags=re.MULTILINE)
        skipped = re.sub(r"## 이유에 대한 답.*?\n\n", "", skipped, flags=re.DOTALL)
        self.assertEqual(check_map_md.check(skipped), [])

    def test_answer_without_place_is_named(self):
        broken = example().replace(" — 커밋 다시 쓰기", "")
        self.assertEqual(
            check_map_md.check(broken),
            [
                "5단계 1: `## 이유에 대한 답` 의 줄에 ` — ` 뒤의 보인 곳이 없다: "
                "- 다시 쌓은 커밋은 해시가 새로 생기고, 옛 커밋은 reflog 에 남아 되돌릴 수 있다"
            ],
        )

    def test_missing_answer_section_is_named(self):
        broken = re.sub(r"## 이유에 대한 답.*?\n\n", "", example(), flags=re.DOTALL)
        self.assertEqual(
            check_map_md.check(broken),
            ["5단계 1: `why` 가 있는데 `## 이유에 대한 답` 이 없거나 비었다"],
        )

    def test_missing_whole_check_is_named(self):
        broken = re.sub(r"^- 확인: \"todo 목록에서.*\n", "", example(), flags=re.MULTILINE)
        self.assertEqual(
            check_map_md.check(broken),
            ["4단계 지도에 적기: `## 큰 그림` 에 `- 확인:` 줄이 없다"],
        )

    def test_page_without_check_is_named(self):
        broken = re.sub(r"^  - 확인: \"pick 두 줄.*\n", "", example(), flags=re.MULTILINE)
        problems = check_map_md.check(broken)
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith("4단계 지도에 적기: `### todo 목록` 의 그림을 만든 줄 아래에"))

    def test_part_without_entry_is_named(self):
        broken = example().replace("\n## 사용자의 판단", "\n### reflog\n\n## 사용자의 판단")
        self.assertEqual(
            check_map_md.check(broken),
            ["4단계 지도에 적기: `### reflog` 에 물음 → 답 — 근거 의 줄이 없다"],
        )


    def test_key_with_list_value_is_read(self):
        text = example().replace("\n---\n", "\nsources:\n  - \"a\"\n---\n", 1)
        self.assertEqual(check_map_md.check(text), [])


if __name__ == "__main__":
    unittest.main()
