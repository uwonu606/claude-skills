import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_plan

SCRIPT = Path(__file__).resolve().parent / "check_plan.py"

STEP1 = """# 빈 줄을 건너뛰는 읽기

## 1. 시험

**결과**: 빈 줄이 든 입력도 끝까지 읽힌다.
**이유**: 지금 읽기는 첫 빈 줄에서 멈춘다고 본다.
**경계**: /tmp/demo 안만 읽고 쓴다. HOME 은 /tmp/demo/home 으로 바꿔 돌린다.
**실행 조건**: 기준선과 변경 모두 `read.py` 에 같은 입력 파일을 준다. 남은 차이 없다.

| 시험 | 실패 조건 | 기준선의 실패 출력 | 잘못 판정될 출력 |
|---|---|---|---|
| 빈 줄 | 3줄 가운데 3줄을 읽지 않으면 실패 | 1줄만 읽는다 | 줄 수만 맞고 내용이 틀린 출력은 실패로 본다 |
"""

STEP2 = """
## 2. 기준선

| 시험 | 판정 | 근거 여부 | 출력 위치 |
|---|---|---|---|
| 빈 줄 | 실패 | 예. 빈 줄에서 멈춰 실패했다 | /tmp/demo/out/base.txt |

**남은 시험**: 빈 줄
"""

STEP3 = """
## 3. 변경

| 변경 | 확인할 시험 | 넣은 상태의 판정 | 뺀 상태의 판정 | 결정 |
|---|---|---|---|---|
| 끝 판정을 고친다 | 빈 줄 | 통과 | 실패 | 남김 |
| 설정 파일을 더한다 | 빈 줄 | 통과 | 통과 | 뺌 |

| 뺀 변경 | 들일 조건 |
|---|---|
| 설정 파일을 더한다 | 입력 형식이 둘 이상이 될 때 |

**경계 밖에서 건드린 자료**: 없다
"""

FULL = STEP1 + STEP2 + STEP3


class CheckPlanTest(unittest.TestCase):
    def test_full_plan_passes(self):
        self.assertEqual(check_plan.check(FULL), [])

    def test_step_one_alone_passes_at_step_one(self):
        self.assertEqual(check_plan.check(STEP1, 1), [])

    def test_step_one_alone_fails_at_step_three(self):
        problems = check_plan.check(STEP1)
        self.assertIn("절 `2. 기준선` 이 없다", problems)
        self.assertIn("절 `3. 변경` 이 없다", problems)

    def test_tests_written_after_baseline_fail(self):
        problems = check_plan.check(STEP2 + STEP1 + STEP3)
        self.assertTrue(any(problem.startswith("절의 차례가") for problem in problems))

    def test_missing_label_line(self):
        problems = check_plan.check(FULL.replace("**이유**: 지금 읽기는 첫 빈 줄에서 멈춘다고 본다.\n", ""))
        self.assertIn("절 `1. 시험` 에 **이유** 줄이 없거나 비었다", problems)

    def test_empty_baseline_failure_output(self):
        problems = check_plan.check(FULL.replace("| 1줄만 읽는다 |", "|  |"))
        self.assertTrue(any("칸이 비거나" in problem for problem in problems))

    def test_no_tests(self):
        text = FULL.replace("| 빈 줄 | 3줄 가운데 3줄을 읽지 않으면 실패 | 1줄만 읽는다 | 줄 수만 맞고 내용이 틀린 출력은 실패로 본다 |\n", "")
        self.assertIn("절 `1. 시험` 의 표에 시험이 하나도 없다", check_plan.check(text, 1))

    def test_test_without_baseline(self):
        problems = check_plan.check(FULL.replace("| 빈 줄 | 실패 |", "| 다른 시험 | 실패 |"))
        self.assertIn("시험 `빈 줄` 의 기준선 판정이 절 `2. 기준선` 에 없다", problems)

    def test_change_without_removed_state(self):
        problems = check_plan.check(FULL.replace("| 통과 | 실패 | 남김 |", "| 통과 |  | 남김 |"))
        self.assertTrue(any("칸이 비거나" in problem for problem in problems))

    def test_dropped_change_without_condition(self):
        problems = check_plan.check(FULL.replace("| 설정 파일을 더한다 | 입력 형식이 둘 이상이 될 때 |\n", ""))
        self.assertIn("뺀 변경 `설정 파일을 더한다` 의 들일 조건이 없다", problems)

    def test_unknown_decision(self):
        problems = check_plan.check(FULL.replace("| 남김 |", "| 보류 |"))
        self.assertIn("변경 `끝 판정을 고친다` 의 결정이 남김이나 뺌이 아니다: 보류", problems)

    def test_placeholder_left(self):
        problems = check_plan.check(FULL.replace("**경계 밖에서 건드린 자료**: 없다", "**경계 밖에서 건드린 자료**: <건드린 자료>"))
        self.assertTrue(any("placeholder" in problem for problem in problems))

    def test_cli_last_line_and_exit_code(self):
        with tempfile.TemporaryDirectory() as folder:
            good = Path(folder) / "good.md"
            good.write_text(FULL, encoding="utf-8")
            bad = Path(folder) / "bad.md"
            bad.write_text(STEP1, encoding="utf-8")
            ran = subprocess.run([sys.executable, "-I", str(SCRIPT), str(good)], capture_output=True, text=True)
            self.assertEqual((ran.returncode, ran.stdout.splitlines()[-1]), (0, "고칠 줄: 0"))
            ran = subprocess.run([sys.executable, "-I", str(SCRIPT), str(bad), "--step", "1"], capture_output=True, text=True)
            self.assertEqual(ran.returncode, 0)
            ran = subprocess.run([sys.executable, "-I", str(SCRIPT), str(bad)], capture_output=True, text=True)
            self.assertEqual((ran.returncode, ran.stdout.splitlines()[-1]), (1, "고칠 줄: 2"))


if __name__ == "__main__":
    unittest.main()
