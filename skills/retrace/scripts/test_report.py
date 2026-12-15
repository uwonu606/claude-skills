import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "report.py"
NINE_HOURS_AHEAD_OF_UTC = "KST-9"
FIRST_SESSION = "aaaaaaaa-0000-0000-0000-000000000001"
SECOND_SESSION = "cccccccc-0000-0000-0000-000000000003"

TRACE = """# 궤적: 시험 작업

지도에서 출발해 사용자가 두 번 방향을 잡았다.

## 궤적 그림

```text
12-10  지도를 세운다 (1)
   │
12-11  범위를 줄인다 (2)   ← 지금
```

## 궤적 표

| # | 시각 | session | 전 → 후 | 종류 | 계기 | 열린 skill | 근거 |
|---|---|---|---|---|---|---|---|
| 1 | 12-10 14:05 | aaaaaaaa | 둘을 묶으려 함 → 묶지 않는다 | 바로잡음 | 앞 답이 묶기를 권했다 | chart, agent, 12-10 14:01 | "묶지 않는다" |
| 2 | 12-11 10:02 | cccccccc | 범위를 넓게 잡음 → <b>좁힌다</b> | 설명 | 앞 답이 `범위`를 넓게 적었다 | 없음 | "범위가 넓다" |

## 받은 말

| 시각 | session | 받은 말 | 받은 구절 |
|---|---|---|---|
| 12-11 10:04 | cccccccc | "권하는 대로 진행해" | 앞 답이 좁힌 범위로 가자고 권했다 |

## 읽은 범위

**넣은 session**: 2개
"""


def user(timestamp, text, **extra):
    return {"type": "user", "timestamp": timestamp, "message": {"content": text}, **extra}


def assistant(timestamp, text):
    return {"type": "assistant", "timestamp": timestamp, "message": {"content": [{"type": "text", "text": text}]}}


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.logs = Path(self.temp.name) / "logs"
        self.logs.mkdir()
        self.write(
            FIRST_SESSION,
            user("2026-12-10T05:00:00.000Z", "지도를 세워 줘"),
            user("2026-12-10T05:01:00.000Z", "Base directory for this skill: /somewhere/skills/chart\n\n# chart", isMeta=True),
            assistant("2026-12-10T05:04:00.000Z", "둘을 한 걸음으로 묶기를 권한다"),
            user("2026-12-10T05:05:00.000Z", "묶지 않는다"),
            assistant("2026-12-10T05:06:00.000Z", "따로 두었다"),
        )
        self.write(
            SECOND_SESSION,
            user("2026-12-11T01:00:00.000Z", "이어서 하자"),
            assistant("2026-12-11T01:01:00.000Z", "범위에 할 일 다섯을 적었다"),
            user("2026-12-11T01:02:00.000Z", "범위가 넓다"),
            assistant("2026-12-11T01:03:00.000Z", "셋으로 좁혀 가기를 권한다"),
            user("2026-12-11T01:04:00.000Z", "권하는 대로 진행해"),
        )
        self.trace = Path(self.temp.name) / "trace-2026-12-11.md"
        self.trace.write_text(TRACE, encoding="utf-8")
        ran = subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), str(self.trace), str(self.logs)],
            env={**os.environ, "TZ": NINE_HOURS_AHEAD_OF_UTC, "RETRACE_HOME": self.temp.name},
            capture_output=True,
            text=True,
        )
        self.printed = ran.stdout.strip()
        self.error = ran.stderr
        self.page = Path(self.printed).read_text(encoding="utf-8") if ran.returncode == 0 else ""

    def tearDown(self):
        self.temp.cleanup()

    def write(self, session, *records):
        with open(self.logs / f"{session}.jsonl", "a", encoding="utf-8") as log:
            for record in records:
                log.write(json.dumps(record, ensure_ascii=False) + "\n")

    def part_of(self, session_id):
        start = self.page.index(f'id="session-{session_id}"')
        end = self.page.find('id="session-', start + 1)
        return self.page[start : end if end != -1 else len(self.page)]

    def test_writes_the_page_next_to_the_trace_and_prints_its_path(self):
        self.assertEqual(self.error, "")
        self.assertEqual(self.printed, str(self.trace.with_suffix(".html")))

    def test_each_row_is_under_its_own_session(self):
        self.assertIn("묶지 않는다", self.part_of("aaaaaaaa"))
        self.assertNotIn("범위가 넓다", self.part_of("aaaaaaaa"))
        self.assertIn("범위가 넓다", self.part_of("cccccccc"))

    def test_a_row_shows_the_answers_around_the_users_word(self):
        first = self.part_of("aaaaaaaa")
        self.assertIn("둘을 한 걸음으로 묶기를 권한다", first)
        self.assertIn("따로 두었다", first)

    def test_an_accepted_word_follows_the_rows_before_it_in_its_session(self):
        second = self.part_of("cccccccc")
        self.assertLess(second.index("범위가 넓다"), second.index("권하는 대로 진행해"))
        self.assertIn("셋으로 좁혀 가기를 권한다", second)

    def test_a_row_and_an_accepted_word_each_have_an_address_another_page_can_link_to(self):
        self.assertIn('id="row-2"', self.part_of("cccccccc"))
        self.assertIn('id="accepted-1"', self.part_of("cccccccc"))
        self.assertIn("A1 · 12-11 10:04", self.part_of("cccccccc"))

    def test_a_session_shows_its_first_word_its_skills_and_where_it_went(self):
        first = self.part_of("aaaaaaaa")
        self.assertIn("지도를 세워 줘", first)
        self.assertIn("chart", first)
        self.assertIn("지도를 세운다", first)
        self.assertNotIn("범위를 줄인다", first)

    def test_each_session_is_a_tab_panel_with_its_own_tab_after_the_overview_tab(self):
        tabs = [self.page.index(f'aria-controls="{panel}"') for panel in ("overview", "session-aaaaaaaa", "session-cccccccc")]
        self.assertEqual(tabs, sorted(tabs))
        for panel in ("overview", "session-aaaaaaaa", "session-cccccccc"):
            self.assertIn(f'id="{panel}" role="tabpanel"', self.page)

    def test_the_overview_links_to_each_session(self):
        start = self.page.index('id="overview" role="tabpanel"')
        overview = self.page[start : self.page.index('id="session-', start)]
        self.assertIn('href="#session-aaaaaaaa"', overview)
        self.assertIn("범위를 줄인다", overview)

    def test_text_from_the_trace_is_escaped(self):
        self.assertIn("&lt;b&gt;좁힌다&lt;/b&gt;", self.page)
        self.assertIn("<code>범위</code>", self.page)


if __name__ == "__main__":
    unittest.main()
