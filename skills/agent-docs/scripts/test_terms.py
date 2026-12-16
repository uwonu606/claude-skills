import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import terms

GLOSSARY = "## 용어\n\n| 낱말 | 뜻 |\n|---|---|\n"
DEPENDS_ON = "## 의존\n\n| 의존 skill | 쓰는 대상 | 요구하는 모양 |\n|---|---|---|\n"
SHARED = "## 여러 skill 이 정의한 낱말\n\n| 낱말 | 뜻 | skill |\n|---|---|---|\n"
KNOWN = "\n## 알고 둔 겹침\n\n| 낱말 | skill | 다시 볼 때 |\n|---|---|---|\n"


class Repository:
    def __init__(self, root):
        self.skills = Path(root) / "skills"
        self.table = Path(root) / "shared-terms.md"
        self.table.write_text(SHARED, encoding="utf-8")

    def skill(self, name, glossary_rows="", depends_on=(), reads_text_of=()):
        skill_dir = self.skills / name
        skill_dir.mkdir(parents=True)
        dependency_rows = "".join(f"| `{provider}` | 요청 | 요청 `걸음` |\n" for provider in depends_on)
        dependency_rows += "".join(f"| `{provider}` | 글 `SKILL.md` | 절 `낱말` |\n" for provider in reads_text_of)
        (skill_dir / "SKILL.md").write_text(
            f"# {name}\n\n{GLOSSARY}{glossary_rows}\n{DEPENDS_ON}{dependency_rows}", encoding="utf-8"
        )
        return skill_dir

    def classify(self, shared_rows, known_rows=""):
        self.table.write_text(SHARED + shared_rows + KNOWN + known_rows, encoding="utf-8")

    def problems(self):
        return terms.problems_in(self.skills, self.table)


class SharedTermsTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.repository = Repository(self.folder.name)

    def test_a_term_one_skill_defines_needs_no_row(self):
        self.repository.skill("chart", "| 지도 | 일 하나를 적은 문서 |\n")
        self.assertEqual(self.repository.problems(), [])

    def test_a_term_two_skills_define_must_be_classified_for_each_skill(self):
        self.repository.skill("chart", "| 걸음 | 한 번에 만드는 일 |\n")
        self.repository.skill("build", "| 걸음 | 한 번에 만들고 확인하는 일 |\n")
        self.repository.classify("| 걸음 | 한 번에 하는 일 | `chart` |\n")
        self.assertEqual(
            [problem.kind for problem in self.repository.problems()], [terms.UNCLASSIFIED]
        )
        self.assertIn("build", self.repository.problems()[0].text)

    def test_two_skills_in_one_row_share_a_meaning(self):
        self.repository.skill("chart", "| 걸음 | 한 번에 만드는 일 |\n", depends_on=["build"])
        self.repository.skill("build", "| 걸음 | 한 번에 만들고 확인하는 일 |\n")
        self.repository.classify("| 걸음 | 한 번에 하는 일 | `chart`, `build` |\n")
        self.assertEqual(self.repository.problems(), [])

    def test_unconnected_skills_may_give_a_term_different_meanings(self):
        self.repository.skill("dig", "| 조각 | 원문 인용 하나 |\n")
        self.repository.skill("map", "| 조각 | 핵심 문장을 나눈 것 |\n")
        self.repository.classify("| 조각 | 원문 인용 | `dig` |\n| 조각 | 문장을 나눈 것 | `map` |\n")
        self.assertEqual(self.repository.problems(), [])

    def test_connected_skills_with_different_meanings_are_reported(self):
        self.repository.skill("chart", "| 지도 | 일 하나를 적은 문서 |\n", depends_on=["dig"])
        self.repository.skill("dig", "| 지도 | 이미 믿는 것 |\n")
        self.repository.classify("| 지도 | 일의 문서 | `chart` |\n| 지도 | 믿는 것 | `dig` |\n")
        self.assertEqual([problem.kind for problem in self.repository.problems()], [terms.CONFLICT])

    def test_a_text_read_by_a_skill_meets_every_skill_that_reader_is_connected_to(self):
        self.repository.skill("chart", depends_on=["dig"], reads_text_of=["draft-terms"])
        self.repository.skill("draft-terms", "| 지도 | 일 하나를 적은 문서 |\n")
        self.repository.skill("dig", "| 지도 | 이미 믿는 것 |\n")
        self.repository.classify("| 지도 | 일의 문서 | `draft-terms` |\n| 지도 | 믿는 것 | `dig` |\n")
        self.assertEqual([problem.kind for problem in self.repository.problems()], [terms.CONFLICT])

    def test_a_skill_called_by_request_does_not_meet_the_other_skills_of_its_caller(self):
        self.repository.skill("chart", depends_on=["dig", "map"])
        self.repository.skill("map", "| 지도 | 일 하나를 적은 문서 |\n")
        self.repository.skill("dig", "| 지도 | 이미 믿는 것 |\n")
        self.repository.classify("| 지도 | 일의 문서 | `map` |\n| 지도 | 믿는 것 | `dig` |\n")
        self.assertEqual(self.repository.problems(), [])

    def test_a_known_overlap_is_not_reported(self):
        self.repository.skill("chart", "| 지도 | 일 하나를 적은 문서 |\n", depends_on=["dig"])
        self.repository.skill("dig", "| 지도 | 이미 믿는 것 |\n")
        self.repository.classify(
            "| 지도 | 일의 문서 | `chart` |\n| 지도 | 믿는 것 | `dig` |\n",
            "| 지도 | `chart`, `dig` | 두 뜻을 섞은 실행이 보일 때 |\n",
        )
        self.assertEqual(self.repository.problems(), [])

    def test_a_row_for_a_skill_that_no_longer_defines_the_term_is_stale(self):
        self.repository.skill("chart", "| 걸음 | 한 번에 만드는 일 |\n")
        self.repository.skill("sketch", "| 걸음 | 한 번에 만들어 보이는 일 |\n")
        self.repository.skill("build", "| 확인 | 판정하는 명령 |\n")
        self.repository.classify("| 걸음 | 한 번에 하는 일 | `chart`, `sketch`, `build` |\n")
        self.assertEqual([problem.kind for problem in self.repository.problems()], [terms.STALE])

    def test_a_row_for_a_term_only_one_skill_defines_is_stale(self):
        self.repository.skill("chart", "| 걸음 | 한 번에 만드는 일 |\n")
        self.repository.classify("| 걸음 | 한 번에 하는 일 | `chart` |\n")
        self.assertEqual([problem.kind for problem in self.repository.problems()], [terms.STALE])

    def test_a_known_overlap_that_no_longer_exists_is_stale(self):
        self.repository.skill("chart", "| 지도 | 일 하나를 적은 문서 |\n")
        self.repository.skill("dig", "| 지도 | 이미 믿는 것 |\n")
        self.repository.classify(
            "| 지도 | 일의 문서 | `chart` |\n| 지도 | 믿는 것 | `dig` |\n",
            "| 지도 | `chart`, `dig` | 두 뜻을 섞은 실행이 보일 때 |\n",
        )
        self.assertEqual([problem.kind for problem in self.repository.problems()], [terms.STALE])

    def test_a_skill_in_two_rows_of_one_term_is_reported(self):
        self.repository.skill("chart", "| 걸음 | 한 번에 만드는 일 |\n")
        self.repository.skill("build", "| 걸음 | 한 번에 만들고 확인하는 일 |\n")
        self.repository.classify("| 걸음 | 만드는 일 | `chart`, `build` |\n| 걸음 | 확인하는 일 | `build` |\n")
        self.assertEqual([problem.kind for problem in self.repository.problems()], [terms.TWICE])

    def test_a_term_defined_in_a_reference_file_belongs_to_its_skill(self):
        chart = self.repository.skill("chart")
        (chart / "references").mkdir()
        (chart / "references" / "shared.md").write_text(GLOSSARY + "| 기록 | 덧붙이는 문서 |\n", encoding="utf-8")
        self.repository.skill("map", "| 기록 | 파일 맨 위의 주석 |\n")
        self.assertEqual([problem.kind for problem in self.repository.problems()], [terms.UNCLASSIFIED] * 2)

    def test_one_skill_defining_a_term_in_two_files_is_one_definition(self):
        retrace = self.repository.skill("retrace", "| 개입 | 방향을 잡은 곳 |\n")
        (retrace / "references").mkdir()
        (retrace / "references" / "report.md").write_text(GLOSSARY + "| 개입 | 표의 한 행 |\n", encoding="utf-8")
        self.assertEqual(self.repository.problems(), [])

    def test_a_table_with_more_columns_than_term_and_meaning_is_not_a_glossary(self):
        self.repository.skill("chart", "| 걸음 | 한 번에 만드는 일 |\n")
        other = self.repository.skill("agent-docs")
        (other / "table.md").write_text("| 낱말 | 뜻 | skill |\n|---|---|---|\n| 걸음 | 일 | `chart` |\n", encoding="utf-8")
        self.assertEqual(self.repository.problems(), [])

    def test_backticks_around_a_term_are_ignored(self):
        self.repository.skill("chart", "| `걸음` | 한 번에 만드는 일 |\n")
        self.repository.skill("build", "| 걸음 | 한 번에 만들고 확인하는 일 |\n")
        self.repository.classify("| 걸음 | 한 번에 하는 일 | `chart`, `build` |\n")
        self.assertEqual(self.repository.problems(), [])


if __name__ == "__main__":
    unittest.main()
