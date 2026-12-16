import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check

CONDITIONS = ["누구에게 가나", "draft 라고 밝히나", "얼마나 오래 가나", "무엇에 닿나", "그 위에 다른 것이 지어지나"]

DOCUMENT = """# 내보내기 전 보기: login

본 날: 2026-12-17 · 가린 횟수: 1 · 가린 대화: 다른 대화 · 내보낼 대상: /work/app 의 branch `login` · 목적지: main

**한눈에**: 부분 둘 가운데 draft 가 하나다. 세션 저장은 그대로 나가면 안 된다.

**남은 결정**: 한 부분이 남았고, 다 고르면 고칠 부분을 다시 만든다.

내보낼 대상을 부분으로 나눠 보았다. 바탕은 하기로 한 일이 이번에 돌린 확인으로 모두 통과한 부분이고, draft 는 미확인 범위가 남은 부분이다. 누가 썼는지로 가르지 않았다.

## 남은 결정

| # | 부분 | 선택지와 득실 | 권고 | 사용자의 선택 |
|---|---|---|---|---|
| 1 | 세션 저장 | (가) 처음부터 제대로 다시 쓴다. 시험과 함께 새로 쓴다. 이틀(예상) (나) 내보내지 않는다. 로그인이 서지 않는다 | (가). 그 위에 다른 것이 지어지나: 로그인이 기댄다 | {choice} |

## 경계 조건

draft 가 그대로 나가도 되는지를 가르는 다섯 물음이다.

| 조건 | 지금 아는 값 | 어디서 알았나 |
|---|---|---|
| 누구에게 가나 | 남이 쓴다 | 목적지 |
| draft 라고 밝히나 | 자리가 없다 | 모른다 |
| 얼마나 오래 가나 | 계속 남는다 | 모른다 |
| 무엇에 닿나 | 닿지 않는다 | `session.py` |
| 그 위에 다른 것이 지어지나 | 로그인이 기댄다 | `login.py` |

"모른다"로 둔 두 조건은 무거운 쪽으로 놓았다. 곧 치운다면 권고는 (나)로 바뀐다.

## 부분별 판정

| 부분 | 바탕 여부 | 하기로 한 일 | 이번에 돌려서 확인한 범위 | 미확인 범위 |
|---|---|---|---|---|
| 로그인 화면 (`login.py`) | 바탕 | 비밀번호로 들어간다 | `pytest tests/test_login.py`, 통과, 1번 | 없다 |
| 세션 저장 (`session.py`) | draft | 세션이 하루 간다 | 돌린 확인 없다 | 만료가 하루인지 보는 시험이 없다 |

다시 돌려 보는 법: `cd /work/app && pytest tests/test_login.py`

지도와의 차이: 지도가 없다

## 버릴 때 남길 기록

draft 인 부분을 버리는 쪽으로 고르면 code 는 없어지고 아래가 남는다.

| 부분 | 마음에 든 생각 | 드러난 고칠 점 |
|---|---|---|
| 세션 저장 | "로그인은 하루 유지" | 만료를 시험하지 않는다 |
"""


def document(choice="아직"):
    return DOCUMENT.replace("{choice}", choice)


