import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_intent

SCRIPT = Path(__file__).resolve().parent / "check_intent.py"

FILLED = """# 의도: 주간 보고 줄이기

정한 날: 2026-12-17 · 처음 말: "주간 보고가 너무 오래 걸려."

## 목적

"팀장님이 월요일 아침에 5분 안에 읽"을 수 있게 주간 보고를 줄인다. 줄이는 까닭은 "다들 첫 줄만 읽고 닫"기 때문이다. [제안: 숫자는 표 하나로 모은다 — 사용자가 "숫자 찾느라 스크롤한다"고 했다]

다시 말한 문단: "월요일에 팀장님이 5분 안에 다 읽게 하고 싶어. 숫자는 한 곳에 있었으면 해."

## 성공 기준

- 보고 한 장을 5분 안에 읽는다 — "5분 안에 읽"
- 숫자가 한 표에 있다 — [제안: 스크롤을 없앤다]

## 범위 밖

- 보고 도구를 바꾸는 일 — "도구는 그대로 두자"

## 받아들인 짐작

| 짐작 | 판단할 정보 | 사용자의 답 |
|---|---|---|
| 읽는 사람은 팀장 한 명이다 | 기댄 것: "팀장님이 월요일 아침에" · 정해지는 것: 글의 깊이 · 모르는 것: 다른 팀도 읽는지 · 확신: 중간 | "맞아, 다른 팀은 안 읽어. 팀장님만 봐." |

## 물리친 짐작

| 짐작 | 까닭 |
|---|---|
| 보고를 격주로 바꾼다 | "주기는 못 바꿔. 위에서 정한 거야." |

## 남은 물음

- 숫자 표의 칸을 무엇으로 할지
"""


def replaced(old, new):
    assert old in FILLED, old
    return FILLED.replace(old, new)


