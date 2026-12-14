import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import size

GUESSED = ("1", "(가)", "짐작: 사용자가 `SKETCH-list.md` 의 두 시안을 열어 보면 안다", "목록 화면", "`open list.html` 의 첫 줄")
SEEN = ("2", "(나)", "실물: `make test` 의 출력 3번째 줄", "저장", "`make test`")
SAID = ("3", "(가)", '사용자의 말: "빨리 열려야 해"', "없다", "`open list.html`")
WAITING = ("4", "없다: 되돌릴 수 없다", None, None, None)


def decision_row(number, chosen):
    return f"| {number} | 결정 {number} | (가) 하나. 득실 (나) 둘. 득실 | (가). 이유 | {chosen} |"


def basis_row(number, basis, remade, shown):
    return f"| {number} | {basis} | {remade} | {shown} |"


def chart(decisions, basis_rows=None, decision_header="| # | 남은 결정 | 선택지와 득실 | 권고 | 임시 선택 |", size_rows=()):
    if basis_rows is None:
        basis_rows = [basis_row(number, basis, remade, shown) for number, _, basis, remade, shown in decisions if basis]
    decision_table = [decision_header, "|" + "---|" * (decision_header.count("|") - 1)]
    decision_table += [decision_row(number, chosen) for number, chosen, *_ in decisions]
    basis_table = ["", "임시 선택의 근거:", "", "| # | 근거의 종류 | 다시 만들 결과물 | 드러나는 자리 |", "|---|---|---|---|"] + basis_rows
    return "\n".join(
        ["# 지도: 예", "", "## 남은 결정", ""]
        + (decision_table if decisions else ["없다"])
        + (basis_table if basis_rows else [])
        + [
            "",
            "## 범위",
            "",
            "| 할 일 | 지금 위치 | 무엇으로 됐다고 보나 | 누가 |",
            "|---|---|---|---|",
            "| 목록 | 하는 중 | 보고 정함 | 사용자 |",
            "| 저장 | 됐다 | `make test` | 사용자 |",
            "",
            "## 결과물",
            "",
            "| 결과물 | 바탕 여부 | 확인 범위와 미확인 범위 | 내보내기 전에 |",
            "|---|---|---|---|",
            "| 목록 화면 | draft | 열어 봤다. 빈 목록은 안 봤다 | 고칠 것 |",
            "| 저장 | 바탕 | `make test` 통과. 큰 파일은 안 봤다 | 그대로 둔다 |",
            "",
            "## 크기",
            "",
            "| 날짜 | 할 일 | 남은 결정 | 결과물 가운데 draft | 지도의 줄 수 |",
            "|---|---|---|---|---|",
        ]
        + list(size_rows)
    ) + "\n"


def problems(markdown):
    lines = markdown.split("\n")[:-1]
    return size.provisional_problems(lines, size.section_ranges(lines))


