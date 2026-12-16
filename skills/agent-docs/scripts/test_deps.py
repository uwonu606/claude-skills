import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import deps


def write_skill(root, name, body, references=None):
    skill_dir = root / name
    (skill_dir / "references").mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(body, encoding="utf-8")
    for file_name, text in (references or {}).items():
        (skill_dir / "references" / file_name).write_text(text, encoding="utf-8")


def dependent_on(provider, uses, shape):
    return (
        "# dependent\n\n## 의존\n\n| 의존 skill | 쓰는 대상 | 요구하는 모양 |\n|---|---|---|\n"
        f"| `{provider}` | {uses} | {shape} |\n\n## 1. 읽는다\n"
    )


PROVIDER = """# chart

## 요청

| 항목 | 무엇 | 주지 않으면 |
|---|---|---|
| `걸음` | 무엇을 만드나 | 요청의 말에서 읽는다 |

## 파일

| 무엇 | 어디 |
|---|---|
| 지도 | `CHART.md` |
| 칸 | 지금 위치 |

## 1. 그린다

**산출물**: `CHART.md`.

## 2. 돌려준다

**응답**:

- `고른 길`: 사용자가 고른 길
"""

CHART_SHAPE = {"chart.md": "# 지도의 모양\n\n## 목표\n\n<목표 한 문장>\n\n## 범위\n\n| 할 일 | 지금 위치 |\n"}


class DepsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.addCleanup(self.temp.cleanup)

    def judge_row(self, uses, shape, provider_body=PROVIDER, references=CHART_SHAPE):
        write_skill(self.root, "chart", provider_body, references)
        write_skill(self.root, "routes", dependent_on("chart", uses, shape))
        return deps.report(self.root, "chart")

    def test_passes_when_every_required_name_is_where_its_kind_says(self):
        text, passed = self.judge_row("요청, 응답, 산출물 `CHART.md`", "요청 `걸음`. 응답 `고른 길`. 절 `목표`, `범위`")
        self.assertTrue(passed)
        self.assertIn("통과  routes → chart", text)
        self.assertIn("chart 에 기대는 skill 이 요구하는 것: 1", text)

    def test_a_heading_name_fails_when_only_a_table_cell_has_it(self):
        text, passed = self.judge_row("산출물 `CHART.md`", "절 `지금 위치`")
        self.assertFalse(passed)
        self.assertIn("제목에 없다: 지금 위치", text)

    def test_a_request_item_fails_when_it_is_only_named_outside_the_request_table(self):
        text, passed = self.judge_row("요청", "요청 `고른 길`")
        self.assertFalse(passed)
        self.assertIn("'## 요청' 절에 백틱으로 적혀 있지 않다: 고른 길", text)

    def test_a_response_line_fails_when_it_is_only_named_in_a_step_without_a_response(self):
        text, passed = self.judge_row("응답", "응답 `걸음`")
        self.assertFalse(passed)
        self.assertIn("응답을 내는 단계에 백틱이나 굵은 글씨로 적혀 있지 않다: 걸음", text)

    def test_a_response_line_counts_when_it_is_bold_in_the_responding_step(self):
        provider = PROVIDER.replace("- `고른 길`: 사용자가 고른 길", "**고른 길**: <사용자의 말>")
        _, passed = self.judge_row("응답", "응답 `고른 길`", provider_body=provider)
        self.assertTrue(passed)

    def test_the_kind_carries_over_a_comma_and_stops_at_another_word(self):
        requirements = deps.requirements_in("절 `목표`, `범위` 의 칸 `지금 위치`. 응답 `고른 길`")
        self.assertEqual(
            [(requirement.kind, requirement.name) for requirement in requirements],
            [("절", "목표"), ("절", "범위"), ("", "지금 위치"), ("응답", "고른 길")],
        )

    def test_a_name_without_a_kind_counts_when_written_as_a_name_anywhere(self):
        written_as_a_name = {
            "backticked": "절은 `버린 길` 이다\n",
            "bold": "**버린 길** 을 적는다\n",
            "heading": "## 버린 길\n",
            "cell": "| 버린 길 | 버린 날 |\n",
            "label": "되짚은 날: x · 버린 길: 어디까지\n",
            "placeholder": '"<버린 길>" 을 적는다\n',
            "quoted": '값이 없으면 "버린 길" 이라고 적는다\n',
        }
        for form, line in written_as_a_name.items():
            with self.subTest(form=form):
                with tempfile.TemporaryDirectory() as folder:
                    root = Path(folder)
                    write_skill(root, "chart", "# chart\n" + line)
                    write_skill(root, "routes", dependent_on("chart", "산출물", "표 `버린 길`"))
                    _, passed = deps.report(root, None)
                    self.assertTrue(passed)

    def test_a_name_without_a_kind_fails_when_it_is_only_a_word_in_a_sentence(self):
        text, passed = self.judge_row("산출물", "표 `버린 길`", provider_body="# chart\n버린 길 은 따로 적는다.\n")
        self.assertFalse(passed)
        self.assertIn("의존 skill 의 글에 이름으로 적혀 있지 않다: 버린 길", text)

    def test_a_file_name_counts_wherever_it_appears(self):
        _, passed = self.judge_row("산출물 `CHART.md`", "파일 이름만", provider_body="# chart\n지도는 CHART.md 다.\n")
        self.assertTrue(passed)

    def test_a_file_in_the_provider_folder_counts_without_being_mentioned(self):
        _, passed = self.judge_row("글 `references/chart.md`", "절 `목표`", provider_body="# chart\n")
        self.assertTrue(passed)

    def test_fails_when_the_provider_does_not_exist(self):
        write_skill(self.root, "routes", dependent_on("chart", "산출물 `CHART.md`", "절 `목표`"))
        text, passed = deps.report(self.root, None)
        self.assertFalse(passed)
        self.assertIn("의존 skill 이 없다: chart", text)

    def test_fails_when_a_row_requires_no_backticked_name(self):
        text, passed = self.judge_row("산출물", "지도의 절 몇 개")
        self.assertFalse(passed)
        self.assertIn("판정할 이름이 없다", text)

    def test_a_name_in_the_providers_own_dependency_table_does_not_count(self):
        provider = "# chart\n\n## 의존\n\n| 의존 skill | 쓰는 대상 | 요구하는 모양 |\n|---|---|---|\n| `routes` | 응답 | `버린 길` |\n"
        write_skill(self.root, "chart", provider)
        write_skill(self.root, "routes", dependent_on("chart", "산출물", "표 `버린 길`") + "\n## 2. 돌려준다\n\n**응답**: `버린 길`\n")
        text, _ = deps.report(self.root, "chart")
        self.assertIn("실패  routes → chart", text)

    def test_a_skill_without_the_table_has_no_dependencies(self):
        write_skill(self.root, "chart", PROVIDER)
        text, passed = deps.report(self.root, "chart")
        self.assertTrue(passed)
        self.assertIn("chart 이 기대는 것: 0", text)



class DependencyMapTest(unittest.TestCase):
    def test_lists_each_edge_once_with_its_uses_and_the_skills_left_alone(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            write_skill(root, "chart", PROVIDER)
            write_skill(root, "lonely", "# lonely\n")
            write_skill(
                root,
                "build",
                "# build\n\n## 의존\n\n| 의존 skill | 쓰는 대상 | 요구하는 모양 |\n|---|---|---|\n"
                "| `chart` | 요청, 응답 | 요청 `걸음` |\n| `chart` | 산출물 `CHART.md` | 칸 `지금 위치` |\n| `chart` | 요청, 응답 | 요청 `걸음` |\n",
            )
            self.assertEqual(
                deps.dependency_map(root),
                "build → chart  요청, 응답 · 산출물 `CHART.md`\n이어지지 않은 skill: lonely",
            )

if __name__ == "__main__":
    unittest.main()
