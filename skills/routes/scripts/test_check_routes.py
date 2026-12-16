import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_routes

FILLED = """# 길: 설정 파일의 자리

그린 날: 2026-12-17 · 지도: /work/app/CHART.md

**갈림길**: 설정을 한 파일에 둘지 기능마다 나눌지

**목표**: "설정을 한눈에 보고 싶다" (사용자, 2026-12-16)

**요청의 목적**: 사용자가 설정 하나를 바꿀 때 어디를 열지 묻지 않는다 — "설정을 한눈에 보고 싶다"

**견줄 기준**: 바꿀 설정을 여는 데 드는 파일 수

**지금 위치**: 기능 셋이 저마다 상수로 설정을 들고 있다.

이 문서를 읽고 아래 길 가운데 하나를 고르면 된다.

## 길

| | 한 파일에 모은다 | 기능마다 나눈다 |
|---|---|---|
| 첫 걸음 | config.toml 을 만들고 기능 하나를 옮겨 test 로 확인 | 기능 폴더마다 settings.toml 을 두고 test 로 확인 |
| 돌려 보면 드러나는 사실 | 이름이 겹치는 설정이 있는지 | 기능끼리 함께 쓰는 설정이 있는지 |
| 그 뒤 | 나머지 둘을 옮긴다 | 함께 쓰는 설정을 뺀다 |
| 이득 | 파일 수: 하나만 연다 | 파일 수: 기능을 알면 하나 |
| 손실 | 파일이 길어진다 | 기능을 모르면 셋을 연다 |
| 되돌릴 수 있나 | 옮긴 기능 하나를 되돌린다 | 만든 파일 하나를 지운다 |
| 지도와의 차이 | 없다 | 없다 |

권고: 한 파일에 모은다. 파일 수 기준에서 언제나 하나다

## 다시 내놓은 버린 길

없다

## 무엇을 보고 그렸나

- 지도에서 읽은 절: 목표, 범위, 결정
- 실물에서 본 내용: src/ 의 상수 셋
- 조사에서 온 내용: 없다
- 보지 않고 예상으로 적은 칸: 두 길의 손실
"""

SKILL = Path(__file__).resolve().parent.parent / "SKILL.md"


def template_in_skill():
    text = SKILL.read_text(encoding="utf-8")
    return re.search(r"```markdown\n(# 길: .*?)```", text, re.DOTALL).group(1)


class CheckRoutesTest(unittest.TestCase):
    def test_filled_route_document_passes(self):
        self.assertEqual(check_routes.check(FILLED), [])

    def test_template_in_skill_fails_only_on_placeholders(self):
        problems = check_routes.check(template_in_skill())
        self.assertTrue(problems)
        self.assertEqual([p for p in problems if "placeholder" not in p], [])

    def test_missing_row_and_empty_cell_are_named(self):
        broken = FILLED.replace("| 그 뒤 | 나머지 둘을 옮긴다 | 함께 쓰는 설정을 뺀다 |\n", "").replace(
            "| 손실 | 파일이 길어진다 | 기능을 모르면 셋을 연다 |", "| 손실 | 파일이 길어진다 |  |"
        )
        self.assertEqual(
            check_routes.check(broken),
            ["길 표에 `그 뒤` 줄이 없다", "길 표의 `손실` 줄에 빈 칸이 있다"],
        )

    def test_one_route_and_same_first_step_are_named(self):
        one = FILLED.replace("| | 한 파일에 모은다 | 기능마다 나눈다 |", "| | 한 파일에 모은다 | |")
        self.assertIn("길 표의 머리에 이름 붙은 길이 둘 이상 없다", check_routes.check(one))
        same = FILLED.replace("기능 폴더마다 settings.toml 을 두고 test 로 확인", "config.toml 을 만들고 기능 하나를 옮겨 test 로 확인")
        self.assertEqual(check_routes.check(same), ["첫 걸음이 같은 길이 있다"])

    def test_advice_without_route_name_is_named(self):
        broken = FILLED.replace("권고: 한 파일에 모은다.", "권고: 앞의 것.")
        self.assertEqual(check_routes.check(broken), ["`권고:` 줄에 길 표의 길 이름이 없다"])

    def test_no_guessed_cell_and_missing_section_are_named(self):
        broken = FILLED.replace("- 보지 않고 예상으로 적은 칸: 두 길의 손실", "- 보지 않고 예상으로 적은 칸: 없다").replace(
            "## 다시 내놓은 버린 길\n\n없다\n\n", ""
        )
        self.assertEqual(
            check_routes.check(broken),
            ["절 `## 다시 내놓은 버린 길` 이 없다", "`보지 않고 예상으로 적은 칸` 에 칸이 하나도 없다"],
        )

    def test_missing_head_field_and_leftover_placeholder_are_named(self):
        broken = FILLED.replace("**견줄 기준**: 바꿀 설정을 여는 데 드는 파일 수\n", "").replace("src/ 의 상수 셋", "<연 파일>")
        self.assertEqual(
            check_routes.check(broken),
            ["`**견줄 기준**:` 가 없거나 비었다", "37번째 줄에 placeholder 가 남았다: <연 파일>"],
        )


if __name__ == "__main__":
    unittest.main()