class ProvisionalShapeTest(unittest.TestCase):
    def test_rows_in_reading_order_with_all_four_pass(self):
        self.assertEqual(problems(chart([GUESSED, SEEN, SAID, WAITING])), [])

    def test_a_section_without_a_decision_table_passes(self):
        self.assertEqual(problems(chart([])), [])

    def test_a_decision_table_without_the_provisional_column_is_reported(self):
        old_shape = chart([], decision_header="| # | 남은 결정 | 선택지와 득실 | 권고 |").replace(
            "없다\n", "| # | 남은 결정 | 선택지와 득실 | 권고 |\n|---|---|---|---|\n| 1 | 결정 | (가) (나) | (가) |\n", 1
        )
        self.assertEqual(problems(old_shape), ["남은 결정 표에 이 칸이 없다: 임시 선택"])

    def test_an_empty_provisional_cell_is_reported(self):
        found = problems(chart([("1", "", None, None, None)]))
        self.assertEqual(found, ["남은 결정 표 1번 줄의 임시 선택 칸이 비었다"])

    def test_waiting_without_a_reason_is_reported(self):
        found = problems(chart([("1", "없다", None, None, None)]))
        self.assertEqual(len(found), 1)
        self.assertIn("없다: <사용자의 답을 기다리는 까닭>", found[0])

    def test_a_provisional_row_without_a_basis_row_is_reported(self):
        found = problems(chart([GUESSED, SEEN], basis_rows=[basis_row(*GUESSED[:1], *GUESSED[2:])]))
        self.assertEqual(found, ["남은 결정 표 2번 줄에 임시 선택이 있는데 임시 선택의 근거 표에 2번 줄이 없다"])

    def test_a_provisional_row_with_no_basis_table_at_all_is_reported(self):
        found = problems(chart([("1", "(가)", None, None, None)]))
        self.assertEqual(found, ["남은 결정 표 1번 줄에 임시 선택이 있는데 임시 선택의 근거 표에 1번 줄이 없다"])

    def test_a_basis_row_for_a_waiting_decision_is_reported(self):
        found = problems(chart([WAITING], basis_rows=[basis_row("4", "짐작: 열어 보면 안다", "없다", "`open a`")]))
        self.assertEqual(found, ["임시 선택의 근거 표 4번 줄은 남은 결정 표에서 임시 선택이 있는 줄이 아니다"])

    def test_a_guess_that_does_not_say_what_to_look_at_is_reported(self):
        found = problems(chart([("1", "(가)", "짐작", "목록 화면", "`open list.html`")]))
        self.assertEqual(len(found), 1)
        self.assertIn("근거의 종류 칸이", found[0])

    def test_a_kind_outside_the_three_is_reported(self):
        found = problems(chart([("1", "(가)", "경험: 대개 그렇다", "목록 화면", "`open list.html`")]))
        self.assertEqual(len(found), 1)
        self.assertIn("'짐작: …', '실물: …', '사용자의 말: …'", found[0])

    def test_user_words_without_quotes_are_reported(self):
        found = problems(chart([("1", "(가)", "사용자의 말: 빨리 열려야 한다고 했다", "없다", "`open list.html`")]))
        self.assertEqual(found, ["임시 선택의 근거 표 1번 줄의 사용자의 말이 따옴표 안에 없다"])

    def test_empty_remake_and_shown_cells_are_reported(self):
        found = problems(chart([("1", "(가)", "짐작: 열어 보면 안다", "", "")]))
        self.assertEqual(
            found,
            ["임시 선택의 근거 표 1번 줄의 다시 만들 결과물 칸이 비었다", "임시 선택의 근거 표 1번 줄의 드러나는 자리 칸이 비었다"],
        )

    def test_a_guess_placed_after_a_seen_basis_is_reported(self):
        seen_first = [("1",) + SEEN[1:], ("2",) + GUESSED[1:]]
        found = problems(chart(seen_first))
        self.assertEqual(found, ["남은 결정 표의 줄이 짐작, 실물, 사용자의 말, 임시 선택이 없는 줄의 차례가 아니다"])

    def test_a_waiting_row_placed_before_a_provisional_row_is_reported(self):
        waiting_first = [("1",) + WAITING[1:], ("2",) + SAID[1:]]
        found = problems(chart(waiting_first))
        self.assertEqual(found, ["남은 결정 표의 줄이 짐작, 실물, 사용자의 말, 임시 선택이 없는 줄의 차례가 아니다"])

    def test_basis_rows_in_another_order_than_the_decisions_are_reported(self):
        swapped = [basis_row(*SEEN[:1], *SEEN[2:]), basis_row(*GUESSED[:1], *GUESSED[2:])]
        found = problems(chart([GUESSED, SEEN], basis_rows=swapped))
        self.assertEqual(found, ["임시 선택의 근거 표의 줄 차례가 남은 결정 표와 다르다"])

    def test_a_basis_table_with_other_columns_is_reported(self):
        renamed = chart([GUESSED]).replace("| # | 근거의 종류 | 다시 만들 결과물 | 드러나는 자리 |", "| # | 근거 | 값 | 자리 |")
        found = problems(renamed)
        self.assertEqual(len(found), 1)
        self.assertIn("임시 선택의 근거 표의 칸이 양식과 다르다", found[0])


class CommandTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "CHART.md"

    def tearDown(self):
        self.temp.cleanup()

    def run_size(self, markdown, *arguments):
        self.path.write_text(markdown, encoding="utf-8")
        printed = io.StringIO()
        sys.argv = ["size.py", str(self.path), *arguments]
        with contextlib.redirect_stdout(printed):
            code = size.main()
        return code, printed.getvalue()

    def test_report_counts_todos_decisions_draft_and_lines(self):
        markdown = chart([GUESSED, WAITING])
        code, printed = self.run_size(markdown)
        line_count = len(markdown.split("\n")) - 1
        self.assertEqual(code, 1)
        self.assertIn(f"지금: 할 일 2 · 남은 결정 2 · draft 1 · 줄 수 {line_count}", printed)
        self.assertIn("크기 표에 행이 없다", printed)

    def test_added_row_makes_the_report_agree_with_the_chart(self):
        code, printed = self.run_size(chart([GUESSED]), "--add", "2026-12-11 첫 멈춤")
        self.assertEqual(code, 0)
        self.assertIn("더한 행: | 2026-12-11 첫 멈춤 | 2 | 1 | 1 |", printed)
        code, printed = self.run_size(self.path.read_text(encoding="utf-8"))
        self.assertEqual(code, 0)
        self.assertIn("마지막 행이 지금 지도와 같다", printed)

    def test_adding_under_the_same_name_rewrites_the_last_row(self):
        self.run_size(chart([GUESSED]), "--add", "2026-12-11 첫 멈춤")
        code, printed = self.run_size(self.path.read_text(encoding="utf-8"), "--add", "2026-12-11 첫 멈춤")
        self.assertEqual(code, 0)
        self.assertIn("고쳐 쓴 행:", printed)
        self.assertEqual(self.path.read_text(encoding="utf-8").count("2026-12-11 첫 멈춤"), 1)

    def test_growth_since_the_last_row_is_printed(self):
        code, printed = self.run_size(chart([GUESSED, WAITING], size_rows=["| 2026-12-10 | 2 | 1 | 1 | 10 |"]))
        self.assertEqual(code, 1)
        self.assertIn("남은 결정 1 → 2", printed)
        self.assertIn("마지막 행이 지금 지도와 다르다", printed)

    def test_a_chart_in_the_wrong_shape_is_refused_before_measuring(self):
        code, printed = self.run_size(chart([("1", "(가)", None, None, None)]))
        self.assertEqual(code, 2)
        self.assertIn("임시 선택의 근거 표에 1번 줄이 없다", printed)
        self.assertNotIn("지금:", printed)

    def test_a_row_is_not_added_to_a_chart_in_the_wrong_shape(self):
        markdown = chart([("1", "(가)", None, None, None)])
        code, _ = self.run_size(markdown, "--add", "2026-12-11 첫 멈춤")
        self.assertEqual(code, 2)
        self.assertEqual(self.path.read_text(encoding="utf-8"), markdown)

    def test_a_made_section_without_a_table_counts_no_draft(self):
        made_table = re.compile(r"(## 결과물\n\n)(?:\|.*\n)+")
        code, printed = self.run_size(made_table.sub(r"\1없다.\n", chart([GUESSED])))
        self.assertEqual(code, 1)
        self.assertIn("draft 0", printed)

    def test_a_made_table_without_the_kind_column_is_reported(self):
        code, printed = self.run_size(chart([GUESSED]).replace("| 바탕 여부 |", "| 어느 쪽 |"))
        self.assertEqual(code, 2)
        self.assertIn("결과물 표에 이 칸이 없다: 바탕 여부", printed)

    def test_a_missing_section_is_reported(self):
        code, printed = self.run_size(chart([GUESSED]).replace("## 결과물", "## 만든 결과"))
        self.assertEqual(code, 2)
        self.assertIn("지도에 이 절이 없다: 결과물", printed)


if __name__ == "__main__":
    unittest.main()
