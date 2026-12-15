import contextlib
import io
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import report

FIRST_TASKS = [("목록 화면", "아직"), ("저장", "아직")]
LATER_TASKS = [("목록 화면", "됐다"), ("내보내기", "하는 중")]
DECISION = '| 1 | 목록을 어떤 모양으로 보이나 | (가) 표. 득실 (나) 카드. 득실 | (가). 한눈에 든다 | (가) 표 |'
BASIS = '| 1 | 사용자의 말: "빨리 열려야 해" | 목록 화면 | `open list.html` |'
TURN = "| 2026-12-15 | 저장을 만든다 | 내보내기를 만든다 | 저장할 곳이 없었다 | 사용자 |"
LOG = [
    "- 2026-12-14 한 일: 목록 화면을 만들었다 → `make test` 통과",
    "- 2026-12-14 한 일: 저장을 만들었다 → `make test` 실패. 원인을 가렸다",
    "- 2026-12-15 실수: 시안을 지웠다 → 사용자가 물어서 드러났다 · 원인: 추정. 답을 받은 것으로 읽었다",
]


def chart_text(tasks, decisions=(DECISION,), bases=(BASIS,), turns=(), user_choices=(), documents=()):
    def table(header, rows):
        return [header, "|" + "---|" * (header.count("|") - 1)] + list(rows)

    lines = ["# 지도: 예", "", "고쳐 그린 날: 2026-12-15", "", "**지금**: 목록 화면을 만드는 중이다.", "", "**다음 걸음**: 목록의 모양을 고른다.", ""]
    lines += ["## 남은 결정", ""]
    lines += table("| # | 남은 결정 | 선택지와 득실 | 권고 | 임시 선택 |", decisions) if decisions else ["없다"]
    if bases:
        lines += ["", "임시 선택의 근거:", ""] + table("| # | 근거의 종류 | 다시 만들 결과물 | 드러나는 자리 |", bases)
    lines += ["", "## 목표", "", '> "목록을 빨리 보고 싶어" (사용자, 2026-12-14)', "", '요청의 목적: 목록을 열 때 기다리지 않는다 — "빨리 보고 싶어"', ""]
    lines += ["## 범위", ""] + table("| 할 일 | 지금 위치 | 무엇으로 됐다고 보나 | 누가 |", [f"| {name} | {place} | `make test` | 사용자 |" for name, place in tasks])
    lines += ["", "## 결과물", ""] + table("| 결과물 | 바탕 여부 | 확인 범위와 미확인 범위 | 내보내기 전에 |", ["| 목록 화면 | draft | 열어 봤다 | 고칠 것 |"])
    lines += ["", "## 지나온 길", ""] + (table("| 날짜 | 앞 | 뒤 | 계기 | 누가 |", turns) if turns else ["없다"])
    lines += ["", "버린 길:", "", "없다", "", "## 결정", "", "**사용자의 선택**", ""]
    lines += table("| 결정 | 사용자의 말 |", user_choices) if user_choices else ["없다"]
    lines += ["", "**agent 의 결정**", ""] + table("| 결정 | 까닭 | 다르게 정했을 때의 차이 |", ["| 표준 오류에 낸다 | 섞이지 않는다 | 자리가 바뀐다 |"])
    lines += ["", "## 크기", ""] + table("| 날짜 | 할 일 | 남은 결정 | 결과물 가운데 draft | 지도의 줄 수 |", [])
    lines += ["", "## 다른 문서", ""] + (table("| 문서 | 무엇이 있나 |", documents) if documents else ["없다"])
    return "\n".join(lines) + "\n"


def option(name, **changes):
    return {
        "name": name,
        "origin_kind": "agent 가 꺼냄",
        "origin": "견줄 길로 놓았다",
        "parts": [{"part": "목록 화면", "state": "새로 만든다", "does": "줄을 보인다"}],
        "by_criteria": ["바로 열린다"],
        "first_step": "시안을 만든다",
        "gain": "한눈에 든다",
        "cost": "좁은 화면에서 넘친다",
        "undo": "버리는 것이 없다",
        "evidence": [{"kind": "실물", "says": "0.2초에 열렸다", "where": "`open list.html`"}],
        **changes,
    }


