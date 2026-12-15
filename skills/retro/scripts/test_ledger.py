import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
RETRO = "2026-12-15"

TRACE = """# 궤적: 시험

**요청 범위**: /work · 모두 · 처음부터

## 궤적 표

| # | 시각 | session | 전 → 후 | 종류 | 계기 | 열린 skill | 근거 |
|---|---|---|---|---|---|---|---|
| 1 | 12-10 14:05 | aaaaaaaa | 둘을 묶으려 함 → 묶지 않는다 | 바로잡음 | 앞 답이 묶기를 권했다 | chart, agent, 12-10 14:01 | "묶지 않는다" |
| 2 | 12-11 10:02 | cccccccc | 범위를 넓게 잡음 → 좁힌다 | 설명 | 앞 답이 범위를 넓게 적었다 | 없음 | "범위가 넓다" |
| 3 | 12-11 10:30 | cccccccc | 없음 → 조사를 청한다 | 요청 | 새 일 | 없음 | "조사해 줘" |

## 받은 말

| 시각 | session | 받은 말 | 받은 구절 |
|---|---|---|---|
| 12-11 10:04 | cccccccc | "권하는 대로 진행해" | 앞 답이 좁힌 범위로 가자고 권했다 |
| 12-11 10:40 | cccccccc | "다음" | 앞 답이 다음 걸음을 알리고 멈췄다 |
"""

ROW_ADDED_LATER = '| 4 | 12-31 23:50 | dddddddd | 길게 씀 → 줄인다 | 바로잡음 | 답이 길었다 | 없음 | "짧게" |\n'
ROW_ADDED_AFTER_THE_NEW_YEAR = '| 5 | 01-01 00:10 | dddddddd | 표로 씀 → 글로 쓴다 | 설명 | 표가 넓었다 | 없음 | "표 말고 글로" |\n'


def proposal(**changed):
    return {
        "kind": "고친다", "title": "묶을지를 묻는다", "existing": "잘못 돎: chart 가 묻지 않고 묶었다", "place": "skill 의 글",
        "where": "/work/skills/chart/SKILL.md (줄 12)", "now": "묶는다", "change": "묶기 전에 묻는다", "why": "사용자가 묶지 않는다고 했다",
        "check": "다음 궤적에서 묶지 말라는 말을 센다", "gain": "말이 준다", "cost": "물음이 는다",
        "evidence_rows": [1], "evidence_accepted": [], "recommend": "받음", "recommend_reason": "글이 틀렸다", **changed,
    }


def draft(**changed):
    return {
        "summary": "개입 셋과 받은 말 둘을 읽고 안건 하나를 냈다.",
        "proposals": [proposal()],
        "settled": [], "not_automatable": [{"rows": [2], "why": "이번 일의 범위다"}], "once": [], "unknown": [],
        "waits_kept": [{"accepted": ["A1", "A2"], "what": "다음 걸음을 기다렸다", "why_keep": "읽는 속도는 사용자가 정한다"}],
        "answers": [], "scores": [], "scope": {"read": ["궤적 파일"], "not_read": ["agent 답 전부"]}, **changed,
    }


class LedgerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.trace = self.folder / "trace-2026-12-15.md"
        self.trace.write_text(TRACE, encoding="utf-8")
        self.ledger = self.folder / "ledger.json"
        self.draft = self.folder / f"{RETRO}.json"
        self.brief_file = self.folder / "memo" / "brief.md"

    def tearDown(self):
        self.temp.cleanup()

    def run_ledger(self, *args):
        done = subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / "ledger.py"), *map(str, args)], capture_output=True, text=True)
        self.assertEqual(done.stderr, "")
        return done

    def brief(self, *more):
        return self.run_ledger("brief", self.ledger, self.trace, self.brief_file, *more).stdout

    def write_draft(self, **changed):
        self.draft.write_text(json.dumps(draft(**changed), ensure_ascii=False), encoding="utf-8")

    def check(self, **changed):
        self.write_draft(**changed)
        return self.run_ledger("check", self.ledger, self.trace, self.draft)

    def close(self, retro=RETRO, **changed):
        self.draft = self.folder / f"{retro}.json"
        self.write_draft(**changed)
        return self.run_ledger("close", self.ledger, self.trace, self.draft)

    def add_to_the_trace(self, row):
        self.trace.write_text(TRACE.replace("\n## 받은 말", row + "\n## 받은 말"), encoding="utf-8")

    def book(self):
        return json.loads(self.ledger.read_text(encoding="utf-8"))

    def test_without_a_ledger_the_whole_trace_is_new(self):
        self.assertEqual(self.brief(), "새 개입 3 · 새 받은 말 2 · 채점할 안건 0 · 답 없던 안건 0 · 사용자의 물음 0\n")
        written = self.brief_file.read_text(encoding="utf-8")
        self.assertIn("| 1 | 12-10 14:05 | aaaaaaaa |", written)
        self.assertIn("| A2 | 12-11 10:40 | cccccccc |", written)

    def test_the_brief_carries_what_the_user_asked(self):
        self.assertIn("사용자의 물음 1", self.brief("--asked", "왜 불어났나"))
        self.assertIn("- 왜 불어났나", self.brief_file.read_text(encoding="utf-8"))

    def test_a_draft_that_sorts_every_correction_and_groups_every_accepted_word_passes(self):
        self.assertEqual(self.check().stdout, "ok\n")

    def test_a_correction_left_out_of_every_group_is_named(self):
        done = self.check(not_automatable=[])
        self.assertEqual(done.returncode, 1)
        self.assertEqual(done.stdout, "행 2(설명) 이 어느 묶음에도 없다\n")

    def test_a_request_asked_once_need_not_be_sorted(self):
        self.assertNotIn("행 3", self.check().stdout)

    def test_an_accepted_word_left_out_of_every_group_is_named(self):
        done = self.check(waits_kept=[{"accepted": ["A1"], "what": "기다렸다", "why_keep": "속도"}])
        self.assertEqual(done.stdout, "받은 말 A2 이 어느 묶음에도 없다\n")

    def test_a_proposal_must_say_where_and_how_and_point_at_what_it_rests_on(self):
        out = self.check(proposals=[proposal(where="", place="어딘가", evidence_rows=[], recommend="할까")], settled=[{"rows": [1], "what": "묶기", "where": "commit"}]).stdout
        self.assertIn("안건 1: `where` 가 비었다", out)
        self.assertIn("안건 1: `place` 가 hook 과 script · skill 의 글 · CLAUDE.md · 기억 파일 가운데 하나가 아니다", out)
        self.assertIn("안건 1: `recommend` 가 받음 · 버림 · 미룸 가운데 하나가 아니다", out)
        self.assertIn("안건 1: 근거가 된 개입, 받은 말, 실수 줄이 없다", out)

    def test_proposals_come_in_the_order_they_are_advised(self):
        later_first = [proposal(recommend="미룸"), proposal(title="둘째", evidence_rows=[2])]
        self.assertIn("안건의 차례가 받음 · 버림 · 미룸 으로 권한 차례가 아니다", self.check(proposals=later_first).stdout)

    def test_a_row_the_trace_does_not_have_is_refused(self):
        self.assertIn("안건 1: 행 9 는 궤적 표에 없다", self.check(proposals=[proposal(evidence_rows=[1, 9])]).stdout)

    def test_a_mistake_seen_once_is_not_a_proposal(self):
        once = proposal(evidence_rows=[], evidence_mistakes=["2026-12-14 실수: 경로를 틀렸다"])
        self.assertIn("안건 1: 실수 줄 하나만으로 낸 안건이다", self.check(proposals=[once], settled=[{"rows": [1], "what": "묶기", "where": "commit"}]).stdout)
        twice = proposal(evidence_rows=[], evidence_mistakes=["2026-12-14 실수: 경로를 틀렸다", "2026-12-15 실수: 경로를 또 틀렸다"])
        self.assertEqual(self.check(proposals=[twice], settled=[{"rows": [1], "what": "묶기", "where": "commit"}]).stdout, "ok\n")

    def test_every_question_the_user_asked_needs_an_answer_that_points_somewhere(self):
        self.brief("--asked", "왜 불어났나")
        self.assertEqual(self.check().stdout, "사용자의 물음에 답이 없다: 왜 불어났나\n")
        pointing_nowhere = [{"asked": "왜 불어났나", "from": "사용자의 물음", "answer": "범위가 넓었다"}]
        self.assertEqual(self.check(answers=pointing_nowhere).stdout, "answers 1: 가리킨 행도 그 밖의 근거도 없다\n")
        answered = [{**pointing_nowhere[0], "evidence_rows": [2]}]
        self.assertEqual(self.check(answers=answered).stdout, "ok\n")
        self.close(answers=answered)
        self.assertEqual(self.book()["runs"][0]["asked"], ["왜 불어났나"])
        self.assertEqual(self.check().stdout, "ok\n")

    def test_close_puts_the_proposals_in_the_ledger_and_leaves_nothing_new(self):
        self.assertEqual(self.close().stdout, "ok: 안건 1개를 장부에 넣었고, 개입 3개와 받은 말 2개를 읽은 것으로 적었다\n")
        (item,) = self.book()["items"]
        self.assertEqual((item["id"], item["status"], item["title"]), (f"{RETRO}-1", "답 없음", "묶을지를 묻는다"))
        self.assertIn("새 개입 0 · 새 받은 말 0 · 채점할 안건 0 · 답 없던 안건 1", self.brief())

    def test_close_refuses_a_draft_that_does_not_pass_and_writes_nothing(self):
        done = self.close(not_automatable=[])
        self.assertEqual(done.returncode, 1)
        self.assertFalse(self.ledger.exists())
        self.assertIn("새 개입 3", self.brief())

    def test_close_refuses_a_name_the_ledger_already_has(self):
        self.close()
        done = self.close()
        self.assertEqual(done.returncode, 1)
        self.assertIn("이미 2026-12-15 회고가 있다", done.stdout)

    def test_only_what_the_trace_gained_after_the_last_retro_is_new_even_across_the_new_year(self):
        self.close()
        self.add_to_the_trace(ROW_ADDED_LATER + ROW_ADDED_AFTER_THE_NEW_YEAR)
        self.assertIn("새 개입 2 · 새 받은 말 0", self.brief())
        written = self.brief_file.read_text(encoding="utf-8")
        self.assertIn("| 5 | 01-01 00:10 |", written)
        self.assertNotIn("| 3 | 12-11 10:30 |", written)

    def test_a_trace_rebuilt_from_the_start_is_read_whole_and_the_brief_says_so(self):
        self.close()
        self.trace.write_text(TRACE.replace("| 3 | 12-11 10:30 |", "| 3 | 12-11 10:31 |"), encoding="utf-8")
        out = self.brief()
        self.assertIn("새 개입 3", out)
        self.assertIn("찾지 못했다", out)

    def test_decide_writes_each_choice_of_the_answer_line_and_says_what_is_left(self):
        self.close(proposals=[proposal(), proposal(title="둘째", evidence_rows=[2]), proposal(title="셋째", evidence_rows=[2])])
        done = self.run_ledger("decide", self.ledger, f"회고 {RETRO}: 안건 1 받음 · 안건 2 버림 (지금은 과하다)")
        self.assertEqual(done.stdout, f"회고 {RETRO}\n안건 1: 받음\n안건 2: 버림 (지금은 과하다)\n답이 없는 안건: 3\n")
        self.assertEqual([(item["status"], item["reason"]) for item in self.book()["items"]], [("받음", ""), ("버림", "지금은 과하다"), ("답 없음", "")])

    def test_decide_keeps_a_reason_whole_when_it_holds_parentheses_or_names_another_choice(self):
        self.close(proposals=[proposal(), proposal(title="둘째", evidence_rows=[2]), proposal(title="셋째", evidence_rows=[2])])
        done = self.run_ledger("decide", self.ledger, f"회고 {RETRO}: 안건 1 버림 (routes 말고 (가) CLAUDE.md 에 두자) · 안건 2 미룸 (안건 1 받음 뒤에 본다), 안건 3 받음")
        self.assertEqual(done.stdout, f"회고 {RETRO}\n안건 1: 버림 (routes 말고 (가) CLAUDE.md 에 두자)\n안건 2: 미룸 (안건 1 받음 뒤에 본다)\n안건 3: 받음\n답이 없는 안건: 없다\n")
        self.assertEqual([item["reason"] for item in self.book()["items"]], ["routes 말고 (가) CLAUDE.md 에 두자", "안건 1 받음 뒤에 본다", ""])

    def test_decide_writes_nothing_when_part_of_the_answer_cannot_be_read(self):
        self.close(proposals=[proposal(), proposal(title="둘째", evidence_rows=[2])])
        for answer in (
            "안건 1 버림 (routes 말고 (가 · 안건 2 받음",
            "안건 1 받음 좋아 보인다 · 안건 2 버림",
            "안건 1 버림 (이건 · 안건 2 받음 과 겹친다)",
            "먼저 말해 두면 안건 1 받음 · 안건 2 버림",
            "안건 1은 받음 · 안건 2 버림",
        ):
            done = self.run_ledger("decide", self.ledger, answer)
            self.assertEqual(done.returncode, 1, answer)
            self.assertIn("읽지 못한 글: '", done.stdout)
            self.assertEqual([item["status"] for item in self.book()["items"]], ["답 없음", "답 없음"])

    def test_decide_reads_parentheses_inside_a_reason_as_part_of_the_reason(self):
        self.close(proposals=[proposal(), proposal(title="둘째", evidence_rows=[2]), proposal(title="셋째", evidence_rows=[2])])
        self.run_ledger("decide", self.ledger, f"회고 {RETRO}: 안건 1 버림 (아쉽다 :( 그래도 버린다) · 안건 2 미룸 (다음에 가) 안을 본다) · 안건 3 받음 (좋다 :))")
        self.assertEqual([(item["status"], item["reason"]) for item in self.book()["items"]], [("버림", "아쉽다 :( 그래도 버린다"), ("미룸", "다음에 가) 안을 본다"), ("받음", "좋다 :)")])

    def test_decide_writes_nothing_when_the_answer_names_a_proposal_the_retro_lacks(self):
        self.close()
        done = self.run_ledger("decide", self.ledger, "안건 1 받음 · 안건 7 버림")
        self.assertEqual(done.returncode, 1)
        self.assertEqual(self.book()["items"][0]["status"], "답 없음")

    def test_an_answer_that_names_an_earlier_retro_is_written_to_that_retro(self):
        self.close()
        self.add_to_the_trace(ROW_ADDED_LATER)
        self.close(retro="2026-12-20", proposals=[proposal(title="길이를 줄인다", evidence_rows=[4])], not_automatable=[], waits_kept=[])
        self.run_ledger("decide", self.ledger, f"회고 {RETRO}: 안건 1 버림")
        self.assertEqual([item["status"] for item in self.book()["items"]], ["버림", "답 없음"])
        self.run_ledger("decide", self.ledger, "안건 1 받음")
        self.assertEqual([item["status"] for item in self.book()["items"]], ["버림", "받음"])

    def test_the_next_retro_must_score_what_the_user_took_and_only_that(self):
        self.close(proposals=[proposal(), proposal(title="둘째", evidence_rows=[2])])
        self.run_ledger("decide", self.ledger, "안건 1 받음 · 안건 2 미룸")
        self.add_to_the_trace(ROW_ADDED_LATER)
        self.draft = self.folder / "2026-12-20.json"
        later = dict(proposals=[], not_automatable=[], waits_kept=[], once=[{"rows": [4], "what": "길이", "revisit": "다시 나오면"}])
        self.assertEqual(self.check(**later).stdout, f"지난 안건 {RETRO}-1 의 채점이 없다\n")
        scored = [{"id": f"{RETRO}-1", "verdict": "들었다", "evidence": "행 4 에 다시 나오지 않았다"}]
        self.assertEqual(self.check(scores=scored, **later).stdout, "ok\n")
        self.assertIn("가운데 하나가 아니다", self.check(scores=[{**scored[0], "verdict": "좋다"}], **later).stdout)
        self.close(retro="2026-12-20", scores=scored, **later)
        self.assertEqual(self.book()["items"][0]["verdicts"], [{"retro": "2026-12-20", "verdict": "들었다", "evidence": "행 4 에 다시 나오지 않았다"}])


if __name__ == "__main__":
    unittest.main()
