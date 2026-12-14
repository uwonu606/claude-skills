import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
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


def sent_while_the_agent_worked(timestamp, text, kind="human"):
    queued = {"type": "queued_command", "prompt": text, "commandMode": "prompt", "origin": {"kind": kind}}
    return {"type": "attachment", "timestamp": timestamp, "attachment": queued}


def skill_loaded(timestamp, skill):
    return user(timestamp, f"Base directory for this skill: /somewhere/skills/{skill}\n\n# {skill}", isMeta=True)


def skill_call(timestamp, skill):
    opened = {"type": "tool_use", "name": "Skill", "input": {"skill": skill}}
    return {"type": "assistant", "timestamp": timestamp, "message": {"content": [opened]}}


HOME_WITHOUT_RECORDS = tempfile.mkdtemp()


def turns(*args, home=HOME_WITHOUT_RECORDS, stdin=None):
    return subprocess.run(
        [sys.executable, "-I", "-B", str(SCRIPT), *args],
        env={**os.environ, "TZ": NINE_HOURS_AHEAD_OF_UTC, "RETRACE_HOME": str(home)},
        input=stdin,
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

    def test_summaries_and_notifications_the_harness_wrote_are_not_user_turns(self):
        self.write(
            LATER_SESSION,
            user("2026-12-11T01:00:00.000Z", "사람이 친 말", origin={"kind": "human"}),
            user("2026-12-11T01:00:01.000Z", "This session is being continued", isCompactSummary=True),
            user("2026-12-11T01:00:02.000Z", "<task-notification>끝났다", origin={"kind": "task-notification"}),
            user("2026-12-11T01:00:03.000Z", "다른 agent 가 보낸 말", origin={"kind": "peer"}),
        )
        out = self.users()
        self.assertIn("## cccccccc 2026-12-11 10:00 (1 user turns)", out)
        self.assertIn("cccccccc | 사람이 친 말", out)

    def test_slash_command_is_shown_as_its_name_and_arguments(self):
        command = "<command-name>/retro</command-name><command-args>왜 불어났나</command-args>"
        self.write(LATER_SESSION, user("2026-12-11T01:00:00.000Z", command))
        self.assertIn("cccccccc | /retro 왜 불어났나", self.users())

    def test_skills_lists_what_the_agent_opened_and_the_commands_the_user_typed(self):
        self.write(
            LATER_SESSION,
            user("2026-12-11T01:00:00.000Z", "<command-name>/retro</command-name><command-args>왜 불어났나</command-args>"),
            skill_call("2026-12-11T01:00:05.000Z", "retrace"),
        )
        done = turns("skills", str(self.logs))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("# skills 1 opened by agent, 1 commands typed by user", done.stdout)
        self.assertIn("[12-11 10:00] cccccccc | user | /retro", done.stdout)
        self.assertIn("[12-11 10:00] cccccccc | agent | retrace", done.stdout)

    def test_skills_after_leaves_out_earlier_openings(self):
        self.write(
            LATER_SESSION,
            skill_call("2026-12-11T01:00:05.000Z", "retrace"),
            skill_call("2026-12-11T03:00:00.000Z", "map"),
        )
        done = turns("skills", str(self.logs), "--after", "2026-12-11 11:00:00")
        self.assertIn("| agent | map", done.stdout)
        self.assertNotIn("retrace", done.stdout)

    def trace_with_rows(self, *rows):
        trace = self.logs / "trace.md"
        table = "## 궤적 표\n\n| # | 시각 | session | 전 → 후 | 꺼낸 사람 | 계기 | 근거 |\n|---|---|---|---|---|---|---|\n"
        trace.write_text('"표 밖의 따옴표"\n\n' + table + "\n".join(rows) + '\n\n## 읽은 범위\n\n| 1 | "다른 절의 따옴표" |\n', encoding="utf-8")
        return str(trace)

    def test_quotes_finds_every_quoted_user_word_of_the_trace_table_in_the_logs(self):
        trace = self.trace_with_rows('| 1 | 12-10 16:47 | aaaaaaaa | 가 → 나 | 사용자 | 본 것 | "방향을 바꾼다" |')
        done = turns("quotes", trace, str(self.logs))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("# quotes 1 in the trace table", done.stdout)
        self.assertIn("log 에 없는 따옴표: 0", done.stdout)

    def test_quotes_names_the_row_whose_quote_no_user_turn_contains(self):
        trace = self.trace_with_rows(
            '| 1 | 12-10 16:47 | aaaaaaaa | 가 → 나 | 사용자 | 본 것 | "방향을 바꾼다" |',
            '| 2 | 12-10 16:50 | aaaaaaaa | 나 → 다 | 사용자 | 본 것 | "하지 않은 말" |',
        )
        out = turns("quotes", trace, str(self.logs)).stdout
        self.assertIn('row 2: "하지 않은 말"', out)
        self.assertIn("log 에 없는 따옴표: 1", out)

    def test_quotes_reads_an_elided_quote_and_a_line_break_as_the_users_script_prints_them(self):
        self.write(LATER_SESSION, user("2026-12-11T01:00:00.000Z", "첫 줄이고\n가운데는 길고\n끝 줄이다"))
        trace = self.trace_with_rows(
            '| 1 | 12-11 10:00 | cccccccc | 가 → 나 | 사용자 | 본 것 | "첫 줄이고 / 가운데는", "첫 줄이고 … 끝 줄이다" |'
        )
        self.assertIn("log 에 없는 따옴표: 0", turns("quotes", trace, str(self.logs)).stdout)

    def test_quotes_does_not_take_the_agents_words_for_the_users(self):
        trace = self.trace_with_rows('| 1 | 12-10 14:00 | aaaaaaaa | 가 → 나 | agent | 본 것 | "첫 답" |')
        self.assertIn("log 에 없는 따옴표: 1", turns("quotes", trace, str(self.logs)).stdout)

    def test_the_mark_left_when_the_user_cut_an_answer_short_is_not_a_user_turn(self):
        self.write(LATER_SESSION, user("2026-12-11T01:00:00.000Z", "[Request interrupted by user]"))
        self.assertIn("# read nothing", turns("users", str(self.logs), "--after", "2026-12-11 09:59:00").stdout)

    def test_users_answers_shows_the_end_of_the_answer_each_user_turn_followed(self):
        self.write(
            LATER_SESSION,
            user("2026-12-11T01:00:00.000Z", "처음 꺼낸 말"),
            assistant("2026-12-11T01:01:00.000Z", "길게 쓴 답의 끝은 둘을 묶기를 권한다"),
            user("2026-12-11T01:02:00.000Z", "묶지 않는다"),
        )
        lines = turns("users", str(self.logs), "--after", "2026-12-11 09:59:00", "--answers", "7").stdout.splitlines()
        first, second = lines.index("[12-11 10:00] cccccccc | 처음 꺼낸 말"), lines.index("[12-11 10:02] cccccccc | 묶지 않는다")
        none_yet = "    skill before: (none in this session)"
        self.assertEqual(lines[first - 3 : first], ["", none_yet, "    agent before: (none in this session)"])
        self.assertEqual(lines[second - 3 : second], ["", none_yet, "    agent before: 묶기를 권한다"])

    def test_users_answers_shows_the_skill_loaded_last_before_each_user_turn_and_who_opened_it(self):
        self.write(
            LATER_SESSION,
            user("2026-12-11T01:00:00.000Z", "<command-name>/dig</command-name><command-args>조사해 줘</command-args>"),
            skill_loaded("2026-12-11T01:00:01.000Z", "dig"),
            assistant("2026-12-11T01:01:00.000Z", "조사한 답"),
            user("2026-12-11T01:02:00.000Z", "더 깊게"),
            skill_call("2026-12-11T01:03:00.000Z", "chart"),
            skill_loaded("2026-12-11T01:03:01.000Z", "chart"),
            assistant("2026-12-11T01:04:00.000Z", "지도를 세웠다"),
            user("2026-12-11T01:05:00.000Z", "범위가 넓다"),
        )
        lines = turns("users", str(self.logs), "--after", "2026-12-11 09:59:00", "--answers", "9").stdout.splitlines()
        typed = lines.index("[12-11 10:00] cccccccc | /dig 조사해 줘")
        deeper, wide = lines.index("[12-11 10:02] cccccccc | 더 깊게"), lines.index("[12-11 10:05] cccccccc | 범위가 넓다")
        self.assertEqual(lines[typed - 2], "    skill before: (none in this session)")
        self.assertEqual(lines[deeper - 2], "    skill before: dig (user opened 12-11 10:00)")
        self.assertEqual(lines[wide - 2], "    skill before: chart (agent opened 12-11 10:03)")

    def hook_input(self, prompt, session=LATER_SESSION):
        transcript = self.logs / f"{session}.jsonl"
        return json.dumps(
            {"prompt": prompt, "session_id": session, "cwd": "/work/project", "transcript_path": str(transcript)}
        )

    def recorded(self, home):
        record_file = Path(home) / "said.jsonl"
        if not record_file.exists():
            return []
        return [json.loads(line) for line in record_file.read_text(encoding="utf-8").splitlines()]

    def test_record_keeps_what_the_user_said_with_the_answer_it_followed(self):
        home = self.logs / "home"
        self.write(LATER_SESSION, assistant("2026-12-11T01:00:00.000Z", "둘을 하나로 묶기를 권한다"))
        done = turns("record", home=home, stdin=self.hook_input("직접 부른 적 없다고 합치는 건 아니야"))
        self.assertEqual(done.returncode, 0, done.stderr)
        (entry,) = self.recorded(home)
        self.assertEqual(entry["said"], "직접 부른 적 없다고 합치는 건 아니야")
        self.assertEqual(entry["before"], "둘을 하나로 묶기를 권한다")
        self.assertEqual(entry["session"], LATER_SESSION)
        self.assertEqual(entry["cwd"], "/work/project")
        self.assertEqual(entry["log_folder"], self.logs.name)

    def test_record_leaves_out_a_command_typed_without_words(self):
        home = self.logs / "home"
        turns("record", home=home, stdin=self.hook_input("/model"))
        turns("record", home=home, stdin=self.hook_input("/retro 왜 불어났나"))
        self.assertEqual([entry["said"] for entry in self.recorded(home)], ["/retro 왜 불어났나"])

    def test_record_leaves_out_what_the_harness_sent_in_the_users_place(self):
        home = self.logs / "home"
        turns("record", home=home, stdin=self.hook_input("<task-notification> <task-id>a1</task-id>"))
        turns("record", home=home, stdin=self.hook_input("Another Claude session sent a message: <agent-message>"))
        turns("record", home=home, stdin=self.hook_input("[Request interrupted by user]"))
        turns("record", home=home, stdin=self.hook_input("[SYSTEM NOTIFICATION - NOT USER INPUT] background task"))
        self.assertEqual(self.recorded(home), [])

    def test_record_keeps_the_utc_offset_of_the_moment(self):
        home = self.logs / "home"
        turns("record", home=home, stdin=self.hook_input("시간대가 바뀌어도 같은 때다"))
        (entry,) = self.recorded(home)
        self.assertIsNotNone(datetime.fromisoformat(entry["time"]).utcoffset())

    def test_record_never_stops_the_prompt_when_its_input_is_broken(self):
        done = turns("record", home=self.logs / "home", stdin="not json")
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stdout, "")
        self.assertIn("retrace record skipped", done.stderr)

    def test_users_reads_a_recorded_session_only_when_its_log_is_gone(self):
        home = self.logs / "home"
        self.write(LATER_SESSION, assistant("2026-12-11T01:00:00.000Z", "권고"))
        turns("record", home=home, stdin=self.hook_input("log 가 남은 session 의 말"))
        turns("record", home=home, stdin=self.hook_input("log 가 지워진 session 의 말", session="dddddddd-0000-0000-0000-000000000004"))
        out = turns("users", str(self.logs), home=home).stdout
        self.assertIn("dddddddd | log 가 지워진 session 의 말", out)
        self.assertNotIn("log 가 남은 session 의 말", out)

    def test_users_passes_over_a_recorded_line_it_cannot_place_in_time(self):
        home = self.logs / "home"
        gone = "dddddddd-0000-0000-0000-000000000004"
        turns("record", home=home, stdin=self.hook_input("때가 적힌 말", session=gone))
        with open(Path(home) / "said.jsonl", "a", encoding="utf-8") as record_file:
            for broken in ({"said": "때가 없는 말"}, {"time": "어제", "said": "때를 읽을 수 없는 말"}, {"time": "2026-12-11 10:00:00"}):
                record_file.write(json.dumps({"session": gone, "log_folder": self.logs.name, **broken}, ensure_ascii=False) + "\n")
            record_file.write('["항목이 없는 줄"]\n"글자뿐인 줄"\n')
        done = turns("users", str(self.logs), home=home)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("때가 적힌 말", done.stdout)
        self.assertNotIn("때가 없는 말", done.stdout)
        self.assertNotIn("때를 읽을 수 없는 말", done.stdout)

    def test_users_lists_what_the_user_sent_while_the_agent_worked(self):
        self.write(
            LATER_SESSION,
            assistant("2026-12-11T01:00:00.000Z", "문장을 적어 넣었다"),
            sent_while_the_agent_worked("2026-12-11T01:00:30.000Z", "적어 넣으라는 말이 아니었어"),
            sent_while_the_agent_worked("2026-12-11T01:00:40.000Z", "<task-notification> done", kind="task-notification"),
        )
        out = turns("users", str(self.logs), "--answers", "50").stdout
        self.assertIn("cccccccc | 적어 넣으라는 말이 아니었어", out)
        self.assertIn("agent before: 문장을 적어 넣었다", out)
        self.assertNotIn("task-notification", out)

    def test_around_shows_the_turns_next_to_the_matching_user_turn(self):
        done = turns("around", str(self.logs), "aaaaaaaa", "방향을")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("--- A [12-10 14:00 KST] aaaaaaaa\n첫 답", done.stdout)
        self.assertIn("--- U [12-10 16:47 KST] aaaaaaaa\n방향을 바꾼다", done.stdout)


if __name__ == "__main__":
    unittest.main()