def midway(**changes):
    decision = {
        "number": "1",
        "title": "목록의 모양",
        "split": "한눈에 드는 것과 한 줄이 넓은 것",
        "stake": "목록 화면을 다시 만든다",
        "criteria": ["열 때 기다리나"],
        "options": [option("(가) 표"), option("(나) 카드")],
        **changes,
    }
    return {"kind": "중간", "date": "2026-12-15", "summary": "목록의 모양을 고른다.", "decisions": [decision]}


def closing(**changes):
    return {
        "kind": "마무리",
        "date": "2026-12-16",
        "summary": "할 일 둘 가운데 하나가 됐다.",
        "verdict": "저장이 내보내기로 바뀌었다.",
        "hurdles": [{"title": "저장할 곳이 없었다", "seen": "`make test` 실패", "how": "내보내기로 돌아갔다", "end": "돌아갔다", "refs": ["T1", "F1"]}],
        "passed_over": [{"ref": "M1", "why": "만든 것을 바꾸지 않았다"}],
        "purpose": {"change": "같다", "note": ""},
        "tasks": [
            {"kept": "K1", "now": "N1", "change": "같다", "note": ""},
            {"kept": "K2", "now": None, "change": "뺐다", "note": "저장할 곳이 없었다"},
        ],
        "added": [{"now": "N2", "why": "저장 대신 넣었다"}],
        **changes,
    }


class WorkFolder(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.chart = self.folder / "CHART.md"

    def write_chart(self, text):
        self.chart.write_text(text, encoding="utf-8")

    def keep_chart(self, text):
        (self.folder / report.REPORT_FOLDER).mkdir(exist_ok=True)
        (self.folder / report.REPORT_FOLDER / report.KEPT_FILE).write_text(text, encoding="utf-8")

    def write_log(self, lines):
        (self.folder / report.LOG_FILE).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def run_command(self, *arguments):
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), unittest.mock.patch.object(sys, "argv", ["report.py", *map(str, arguments)]):
            code = report.main()
        return code, printed.getvalue()

    def page_of(self, draft, name="report"):
        draft_path = self.folder / f"{name}.json"
        draft_path.write_text(json.dumps(draft, ensure_ascii=False), encoding="utf-8")
        code, printed = self.run_command("page", draft_path, self.chart)
        page_path = draft_path.with_suffix(".html")
        return code, printed, page_path.read_text(encoding="utf-8") if page_path.exists() else None


class StartTest(WorkFolder):
    def test_the_first_chart_is_kept_when_start_is_called_again(self):
        self.write_chart(chart_text(FIRST_TASKS))
        self.run_command("keep", self.chart)
        self.write_chart(chart_text(LATER_TASKS))
        code, printed = self.run_command("keep", self.chart)
        self.assertEqual(code, 0)
        self.assertIn("이미 있다", printed)
        self.assertEqual([row["할 일"] for row in report.kept_tasks(self.chart)], ["목록 화면", "저장"])

    def test_a_chart_missing_a_counted_section_is_not_kept(self):
        self.write_chart("# 지도: 예\n\n## 범위\n\n없다\n")
        code, printed = self.run_command("keep", self.chart)
        self.assertEqual(code, 2)
        self.assertIn("지도에 이 절이 없다", printed)
        self.assertIsNone(report.kept_tasks(self.chart))


