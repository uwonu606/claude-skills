import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "turns.py"
NINE_HOURS_AHEAD_OF_UTC = "KST-9"
EARLIER_SESSION = "aaaaaaaa-0000-0000-0000-000000000001"
QUIET_SESSION = "bbbbbbbb-0000-0000-0000-000000000002"
LATER_SESSION = "cccccccc-0000-0000-0000-000000000003"
LAST_TURN_OF_THE_FIRST_READ = "2026-12-10 16:47:31"


def user(timestamp, text, **extra):
    return {"type": "user", "timestamp": timestamp, "message": {"content": text}, **extra}


def assistant(timestamp, text):
    return {"type": "assistant", "timestamp": timestamp, "message": {"content": [{"type": "text", "text": text}]}}


def turns(*args):
    return subprocess.run(
        [sys.executable, "-I", "-B", str(SCRIPT), *args],
        env={**os.environ, "TZ": NINE_HOURS_AHEAD_OF_UTC},
        capture_output=True,
        text=True,
    )


class TurnsTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.logs = Path(self.temp.name)
        self.write(
            EARLIER_SESSION,
            user("2026-12-10T05:00:00.000Z", "첫 요청"),
            assistant("2026-12-10T05:00:10.000Z", "첫 답"),
            user("2026-12-10T07:47:31.500Z", "방향을 바꾼다"),
        )
        self.write(QUIET_SESSION, user("2026-12-10T06:00:00.000Z", "다른 session 의 말"))

    def tearDown(self):
        self.temp.cleanup()

    def write(self, session, *records):
        with open(self.logs / f"{session}.jsonl", "a", encoding="utf-8") as log:
            for record in records:
                log.write(json.dumps(record, ensure_ascii=False) + "\n")

    def work_goes_on_after_the_first_read(self):
        self.write(EARLIER_SESSION, user("2026-12-10T09:00:05.000Z", "이어서 한 말"))
        self.write(LATER_SESSION, user("2026-12-11T01:00:00.000Z", "새 session 의 말"))

    def users(self, *args):
        done = turns("users", str(self.logs), *args)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def test_users_lists_every_user_turn_in_local_time(self):
        out = self.users()
        self.assertIn("# times in KST", out)
        self.assertIn("## aaaaaaaa 2026-12-10 14:00 (2 user turns)", out)
        self.assertIn("[12-10 14:00] aaaaaaaa | 첫 요청", out)
        self.assertIn("[12-10 16:47] aaaaaaaa | 방향을 바꾼다", out)
        self.assertIn("[12-10 15:00] bbbbbbbb | 다른 session 의 말", out)
        self.assertNotIn("첫 답", out)

    def test_read_line_spans_the_first_and_last_user_turn_to_the_second(self):
        self.assertIn(f"# read 2026-12-10 14:00:00 ~ {LAST_TURN_OF_THE_FIRST_READ} (3 user turns)", self.users())

    def test_after_keeps_only_later_user_turns(self):
        self.work_goes_on_after_the_first_read()
        out = self.users("--after", LAST_TURN_OF_THE_FIRST_READ)
        self.assertIn("[12-10 18:00] aaaaaaaa | 이어서 한 말", out)
        self.assertIn("[12-11 10:00] cccccccc | 새 session 의 말", out)
        self.assertNotIn("첫 요청", out)
        self.assertNotIn("방향을 바꾼다", out)
        self.assertIn("# read 2026-12-10 18:00:05 ~ 2026-12-11 10:00:00 (2 user turns)", out)

    def test_after_leaves_out_sessions_without_a_later_user_turn(self):
        self.work_goes_on_after_the_first_read()
        out = self.users("--after", LAST_TURN_OF_THE_FIRST_READ)
        self.assertNotIn("bbbbbbbb", out)
        self.assertIn("## aaaaaaaa 2026-12-10 14:00 (1 user turns)", out)
        self.assertIn("## cccccccc 2026-12-11 10:00 (1 user turns)", out)

    def test_end_of_the_read_line_given_back_as_after_reads_nothing(self):
        read_line = next(line for line in self.users().splitlines() if line.startswith("# read "))
        end_of_read = read_line.split(" ~ ")[1].split(" (")[0]
        out = self.users("--after", end_of_read)
        self.assertIn("# read nothing", out)
        self.assertNotIn("## ", out)

    def test_after_without_seconds_starts_at_the_top_of_that_minute(self):
        out = self.users("--after", "2026-12-10 16:47")
        self.assertIn("방향을 바꾼다", out)
        self.assertNotIn("첫 요청", out)

    def test_after_with_an_offset_is_the_same_moment(self):
        self.work_goes_on_after_the_first_read()
        in_utc = self.users("--after", "2026-12-10T07:47:31+00:00")
        self.assertEqual(in_utc, self.users("--after", LAST_TURN_OF_THE_FIRST_READ))

    def test_after_that_is_not_a_time_is_refused(self):
        done = turns("users", str(self.logs), "--after", "어제")
        self.assertEqual(done.returncode, 2)
        self.assertIn("not a local time", done.stderr)

    def test_subagent_turns_meta_turns_and_skill_bodies_are_not_user_turns(self):
        self.write(
            LATER_SESSION,
            user("2026-12-11T01:00:00.000Z", "사용자가 한 말"),
            user("2026-12-11T01:00:01.000Z", "subagent 가 받은 말", isSidechain=True),
            user("2026-12-11T01:00:02.000Z", "harness 가 넣은 말", isMeta=True),
            user("2026-12-11T01:00:03.000Z", "Base directory for this skill: /somewhere"),
            user("2026-12-11T01:00:04.000Z", "<local-command-stdout>ok</local-command-stdout>"),
        )
        out = self.users()
        self.assertIn("## cccccccc 2026-12-11 10:00 (1 user turns)", out)
        self.assertIn("cccccccc | 사용자가 한 말", out)

    def test_slash_command_is_shown_as_its_name_and_arguments(self):
        command = "<command-name>/retro</command-name><command-args>왜 불어났나</command-args>"
        self.write(LATER_SESSION, user("2026-12-11T01:00:00.000Z", command))
        self.assertIn("cccccccc | /retro 왜 불어났나", self.users())

    def test_around_shows_the_turns_next_to_the_matching_user_turn(self):
        done = turns("around", str(self.logs), "aaaaaaaa", "방향을")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("--- A [12-10 14:00 KST] aaaaaaaa\n첫 답", done.stdout)
        self.assertIn("--- U [12-10 16:47 KST] aaaaaaaa\n방향을 바꾼다", done.stdout)


if __name__ == "__main__":
    unittest.main()