class CheckIntentTest(unittest.TestCase):
    def assertOnly(self, text, *fragments):
        problems = check_intent.check(text)
        self.assertEqual(len(problems), len(fragments), problems)
        for fragment, problem in zip(fragments, problems):
            self.assertIn(fragment, problem)

    def test_filled_document_passes(self):
        self.assertEqual(check_intent.check(FILLED), [])

    def test_curly_quotes_count_as_user_words(self):
        text = replaced('"팀장님이 월요일 아침에 5분 안에 읽"을', "“팀장님이 월요일 아침에 5분 안에 읽”을")
        self.assertEqual(check_intent.check(text), [])

    def test_purpose_sentence_without_quote_or_proposal(self):
        text = replaced("[제안: 숫자는", "숫자 표는 맨 위에 둔다. [제안: 숫자는")
        self.assertOnly(text, "[3단계] 목적 문단의 문장이 사용자의 말 따옴표도")

    def test_period_inside_quote_does_not_split_sentence(self):
        text = replaced('"다들 첫 줄만 읽고 닫"기', '"다들 첫 줄만 읽어. 그리고 닫"기')
        self.assertEqual(check_intent.check(text), [])

    def test_proposal_without_reason(self):
        text = replaced(' — 사용자가 "숫자 찾느라 스크롤한다"고 했다]', "]")
        self.assertOnly(text, "[3단계] 목적 문단의 제안에")

    def test_unclosed_quote(self):
        text = replaced('"다들 첫 줄만 읽고 닫"기', '"다들 첫 줄만 읽고 닫기')
        self.assertIn("[3단계] 목적 문단에 닫히지 않은 따옴표가 있다", check_intent.check(text))

    def test_missing_restated_paragraph(self):
        text = replaced('다시 말한 문단: "월요일에 팀장님이 5분 안에 다 읽게 하고 싶어. 숫자는 한 곳에 있었으면 해."\n', "")
        self.assertOnly(text, "[3단계] 목적 절에 `다시 말한 문단:")

    def test_restated_paragraph_without_quote(self):
        text = replaced('다시 말한 문단: "월요일에 팀장님이 5분 안에 다 읽게 하고 싶어. 숫자는 한 곳에 있었으면 해."',
                        "다시 말한 문단: 팀장이 빨리 읽게 한다.")
        self.assertOnly(text, "[3단계] 목적 절에 `다시 말한 문단:")

    def test_listed_line_without_quote_or_proposal(self):
        text = replaced('- 보고 도구를 바꾸는 일 — "도구는 그대로 두자"', "- 보고 도구를 바꾸는 일")
        self.assertOnly(text, "[3단계] 절 `범위 밖` 의 줄에")

    def test_listed_section_may_say_none(self):
        text = replaced('- 보고 도구를 바꾸는 일 — "도구는 그대로 두자"', "- 없다")
        self.assertEqual(check_intent.check(text), [])

    def test_bare_agreement_answers(self):
        for answer in ('"맞아요"', '"네." "좋아요!"', "“맞다”", '"다 맞아"'):
            with self.subTest(answer=answer):
                text = replaced('"맞아, 다른 팀은 안 읽어. 팀장님만 봐."', answer)
                self.assertOnly(text, "[2단계] 받아들인 짐작의 사용자의 답이 맞다·네·좋아요")

    def test_agreement_with_own_words_passes(self):
        text = replaced('"맞아, 다른 팀은 안 읽어. 팀장님만 봐."', '"맞아" "팀장님만 봐"')
        self.assertEqual(check_intent.check(text), [])

    def test_answer_without_quote(self):
        text = replaced('"맞아, 다른 팀은 안 읽어. 팀장님만 봐."', "사용자가 동의했다")
        self.assertOnly(text, "[2단계] 받아들인 짐작의 사용자의 답이 따옴표에 든")

    def test_accepted_section_may_say_none(self):
        start = FILLED.index("| 짐작 | 판단할 정보")
        end = FILLED.index("## 물리친 짐작")
        text = FILLED[:start] + "없다\n\n" + FILLED[end:]
        self.assertEqual(check_intent.check(text), [])

    def test_missing_empty_and_misordered_sections(self):
        self.assertOnly(replaced("## 남은 물음\n\n- 숫자 표의 칸을 무엇으로 할지\n", ""), "[4단계] 절 `남은 물음` 이 없다")
        self.assertOnly(replaced("- 숫자 표의 칸을 무엇으로 할지\n", ""), "[4단계] 절 `남은 물음` 이 비었다")
        swapped = replaced("## 성공 기준", "## 범위 밖 임시").replace("## 범위 밖\n", "## 성공 기준\n").replace("## 범위 밖 임시", "## 범위 밖")
        self.assertIn("[4단계] 절의 차례가 모양과 다르다", check_intent.check(swapped))

    def test_table_header_and_empty_cell(self):
        self.assertOnly(replaced("| 짐작 | 까닭 |", "| 짐작 | 이유 |"), "[4단계] 절 `물리친 짐작` 의 표 칸이 모양과 다르다")
        self.assertOnly(replaced('| "주기는 못 바꿔. 위에서 정한 거야." |', "|  |"), "[4단계] 절 `물리친 짐작` 의 표에 빈 칸")

    def test_head_lines(self):
        self.assertOnly(replaced("# 의도: 주간 보고 줄이기", "# 의도:"), "[4단계] 제목")
        self.assertOnly(replaced('처음 말: "주간 보고가 너무 오래 걸려."', "처음 말: 주간 보고"), "[1단계] 첫머리의 `처음 말:`")

    def test_placeholder_left(self):
        self.assertOnly(replaced("- 숫자 표의 칸을 무엇으로 할지", "- <이번에 좁히지 못한 것>"), "[4단계] ")

    def test_placeholder_in_inline_code_is_ignored(self):
        self.assertEqual(check_intent.check(replaced("- 숫자 표의 칸을 무엇으로 할지", "- `INTENT-<이름>.md` 를 나눌지")), [])

    def test_command_prints_count_and_exit_code(self):
        with tempfile.TemporaryDirectory() as folder:
            good = Path(folder) / "INTENT-good.md"
            good.write_text(FILLED, encoding="utf-8")
            bad = Path(folder) / "INTENT-bad.md"
            bad.write_text(replaced('"맞아, 다른 팀은 안 읽어. 팀장님만 봐."', '"네"'), encoding="utf-8")
            passed = subprocess.run([sys.executable, "-I", str(SCRIPT), str(good)], capture_output=True, text=True)
            failed = subprocess.run([sys.executable, "-I", str(SCRIPT), str(bad)], capture_output=True, text=True)
        self.assertEqual((passed.returncode, passed.stdout.strip().splitlines()[-1]), (0, "고칠 줄: 0"))
        self.assertEqual((failed.returncode, failed.stdout.strip().splitlines()[-1]), (1, "고칠 줄: 1"))


if __name__ == "__main__":
    unittest.main()