class ReadChartTest(WorkFolder):
    def test_a_table_is_found_by_its_column_when_the_table_before_it_is_absent(self):
        self.write_chart(chart_text(FIRST_TASKS))
        chart = report.read_chart(self.chart)
        self.assertEqual(chart["chosen_by_user"], [])
        self.assertEqual(chart["chosen_by_agent"][0]["결정"], "표준 오류에 낸다")
        self.assertEqual(chart["turns"], [])
        self.assertEqual(chart["purpose"], '목록을 열 때 기다리지 않는다 — "빨리 보고 싶어"')

    def test_only_work_lines_whose_result_failed_are_counted(self):
        self.write_chart(chart_text(FIRST_TASKS))
        self.write_log(LOG + ["- 2026-12-15 한 일: 실패한 시험을 지웠다 → `make test` 통과"])
        self.assertEqual(len(report.failed_work_in_log(self.chart)), 1)
        self.assertEqual(len(report.mistakes_in_log(self.chart)), 1)


class BriefTest(WorkFolder):
    def test_every_number_a_material_may_cite_is_printed(self):
        self.keep_chart(chart_text(FIRST_TASKS))
        self.write_chart(chart_text(LATER_TASKS, turns=[TURN], documents=["| `CAUSE-저장.md` | 저장이 실패한 원인 |"]))
        self.write_log(LOG)
        _, printed = self.run_command("brief", self.chart)
        for name in ("1: 목록을 어떤 모양으로", "K2: 저장", "N2: 내보내기", "T1: ", "M1: ", "F1: ", "C1: CAUSE-저장.md"):
            self.assertIn(name, printed)


class MidwayTest(WorkFolder):
    def setUp(self):
        super().setUp()
        self.write_chart(chart_text(FIRST_TASKS))

    def test_a_page_shows_each_option_with_the_advice_and_the_provisional_choice(self):
        code, _, page = self.page_of(midway())
        self.assertEqual(code, 0)
        self.assertIn("(나) 카드", page)
        self.assertEqual(page.count("chip advised"), 1)
        self.assertEqual(page.count("chip provisional"), 1)
        self.assertIn('value="(나)"', page)

    def test_a_decision_of_the_chart_missing_from_the_material_is_a_problem(self):
        draft = midway()
        draft["decisions"] = []
        code, printed, page = self.page_of(draft)
        self.assertEqual(code, 2)
        self.assertIn("지도의 남은 결정 1번이 재료의 decisions 에 없다", printed)
        self.assertIsNone(page)

    def test_fewer_than_two_options_is_a_problem(self):
        code, printed, _ = self.page_of(midway(options=[option("(가) 표")]))
        self.assertEqual(code, 2)
        self.assertIn("options 가 둘보다 적다", printed)

    def test_an_option_without_what_it_is_made_of_or_its_evidence_is_a_problem(self):
        code, printed, _ = self.page_of(midway(options=[option("(가) 표", parts=[], evidence=[]), option("(나) 카드")]))
        self.assertEqual(code, 2)
        self.assertIn("선택지 1에 parts 가 없다", printed)
        self.assertIn("선택지 1에 evidence 가 없다", printed)

    def test_the_users_word_given_as_evidence_must_be_quoted(self):
        unquoted = [{"kind": "사용자의 말", "says": "빨리 열려야 한다고 했다", "where": "요청"}]
        code, printed, _ = self.page_of(midway(options=[option("(가) 표", evidence=unquoted), option("(나) 카드")]))
        self.assertEqual(code, 2)
        self.assertIn("따옴표에 든 사용자의 말이 없다", printed)

    def test_the_options_of_the_material_must_be_the_options_of_the_chart(self):
        code, printed, _ = self.page_of(midway(options=[option("(나) 카드"), option("(다) 줄")]))
        self.assertEqual(code, 2)
        self.assertIn("지도의 남은 결정 1번 선택지와 득실 칸의 (가) 이 재료의 options 에 없다", printed)
        self.assertIn("결정 1번의 선택지 (다) 은 지도의 선택지와 득실 칸에 없다", printed)

    def test_advice_that_does_not_start_with_a_label_leaves_the_page_without_the_mark(self):
        self.write_chart(chart_text(FIRST_TASKS, decisions=[DECISION.replace("| (가). 한눈에 든다 |", "| 표. 한눈에 든다 |")]))
        code, _, page = self.page_of(midway())
        self.assertEqual(code, 0)
        self.assertEqual(page.count("chip advised"), 0)
        self.assertIn("표. 한눈에 든다", page)

    def test_an_option_resting_on_guesses_alone_is_marked(self):
        guessed = [{"kind": "짐작", "says": "더 빠를 것이다", "where": "재지 않았다. 열어 보면 안다"}]
        _, _, page = self.page_of(midway(options=[option("(가) 표"), option("(나) 카드", evidence=guessed)]))
        self.assertEqual(page.count("근거가 짐작뿐"), 1)


