import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_sketch

FILLED = """# 시안: 버튼 배치

만든 날: 2026-12-17 · 자리: /tmp/app-sketch-button, branch sketch-button

**남은 결정**: 저장 버튼을 위에 둘지 아래에 둘지

**견줄 기준**: 긴 글을 쓰다 바로 저장하는가 "스크롤 없이 저장하고 싶어"

이 시안은 위 기준을 견주려고 빠르게 만든 draft 다.

## 보는 법

1. `open /tmp/app-sketch-button/index.html`

## 시안

| 시안 | 다른 시안과 다른 점 | 기준마다의 결과 | 고를 때의 득실 |
|---|---|---|---|
| 위 | 버튼이 머리에 붙는다 | 스크롤 없이 보인다 | 늘 보인다. 글과 멀다 |
| 아래 | 버튼이 글 끝에 붙는다 | 긴 글에서 가르지 못함: 지어낸 글이 짧다 | 글과 가깝다. 스크롤해야 한다 |

권고: 위. 스크롤 없이 저장한다는 기준에서 보였다

## 지시대로 만든 부분

없다

## 가짜 부분

| 가짜 부분 | 무엇으로 대신했나 | 이은 뒤의 확인 |
|---|---|---|
| 저장 | 박아 둔 값 | 실제 저장 API 로 저장되는지 |

## 미확인 부분

이 시안은 빠르게 만든 것이고 아래는 확인하지 않았다.

- 모바일 화면

## 만들다 드러난 사실

없다

## 처분 조건

- 고르면: 위에 붙인 버튼의 모양
- 버리면: 없다
"""


class CheckSketchTest(unittest.TestCase):
    def test_filled_document_passes(self):
        self.assertEqual(check_sketch.check(FILLED), [])

    def test_chosen_document_with_only_the_choose_line_passes(self):
        chosen = FILLED.replace("**남은 결정**: 저장 버튼을 위에 둘지 아래에 둘지", '**사용자의 선택**: "위로 하자" (2026-12-18)')
        chosen = chosen.replace("- 버리면: 없다\n", "")
        self.assertEqual(check_sketch.check(chosen), [])

    def test_unfilled_template_lines_are_named(self):
        broken = FILLED.replace("- 모바일 화면", "- <확인하지 않은 것>")
        number = broken.splitlines().index("- <확인하지 않은 것>") + 1
        self.assertEqual(check_sketch.check(broken), [f"{number}줄: placeholder <확인하지 않은 것> 가 남았다"])

    def test_missing_and_empty_sections_are_named(self):
        broken = FILLED.replace("## 만들다 드러난 사실\n\n없다\n\n", "").replace("## 지시대로 만든 부분\n\n없다\n", "## 지시대로 만든 부분\n")
        self.assertEqual(
            check_sketch.check(broken),
            ['지시대로 만든 부분: 비었다. 줄이 없으면 "없다"고 적는다', "만들다 드러난 사실: 절이 없다"],
        )

    def test_empty_cells_and_missing_lines_are_named(self):
        broken = (
            FILLED.replace("| 실제 저장 API 로 저장되는지 |", "|  |")
            .replace("권고: 위. 스크롤 없이 저장한다는 기준에서 보였다\n", "")
            .replace("**견줄 기준**: 긴 글을 쓰다 바로 저장하는가 \"스크롤 없이 저장하고 싶어\"\n", "")
            .replace("- 고르면: 위에 붙인 버튼의 모양\n", "")
        )
        self.assertEqual(
            check_sketch.check(broken),
            [
                "첫머리: `**견줄 기준**:` 줄이 없다",
                "시안: `권고:` 줄이 없다",
                "가짜 부분: `저장` 줄의 3번째 칸이 비었다",
                "처분 조건: `- 고르면:` 줄이 없다",
            ],
        )

    def test_html_tags_are_not_placeholders(self):
        with_html = FILLED.replace("- 모바일 화면", "- 모바일 화면의 `<button>` 크기")
        self.assertEqual(check_sketch.check(with_html), [])

    def test_command_prints_count_and_fails_on_problems(self):
        script = Path(__file__).resolve().parent / "check_sketch.py"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "SKETCH-button.md"
            path.write_text(FILLED.replace("## 미확인 부분", "## 확인 안 한 것"), encoding="utf-8")
            result = subprocess.run([sys.executable, "-I", str(script), str(path)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.splitlines(), ["미확인 부분: 절이 없다", "고칠 줄: 1"])


if __name__ == "__main__":
    unittest.main()