class CheckTest(unittest.TestCase):
    def test_document_in_the_shape_passes(self):
        self.assertEqual(check.check(document(), CONDITIONS), [])

    def test_user_words_and_agent_decision_pass(self):
        self.assertEqual(check.check(document('"다시 써" (사용자, 2026-12-17)'), CONDITIONS), [])
        self.assertEqual(check.check(document("처음부터 제대로 다시 쓴다 (agent 가 정함, 2026-12-17)"), CONDITIONS), [])

    def test_choice_without_decider_is_named(self):
        problems = check.check(document("다시 쓴다"), CONDITIONS)
        self.assertEqual(len(problems), 1)
        self.assertIn("사용자의 선택이", problems[0])

    def test_missing_head_field_and_bad_count_are_named(self):
        broken = document().replace("가린 횟수: 1", "가린 횟수: 처음").replace(" · 목적지: main", "")
        self.assertEqual(
            check.check(broken, CONDITIONS),
            ["첫머리에 `목적지` 이 없다", "가린 횟수가 1 이상의 정수가 아니다: 처음"],
        )

    def test_decision_rows_must_match_draft_parts(self):
        broken = document().replace("| 로그인 화면 (`login.py`) | 바탕 |", "| 로그인 화면 (`login.py`) | draft |")
        self.assertEqual(check.check(broken, CONDITIONS), ["남은 결정의 줄 1 개가 draft 인 부분 2 개와 다르다"])

    def test_missing_condition_section_and_renamed_column_are_named(self):
        broken = document().replace("| 무엇에 닿나 | 닿지 않는다 | `session.py` |\n", "")
        broken = broken.replace("| 부분 | 마음에 든 생각 | 드러난 고칠 점 |", "| 부분 | 생각 | 드러난 고칠 점 |")
        self.assertEqual(
            check.check(broken, CONDITIONS),
            ["`## 버릴 때 남길 기록` 표의 칸이 모양과 다르다: 부분 | 생각 | 드러난 고칠 점", "경계 조건 `무엇에 닿나` 의 줄이 없다"],
        )

    def test_placeholder_outside_code_is_named_and_inside_code_is_not(self):
        broken = document().replace("지도와의 차이: 지도가 없다", "지도와의 차이: <지도의 결과물 절에 적힌 것>")
        self.assertEqual(check.check(broken, CONDITIONS), ["placeholder 가 남았다: <지도의 결과물 절에 적힌 것>"])
        in_code = document().replace("지도와의 차이: 지도가 없다", "지도와의 차이: `PREFLIGHT-<이름>.md` 를 보라")
        self.assertEqual(check.check(in_code, CONDITIONS), [])

    def test_discarded_part_needs_a_record_row(self):
        broken = document('처음부터 제대로 다시 쓴다 (agent 가 정함, 2026-12-17)').replace('| 세션 저장 | "로그인은 하루 유지" | 만료를 시험하지 않는다 |\n', "")
        self.assertEqual(check.check(broken, CONDITIONS), ["버리는 쪽을 고른 부분이 `## 버릴 때 남길 기록` 에 없다: 세션 저장"])

    def test_empty_decisions_written_as_none_pass(self):
        all_basis = document().replace("| 세션 저장 (`session.py`) | draft |", "| 세션 저장 (`session.py`) | 바탕 |")
        start = all_basis.index("| # | 부분 |")
        end = all_basis.index("## 경계 조건")
        self.assertEqual(check.check(all_basis[:start] + "없다\n\n" + all_basis[end:], CONDITIONS), [])

    def test_only_the_first_table_of_a_section_is_the_shape(self):
        extra = document().replace("## 경계 조건", "| 말 | 그 앞 답 |\n|---|---|\n| 하나 | 둘 |\n\n## 경계 조건", 1)
        extra = extra.replace("\n\n| 말 | 그 앞 답 |", "\n\n덧붙인 표:\n\n| 말 | 그 앞 답 |", 1)
        self.assertEqual(check.check(extra, CONDITIONS), [])

    def test_missing_verdict_line_is_named(self):
        broken = document().replace("지도와의 차이: 지도가 없다\n", "")
        self.assertEqual(check.check(broken, CONDITIONS), ["`## 부분별 판정` 에 `지도와의 차이:` 줄이 없다"])

    def test_conditions_are_read_from_draft_terms(self):
        self.assertEqual(check.boundary_conditions(check.DRAFT_TERMS.read_text(encoding="utf-8")), CONDITIONS)

    def test_main_prints_count_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "PREFLIGHT-login.md"
            path.write_text(document(), encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = check.main([str(path)])
            self.assertEqual((code, output.getvalue()), (0, "고칠 줄: 0\n"))


if __name__ == "__main__":
    unittest.main()
