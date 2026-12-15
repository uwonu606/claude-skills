import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
from test_ledger import RETRO, TRACE, draft, proposal


class PageTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        self.trace = self.folder / "trace-2026-12-15.md"
        self.trace.write_text(TRACE, encoding="utf-8")
        self.ledger = self.folder / "ledger.json"
        self.retro = self.folder / f"{RETRO}.json"

    def tearDown(self):
        self.temp.cleanup()

    def run_script(self, script, *args):
        done = subprocess.run([sys.executable, "-I", "-B", str(SCRIPTS / script), *map(str, args)], capture_output=True, text=True)
        self.assertEqual(done.stderr, "")
        return done

    def page(self, **changed):
        self.retro.write_text(json.dumps(draft(**changed), ensure_ascii=False), encoding="utf-8")
        if not self.ledger.exists():
            self.run_script("ledger.py", "close", self.ledger, self.trace, self.retro)
        done = self.run_script("page.py", self.retro, self.trace, self.ledger)
        self.assertEqual(done.stdout.strip(), str(self.retro.with_suffix(".html")))
        return self.retro.with_suffix(".html").read_text(encoding="utf-8")

    def test_a_proposal_is_a_card_with_what_changes_and_three_choices(self):
        page = self.page()
        self.assertIn('id="proposal-1" data-name="안건 1" data-kind="고친다"', page)
        self.assertIn("<b>지금</b>묶는다", page)
        self.assertIn("<b>바꾼 뒤</b>묶기 전에 묻는다", page)
        for choice in ("받음", "버림", "미룸"):
            self.assertIn(f'name="choice-1" value="{choice}"', page)

    def test_the_evidence_of_a_proposal_links_to_its_place_in_the_trace_report(self):
        page = self.page(proposals=[proposal(evidence_accepted=["A1"])], waits_kept=[{"accepted": ["A2"], "what": "기다렸다", "why_keep": "속도"}])
        self.assertIn('href="trace-2026-12-15.html#row-1"', page)
        self.assertIn('href="trace-2026-12-15.html#accepted-1"', page)

    def test_a_mistake_line_a_proposal_rests_on_is_shown_with_it(self):
        self.assertIn("경로를 틀렸다", self.page(proposals=[proposal(evidence_mistakes=["2026-12-14 실수: 경로를 틀렸다"])]))

    def test_accepted_words_are_grouped_by_what_the_agent_waited_for(self):
        asks_less = proposal(kind="묻지 않게 한다", title="다음 걸음은 묻지 않는다", evidence_rows=[], evidence_accepted=["A2"])
        page = self.page(
            proposals=[proposal(), asks_less],
            waits_kept=[{"accepted": ["A1"], "what": "범위를 받기를 기다렸다", "why_keep": "범위는 사용자가 정한다"}],
        )
        asked, kept = page.index("묻지 않게 할 수 있는 기다림"), page.index("그대로 둘 기다림")
        self.assertLess(asked, page.index('<a href="#proposal-2">안건 2</a>'))
        self.assertLess(page.index('<a href="#proposal-2">안건 2</a>'), kept)
        self.assertLess(kept, page.index("범위는 사용자가 정한다"))

    def test_what_was_left_out_of_the_proposals_is_listed_with_its_reason(self):
        page = self.page(mistakes_once=["2026-12-14 실수: 한 번 틀렸다"])
        self.assertIn("사용자만 정하는 것", page)
        self.assertIn("이번 일의 범위다", page)
        self.assertIn("한 번 틀렸다", page)

    def test_an_answer_to_what_the_user_asked_shows_what_is_confirmed_and_what_is_a_guess(self):
        answered = [{"asked": "왜 불어났나", "from": "사용자의 물음", "answer": "범위가 넓었다", "confirmed": "행 2 가 그렇다", "guess": "첫 요청이 넓었다", "evidence_rows": [2]}]
        page = self.page(answers=answered)
        self.assertIn("<h3>왜 불어났나</h3>", page)
        self.assertIn("확인된 원인: 행 2 가 그렇다", page)
        self.assertIn("추정: 첫 요청이 넓었다", page)

    def test_a_choice_the_ledger_holds_is_shown_on_its_card(self):
        self.page()
        self.run_script("ledger.py", "decide", self.ledger, "안건 1 받음")
        self.assertIn("장부: 받음", self.page())

    def test_the_next_retro_shows_the_score_of_what_the_user_took(self):
        self.page()
        self.run_script("ledger.py", "decide", self.ledger, "안건 1 받음")
        later = self.folder / "2026-12-20.json"
        scored = draft(proposals=[], scores=[{"id": f"{RETRO}-1", "verdict": "들었다", "evidence": "다시 나오지 않았다"}])
        later.write_text(json.dumps(scored, ensure_ascii=False), encoding="utf-8")
        self.run_script("page.py", later, self.trace, self.ledger)
        page = later.with_suffix(".html").read_text(encoding="utf-8")
        self.assertIn('<span class="verdict">들었다</span>', page)
        self.assertIn("이번에는 낼 안건이 없다", page)

    def test_choices_made_on_one_retro_are_not_remembered_for_another_of_the_same_name(self):
        remembered_under = re.compile(r'data-retro="([^"]+)"')
        first = remembered_under.search(self.page()).group(1)
        self.assertEqual(remembered_under.search(self.page()).group(1), first)
        self.assertNotEqual(remembered_under.search(self.page(proposals=[proposal(title="다른 안건")])).group(1), first)

    def test_text_from_the_draft_is_escaped(self):
        self.assertNotIn("<script>alert", self.page(proposals=[proposal(title="<script>alert(1)</script>")]))


if __name__ == "__main__":
    unittest.main()
