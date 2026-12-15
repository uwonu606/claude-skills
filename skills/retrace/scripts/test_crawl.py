import json
import os
import plistlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
NINE_HOURS_AHEAD_OF_UTC = "KST-9"
PROJECT = "-work-project"
SESSION = "aaaaaaaa-0000-0000-0000-000000000001"
FORKED_SESSION = "bbbbbbbb-0000-0000-0000-000000000002"


def user(uuid, timestamp, text, **extra):
    return {"type": "user", "uuid": uuid, "timestamp": timestamp, "message": {"content": text}, **extra}


def assistant(uuid, timestamp, text):
    return {"type": "assistant", "uuid": uuid, "timestamp": timestamp, "message": {"content": [{"type": "text", "text": text}]}}


def skill_call(uuid, timestamp, skill):
    opened = {"type": "tool_use", "name": "Skill", "input": {"skill": skill}}
    return {"type": "assistant", "uuid": uuid, "timestamp": timestamp, "message": {"content": [opened]}}


def skill_loaded(uuid, timestamp, skill):
    return user(uuid, timestamp, f"Base directory for this skill: /somewhere/skills/{skill}\n\n# {skill}", isMeta=True)


FIRST_WORD = user("u1", "2026-12-10T05:00:00.000Z", "첫 요청")
FIRST_ANSWER = assistant("a1", "2026-12-10T05:00:10.000Z", "묶기를 권한다")
SECOND_WORD = user("u2", "2026-12-10T05:01:00.000Z", "묶지 않는다")


class CrawlTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.logs = Path(self.temp.name) / "projects"
        self.home = Path(self.temp.name) / "notes"
        (self.logs / PROJECT).mkdir(parents=True)

    def tearDown(self):
        self.temp.cleanup()

    def log(self, session):
        return self.logs / PROJECT / f"{session}.jsonl"

    def write(self, session, *records):
        with open(self.log(session), "a", encoding="utf-8") as log:
            for record in records:
                log.write(json.dumps(record, ensure_ascii=False) + "\n")

    def run_script(self, script, *args):
        return subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPTS / script), *args],
            env={**os.environ, "TZ": NINE_HOURS_AHEAD_OF_UTC, "RETRACE_HOME": str(self.home)},
            capture_output=True,
            text=True,
        )

    def crawl(self, command="crawl"):
        done = self.run_script("crawl.py", command, "--logs", str(self.logs), "--home", str(self.home))
        self.assertEqual(done.stderr, "")
        return done

    def stored(self, session=SESSION):
        path = self.home / "turns" / PROJECT / f"{session}.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []

    def said_and_answered(self, session=SESSION):
        return [(entry["role"], entry["text"]) for entry in self.stored(session) if "kept_in" not in entry]

    def kept_in_another_store(self, session):
        return [(entry["uuid"], entry["kept_in"]) for entry in self.stored(session) if "kept_in" in entry]

    def turns_script(self, *args):
        done = self.run_script("turns.py", *args)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def ledger(self):
        return json.loads((self.home / "crawl.json").read_text(encoding="utf-8"))

    def test_crawl_stores_what_the_user_said_and_what_the_agent_answered(self):
        self.write(SESSION, FIRST_WORD, FIRST_ANSWER)
        self.assertEqual(self.crawl().stdout, "logs 1 · read 1 · new turns 2\n")
        self.assertEqual(self.said_and_answered(), [("U", "첫 요청"), ("A", "묶기를 권한다")])

    def test_a_second_crawl_stores_only_what_the_log_gained(self):
        self.write(SESSION, FIRST_WORD, FIRST_ANSWER)
        self.crawl()
        self.assertEqual(self.crawl().stdout, "logs 1 · read 0 · new turns 0\n")
        self.write(SESSION, SECOND_WORD)
        self.assertEqual(self.crawl().stdout, "logs 1 · read 1 · new turns 1\n")
        self.assertEqual(self.said_and_answered(), [("U", "첫 요청"), ("A", "묶기를 권한다"), ("U", "묶지 않는다")])

    def test_the_ledger_says_how_far_each_log_was_read_and_when_each_crawl_ran(self):
        self.write(SESSION, FIRST_WORD, FIRST_ANSWER)
        self.crawl()
        counted = self.ledger()["logs"][f"{PROJECT}/{SESSION}.jsonl"]
        self.assertEqual(counted["offset"], self.log(SESSION).stat().st_size)
        self.assertEqual((counted["turns"], counted["through"]), (2, "2026-12-10T05:00:10.000Z"))
        self.assertEqual(len(self.ledger()["runs"]), 1)

    def test_a_line_the_harness_is_still_writing_waits_for_the_next_crawl(self):
        self.write(SESSION, FIRST_WORD)
        whole_line = json.dumps(FIRST_ANSWER, ensure_ascii=False) + "\n"
        with open(self.log(SESSION), "a", encoding="utf-8") as log:
            log.write(whole_line[:40])
        self.crawl()
        self.assertEqual(self.said_and_answered(), [("U", "첫 요청")])
        with open(self.log(SESSION), "a", encoding="utf-8") as log:
            log.write(whole_line[40:])
        self.crawl()
        self.assertEqual(self.said_and_answered(), [("U", "첫 요청"), ("A", "묶기를 권한다")])

    def test_turns_a_session_inherited_from_another_are_stored_once(self):
        self.write(SESSION, FIRST_WORD, FIRST_ANSWER)
        self.write(FORKED_SESSION, FIRST_WORD, FIRST_ANSWER, SECOND_WORD)
        self.crawl()
        self.assertEqual(self.said_and_answered(FORKED_SESSION), [("U", "묶지 않는다")])
        self.assertEqual(self.kept_in_another_store(FORKED_SESSION), [("u1", f"{PROJECT}/{SESSION}.jsonl"), ("a1", f"{PROJECT}/{SESSION}.jsonl")])
        self.assertEqual(self.crawl("compare").stdout, "stored turns 3 · logs gone 0 · in a log but not stored 0 · stored twice 0\n")

    def test_what_the_store_gives_back_for_gone_logs_is_what_the_logs_gave(self):
        self.write(
            SESSION,
            user("u1", "2026-12-11T01:00:00.000Z", "<command-name>/dig</command-name><command-args>조사해 줘</command-args>"),
            skill_loaded("s1", "2026-12-11T01:00:01.000Z", "dig"),
            assistant("a1", "2026-12-11T01:01:00.000Z", "조사한 답"),
        )
        self.write(
            FORKED_SESSION,
            user("u1", "2026-12-11T01:00:00.000Z", "<command-name>/dig</command-name><command-args>조사해 줘</command-args>"),
            skill_loaded("s1", "2026-12-11T01:00:01.000Z", "dig"),
            assistant("a1", "2026-12-11T01:01:00.000Z", "조사한 답"),
            skill_call("o1", "2026-12-11T01:02:00.000Z", "chart"),
            user("u2", "2026-12-11T01:03:00.000Z", "물려받은 답에 이어 한 말"),
        )
        self.crawl()
        folder = str(self.logs / PROJECT)
        from_logs = (self.turns_script("users", folder, "--answers", "50"), self.turns_script("skills", folder))
        self.assertIn("    agent before: 조사한 답\n[12-11 10:03] bbbbbbbb | 물려받은 답에 이어 한 말", from_logs[0])
        self.log(SESSION).unlink()
        self.log(FORKED_SESSION).unlink()
        self.assertEqual((self.turns_script("users", folder, "--answers", "50"), self.turns_script("skills", folder)), from_logs)

    def test_a_stored_line_that_cannot_be_read_is_passed_over(self):
        self.write(SESSION, FIRST_WORD, FIRST_ANSWER, SECOND_WORD)
        self.crawl()
        self.log(SESSION).unlink()
        with open(self.home / "turns" / PROJECT / f"{SESSION}.jsonl", "a", encoding="utf-8") as store:
            for broken in (
                {"uuid": "x1", "role": "U", "text": "때가 없는 말"},
                {"at": "어제", "uuid": "x2", "role": "U", "text": "때를 읽을 수 없는 말"},
                {"at": "2026-12-10T06:00:00.000Z", "uuid": "x3", "role": "U"},
                {"at": "2026-12-10T06:00:00.000Z", "uuid": "x4", "role": "S", "text": "여는 쪽이 없는 skill"},
                {"at": "2026-12-10T06:00:00.000Z", "uuid": "x5", "kept_in": f"{PROJECT}/없는 보관 파일.jsonl"},
            ):
                store.write(json.dumps(broken, ensure_ascii=False) + "\n")
            store.write('["항목이 없는 줄"]\n"글자뿐인 줄"\n{"at": "2026-12-10T06:00:00.000Z", "uu\n')
        folder = str(self.logs / PROJECT)
        users = self.turns_script("users", folder, "--answers", "50")
        self.assertIn("    agent before: 묶기를 권한다\n[12-10 14:01] aaaaaaaa | 묶지 않는다", users)
        self.assertIn("(2 user turns)", users)
        self.turns_script("skills", folder)

    def test_a_command_typed_before_one_crawl_still_names_who_opened_the_skill_loaded_after_it(self):
        self.write(SESSION, user("u1", "2026-12-11T01:00:00.000Z", "<command-name>/dig</command-name><command-args>조사해 줘</command-args>"))
        self.crawl()
        self.write(SESSION, skill_loaded("s1", "2026-12-11T01:00:01.000Z", "dig"))
        self.crawl()
        self.assertEqual([entry["opener"] for entry in self.stored() if entry["role"] == "S"], ["user"])

    def test_status_says_how_far_each_log_folder_was_read_even_after_the_ledger_was_lost(self):
        self.assertEqual(self.crawl("status").stdout, "never crawled\n")
        self.write(SESSION, FIRST_WORD, FIRST_ANSWER)
        self.crawl()
        (self.home / "crawl.json").unlink()
        self.write(SESSION, SECOND_WORD)
        self.assertEqual(self.crawl().stdout, "logs 1 · read 1 · new turns 1\n")
        status = self.crawl("status").stdout.splitlines()
        self.assertEqual(status[0], f"{PROJECT}: sessions 1 · turns 3 · through 2026-12-10 14:01:00")
        self.assertRegex(status[1], r"^run .+: read 1 of 1 logs · new turns 1$")

    def test_a_record_the_log_repeats_is_stored_once(self):
        self.write(SESSION, FIRST_WORD, FIRST_WORD)
        self.crawl()
        self.assertEqual(self.said_and_answered(), [("U", "첫 요청")])

    def test_a_line_half_stored_by_a_crawl_that_died_is_cut_off_before_the_next_one_stores(self):
        self.write(SESSION, FIRST_WORD)
        self.crawl()
        self.write(SESSION, FIRST_ANSWER)
        with open(self.home / "turns" / PROJECT / f"{SESSION}.jsonl", "a", encoding="utf-8") as store:
            store.write('{"at": "2026-12-10T05:00:10.000Z", "uuid": "a1", "role": "A", "te')
        self.crawl()
        self.assertEqual(self.said_and_answered(), [("U", "첫 요청"), ("A", "묶기를 권한다")])

    def test_a_line_half_stored_by_the_first_crawl_of_a_log_is_cut_off_too(self):
        self.write(SESSION, FIRST_WORD, FIRST_ANSWER)
        stored = self.home / "turns" / PROJECT / f"{SESSION}.jsonl"
        stored.parent.mkdir(parents=True)
        stored.write_text('{"at": "2026-12-10T05:00:00.000Z", "uuid": "u1", "role": "U", "text": "첫 요청"}\n{"at": "2026-12-10T05:00:10', encoding="utf-8")
        self.crawl()
        self.assertEqual(self.said_and_answered(), [("U", "첫 요청"), ("A", "묶기를 권한다")])

    def test_a_log_written_over_from_its_start_loses_nothing_stored(self):
        self.write(SESSION, FIRST_WORD, FIRST_ANSWER)
        self.crawl()
        self.log(SESSION).write_text(json.dumps(SECOND_WORD, ensure_ascii=False) + "\n", encoding="utf-8")
        self.crawl()
        self.assertEqual(self.said_and_answered(), [("U", "첫 요청"), ("A", "묶기를 권한다"), ("U", "묶지 않는다")])

    def test_a_subagent_log_under_a_session_folder_is_not_crawled(self):
        self.write(SESSION, FIRST_WORD)
        subagents = self.logs / PROJECT / SESSION / "subagents"
        subagents.mkdir(parents=True)
        (subagents / "agent-1.jsonl").write_text(json.dumps(SECOND_WORD, ensure_ascii=False) + "\n", encoding="utf-8")
        self.assertEqual(self.crawl().stdout, "logs 1 · read 1 · new turns 1\n")

    def test_compare_counts_a_turn_of_the_log_the_store_lost(self):
        self.write(SESSION, FIRST_WORD, FIRST_ANSWER)
        self.crawl()
        stored = self.home / "turns" / PROJECT / f"{SESSION}.jsonl"
        stored.write_text(stored.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
        done = self.crawl("compare")
        self.assertEqual(done.returncode, 1)
        self.assertIn("in a log but not stored 1", done.stdout)

    def test_a_record_that_opened_one_skill_twice_is_one_opening(self):
        opened_twice = skill_call("o1", "2026-12-10T05:00:20.000Z", "chart")
        opened_twice["message"]["content"] *= 2
        self.write(SESSION, FIRST_WORD, opened_twice)
        self.crawl()
        self.assertEqual(self.crawl("compare").stdout, "stored turns 2 · logs gone 0 · in a log but not stored 0 · stored twice 0\n")

    def test_compare_counts_a_line_stored_twice_wherever_the_second_one_is(self):
        self.write(SESSION, FIRST_WORD, FIRST_ANSWER)
        self.write(FORKED_SESSION, SECOND_WORD)
        self.crawl()
        stored = self.home / "turns" / PROJECT / f"{SESSION}.jsonl"
        first, second = stored.read_text(encoding="utf-8").splitlines()
        for written_twice, where in (
            ([first, second, second], stored),
            ([first, second, first], stored),
            ([second], self.home / "turns" / PROJECT / f"{FORKED_SESSION}.jsonl"),
        ):
            kept = where.read_text(encoding="utf-8")
            where.write_text(kept if where != stored else "", encoding="utf-8")
            with open(where, "a", encoding="utf-8") as store:
                store.write("\n".join(written_twice) + "\n")
            done = self.crawl("compare")
            self.assertEqual(done.returncode, 1, where)
            self.assertIn("stored twice 1", done.stdout)
            where.write_text(kept, encoding="utf-8")

    def test_users_reads_a_session_from_the_store_only_when_its_log_is_gone(self):
        self.write(SESSION, FIRST_WORD, FIRST_ANSWER, SECOND_WORD)
        self.write(FORKED_SESSION, user("u9", "2026-12-11T01:00:00.000Z", "log 가 남은 session 의 말"))
        self.crawl()
        self.log(SESSION).unlink()
        stored = self.home / "turns" / PROJECT / f"{FORKED_SESSION}.jsonl"
        stored.write_text(stored.read_text(encoding="utf-8").replace("log 가 남은 session 의 말", "보관 파일에만 있는 낡은 말"), encoding="utf-8")
        out = self.run_script("turns.py", "users", str(self.logs / PROJECT), "--answers", "50").stdout
        self.assertIn("    agent before: 묶기를 권한다\n[12-10 14:01] aaaaaaaa | 묶지 않는다", out)
        self.assertEqual(out.count("log 가 남은 session 의 말"), 1)
        self.assertNotIn("보관 파일에만 있는 낡은 말", out)

    def test_skills_of_a_session_whose_log_is_gone_come_from_the_store(self):
        self.write(
            SESSION,
            user("u1", "2026-12-11T01:00:00.000Z", "<command-name>/dig</command-name><command-args>조사해 줘</command-args>"),
            skill_loaded("s1", "2026-12-11T01:00:01.000Z", "dig"),
            assistant("a1", "2026-12-11T01:01:00.000Z", "조사한 답"),
            skill_call("o1", "2026-12-11T01:02:00.000Z", "chart"),
            user("u2", "2026-12-11T01:03:00.000Z", "더 깊게"),
        )
        self.crawl()
        self.log(SESSION).unlink()
        users = self.run_script("turns.py", "users", str(self.logs / PROJECT), "--answers", "9").stdout
        self.assertIn("    skill before: dig (user opened 12-11 10:00)", users)
        skills = self.run_script("turns.py", "skills", str(self.logs / PROJECT)).stdout.splitlines()
        self.assertEqual(skills[1:], ["[12-11 10:00] aaaaaaaa | user | /dig", "[12-11 10:02] aaaaaaaa | agent | chart"])

    def test_schedule_prints_a_launchd_job_that_crawls_these_logs_into_this_home_every_hour(self):
        job = plistlib.loads(self.crawl("schedule").stdout.encode("utf-8"))
        self.assertEqual(job["ProgramArguments"][2:], [str(SCRIPTS / "crawl.py"), "crawl", "--logs", str(self.logs), "--home", str(self.home)])
        self.assertEqual(job["StartInterval"], 3600)
        self.assertTrue(job["RunAtLoad"])
        self.assertEqual(job["StandardErrorPath"], str(self.home / "crawl.err"))


if __name__ == "__main__":
    unittest.main()
