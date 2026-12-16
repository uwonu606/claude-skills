import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_cause

FILLED = """# 원인: 빈 줄에서 멈춤

쓴 날: 2026-12-17 · 작업 폴더: /tmp/demo

**무슨 일**: 빈 줄이 든 입력을 주면 끝까지 읽어야 하는데 첫 빈 줄에서 멈춘다.

**원인**: 읽는 고리가 빈 줄을 파일의 끝으로 본다. 확인됐다

**남은 결정**: 빈 줄 판정을 고칠지, 이 입력만 따로 다룰지.

## 무슨 일이 있었나

- 기대 결과: 모든 줄을 읽는다. `CHART.md` 의 목표에 있다
- 실제 결과: 3줄 가운데 1줄만 읽었다
- 언제, 어디서: 2026-12-16, `CAUSE-<이름>.md` 를 읽다가

## 다시 일으키는 법

```bash
printf 'a\\n\\nb\\n' | python3 /tmp/demo/read.py
## 이것은 출력이다
```

5번 돌려 5번 나왔다.

## 원인

**확인된 원인**

| 원인 | 확인한 실험 |
|---|---|
| 빈 줄을 끝으로 본다 | 1 |

**추정**

없다

## 원인을 확인한 실험

실험용 고침은 원인이 맞는지 보는 데만 썼고 되돌렸다. 고친 것은 "고친 결과" 절에 있다.

| # | 추정 원인 | 실험용 고침 | 바꿨을 때 | 되돌렸을 때 |
|---|---|---|---|---|
| 1 | 빈 줄을 끝으로 본다 | `if not line` 을 `if line == ''` 로 | 15번 모두 사라짐 | 5번 모두 다시 나옴 |

## 기각한 가설

없다

## 고칠 길

| 길 | 길의 종류 | 이득 | 손실 |
|---|---|---|---|
| 끝 판정을 고친다 | 원인을 없앤다 | 같은 고리를 쓰는 곳이 다 고쳐진다 | 고리를 쓰는 셋을 다시 확인해야 한다 |
| 빈 줄을 미리 지운다 | 이 경우만 돌게 한다 | 한 곳만 바뀐다 | 원인이 남는다 |

권고: 끝 판정을 고친다. 확인된 원인을 없앤다.

## 고친 결과

이 문서의 고칠 길대로 고칠 때마다 아래 표에 한 줄을 더한다.

| 고른 길 | 고침 | 고치기 전 | 고친 뒤 |
|---|---|---|---|

## 같은 원인이 있는 다른 위치

찾아본 범위: `/tmp/demo` 를 grep 했다

| 위치 | 어떻게 봤나 |
|---|---|
| `write.py` | 읽어서 그렇게 봤다 |

## 미확인 범위

- Windows 줄 끝은 돌려 보지 않았다
"""


def problems(text):
    return check_cause.check(text)