class ClosingTest(WorkFolder):
    def setUp(self):
        super().setUp()
        self.keep_chart(chart_text(FIRST_TASKS))
        self.write_chart(chart_text(LATER_TASKS, turns=[TURN]))
        self.write_log(LOG)

    def test_a_page_sets_the_first_tasks_beside_the_tasks_now(self):
        code, _, page = self.page_of(closing())
        self.assertEqual(code, 0)
        self.assertIn("새로 들었다", page)
        self.assertIn("저장할 곳이 없었다", page)
        self.assertIn("견준 지도는 2026-12-15 에 남겨 둔 지도다", page)

    def test_a_turn_or_a_failure_left_out_of_the_material_is_a_problem(self):
        code, printed, _ = self.page_of(closing(passed_over=[]))
        self.assertEqual(code, 2)
        self.assertIn("M1 이 hurdles 의 refs 에도 passed_over 에도 없다", printed)

    def test_a_number_the_chart_and_the_log_do_not_have_is_a_problem(self):
        code, printed, _ = self.page_of(closing(passed_over=[{"ref": "M1", "why": "작다"}, {"ref": "T9", "why": "작다"}]))
        self.assertEqual(code, 2)
        self.assertIn("T9 은 지도와 기록에 없는 번호다", printed)

    def test_every_first_task_and_every_task_now_must_be_told(self):
        draft = closing(tasks=[{"kept": "K1", "now": "N1", "change": "같다", "note": ""}], added=[])
        code, printed, _ = self.page_of(draft)
        self.assertEqual(code, 2)
        self.assertIn("남겨 둔 지도의 할 일 K2 이 tasks 에 없다", printed)
        self.assertIn("지금 지도의 할 일 N2 이 tasks 의 now 에도 added 에도 없다", printed)

    def test_a_dropped_task_cannot_point_at_a_task_now(self):
        tasks = [{"kept": "K1", "now": "N1", "change": "같다", "note": ""}, {"kept": "K2", "now": "N2", "change": "뺐다", "note": "접었다"}]
        code, printed, _ = self.page_of(closing(tasks=tasks, added=[]))
        self.assertEqual(code, 2)
        self.assertIn("change 가 '뺐다'일 때만 now 가 null 이다", printed)

    def test_a_changed_task_needs_a_note(self):
        tasks = [{"kept": "K1", "now": "N1", "change": "바뀌었다", "note": ""}, {"kept": "K2", "now": None, "change": "뺐다", "note": "접었다"}]
        code, printed, _ = self.page_of(closing(tasks=tasks))
        self.assertEqual(code, 2)
        self.assertIn("tasks 의 K1의 note 이 비었다", printed)

    def test_without_the_first_chart_the_page_says_tasks_were_not_compared(self):
        (self.folder / report.REPORT_FOLDER / report.KEPT_FILE).unlink()
        code, _, page = self.page_of(closing(tasks=[], added=[]))
        self.assertEqual(code, 0)
        self.assertIn("남겨 둔 지도가 없어", page)


class KindTest(WorkFolder):
    def test_a_material_of_neither_kind_is_a_problem(self):
        self.write_chart(chart_text(FIRST_TASKS))
        code, printed, _ = self.page_of({"kind": "주간"})
        self.assertEqual(code, 2)
        self.assertIn("kind 가", printed)


if __name__ == "__main__":
    unittest.main()
