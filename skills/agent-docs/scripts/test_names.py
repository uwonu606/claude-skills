import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import names


def found(markdown):
    return [name for _, name in names.placeholder_names(markdown)]


class PlaceholderNamesTest(unittest.TestCase):
    def test_backticked_name_ending_with_a_placeholder_is_reported(self):
        self.assertEqual(found("응답 `정할 것` 을 낸다.\n"), ["정할 것"])

    def test_noun_names_pass(self):
        self.assertEqual(found("응답 `남은 결정`, `결과물` 을 낸다.\n"), [])

    def test_section_heading_is_a_name_but_the_document_title_is_not(self):
        self.assertEqual(found("# 남기는 것\n\n## 확대한 곳\n\n## 3. 고를 쪽\n"), ["확대한 곳", "고를 쪽"])

    def test_a_heading_that_names_a_condition_passes(self):
        self.assertEqual(found("## 묻는 때\n\n## 방식을 고를 때\n"), [])

    def test_first_cell_of_a_term_table_is_a_name(self):
        table = "| 낱말 | 뜻 |\n|---|---|\n| 만든 것 | 작업에서 만든 것 |\n| 결과물 | 작업에서 만든 것 |\n"
        self.assertEqual(found(table), ["만든 것"])

    def test_column_names_are_names(self):
        table = "| 의존 skill | 쓰는 것 | 요구하는 모양 |\n|---|---|---|\n| `map` | 요청 | `보기` |\n"
        self.assertEqual(found(table), ["쓰는 것"])

    def test_line_label_is_a_name(self):
        self.assertEqual(found("- 뺀 것: 로그 두 줄\n**우연으로 내린 것**: 없음\n확인 범위: 화면\n"), ["뺀 것", "우연으로 내린 것"])

    def test_bold_name_is_a_name_but_a_bold_sentence_is_not(self):
        self.assertEqual(found("**말로 남긴 것** 은 따로 둔다. **할 일을 적는다.** 금지문은 바꾼다.\n"), ["말로 남긴 것"])

    def test_section_headings_inside_a_document_template_are_names(self):
        template = "```markdown\n## 부분마다 본 것\n## 밖          # 주제 밖이라 미룬 것\n읽은 자료: <경로>\n```\n"
        self.assertEqual(found(template), ["부분마다 본 것"])

    def test_first_cell_of_a_case_table_is_not_a_name(self):
        table = "| 경우 | 하는 일 |\n|---|---|\n| 말한 줄이 없고 만들어 보일 수 있는 것 | 시안을 만든다 |\n"
        self.assertEqual(found(table), [])

    def test_prose_and_definitions_are_not_names(self):
        self.assertEqual(found("사용자는 만든 것을 보고 판단한다. 바탕은 확인을 거친 것이다.\n"), [])

    def test_backticks_inside_a_code_block_are_skipped(self):
        self.assertEqual(found("```bash\necho `정할 것`\n```\n"), [])

    def test_a_name_table_ends_at_the_first_line_outside_it(self):
        text = "| 항목 | 무엇 |\n|---|---|\n| `재료` | 읽을 파일 |\n\n| 요청 | 하는 일 |\n|---|---|\n| 새로 시작하는 것 | 1단계 |\n"
        self.assertEqual(found(text), [])


if __name__ == "__main__":
    unittest.main()