class CheckCauseTest(unittest.TestCase):
    def test_a_filled_document_passes(self):
        self.assertEqual(problems(FILLED), [])

    def test_a_missing_section_is_reported(self):
        text = FILLED.replace("## 기각한 가설\n\n없다\n\n", "")
        self.assertIn("절 `기각한 가설` 이 없다", problems(text))

    def test_an_empty_section_is_reported(self):
        text = FILLED.replace("## 기각한 가설\n\n없다\n", "## 기각한 가설\n\n")
        self.assertTrue(any("`기각한 가설` 이 비었다" in p for p in problems(text)))

    def test_a_renamed_column_is_reported(self):
        text = FILLED.replace("| 고른 길 | 고침 | 고치기 전 | 고친 뒤 |", "| 고른 길 | 고침 | 전 | 후 |")
        self.assertTrue(any("고친 결과" in p and "표" in p for p in problems(text)))

    def test_a_confirmed_cause_without_the_revert_run_is_reported(self):
        text = FILLED.replace("| 15번 모두 사라짐 | 5번 모두 다시 나옴 |", "| 15번 모두 사라짐 |  |")
        self.assertTrue(any("실험 1 에 바꿨을 때와 되돌렸을 때가 다 있지 않다" in p for p in problems(text)))

    def test_a_confirmed_cause_without_an_experiment_number_is_reported(self):
        text = FILLED.replace("| 빈 줄을 끝으로 본다 | 1 |", "| 빈 줄을 끝으로 본다 | 위 실험 |")
        self.assertTrue(any("실험 번호를 가리키지 않는다" in p for p in problems(text)))

    def test_a_cause_line_without_its_state_is_reported(self):
        text = FILLED.replace("파일의 끝으로 본다. 확인됐다", "파일의 끝으로 본다.")
        self.assertTrue(any("확인됐다 · 추정이다 · 모른다" in p for p in problems(text)))

    def test_an_unknown_path_kind_is_reported(self):
        text = FILLED.replace("| 원인을 없앤다 |", "| 근본 고침 |")
        self.assertTrue(any("길의 종류 `근본 고침`" in p for p in problems(text)))

    def test_paths_without_a_recommendation_are_reported(self):
        text = FILLED.replace("권고: 끝 판정을 고친다. 확인된 원인을 없앤다.\n", "")
        self.assertIn("절 `고칠 길` 에 `권고:` 줄이 없다", problems(text))

    def test_a_failed_row_needs_the_premise_line(self):
        row = "| 끝 판정을 고친다 | 고리 수정 | 5번 중 5번 | 실패. 5번 중 2번 |\n"
        text = FILLED.replace("|---|---|---|---|\n\n## 같은", "|---|---|---|---|\n" + row + "\n## 같은")
        self.assertTrue(any("전제:` 줄이 없거나 비었다" in p for p in problems(text)))
        with_premise = text.replace(row + "\n", row + "\n실패한 고침이 기댄 전제: 입력이 UTF-8 이다. 돌려 보니 맞았다\n\n")
        self.assertEqual(problems(with_premise), [])

    def test_a_premise_line_without_a_failed_row_is_reported(self):
        text = FILLED.replace("|---|---|---|---|\n\n## 같은", "|---|---|---|---|\n\n실패한 고침이 기댄 전제: 없음\n\n## 같은")
        self.assertTrue(any("실패한 줄이 없는데" in p for p in problems(text)))

    def test_a_fixed_row_must_start_with_pass_or_fail(self):
        row = "| 끝 판정을 고친다 | 고리 수정 | 5번 중 5번 | 잘 됨 |\n"
        text = FILLED.replace("|---|---|---|---|\n\n## 같은", "|---|---|---|---|\n" + row + "\n## 같은")
        self.assertTrue(any("통과나 실패로 시작하지 않는다" in p for p in problems(text)))

    def test_a_placeholder_left_in_prose_is_reported(self):
        text = FILLED.replace("Windows 줄 끝은 돌려 보지 않았다", "<돌려 보지 않은 것>")
        self.assertTrue(any("placeholder `<돌려 보지 않은 것>`" in p for p in problems(text)))

    def test_angle_brackets_in_code_or_without_korean_are_not_placeholders(self):
        self.assertFalse(any("placeholder" in p for p in problems(FILLED + "\nList<String> 은 그대로다\n")))

    def test_the_template_in_skill_md_has_the_sections_and_columns_this_script_expects(self):
        skill = (Path(__file__).resolve().parent.parent / "SKILL.md").read_text(encoding="utf-8")
        template = re.search(r"```markdown\n(.*?)\n```\n", skill, re.DOTALL).group(1)
        structural = [p for p in problems(template) if p.startswith(("절 ", "제목", "첫머리"))]
        self.assertEqual(structural, [])
        self.assertTrue(any("placeholder" in p for p in problems(template)))


if __name__ == "__main__":
    unittest.main()
