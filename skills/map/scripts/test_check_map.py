import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_map

SKILL = Path(__file__).resolve().parent.parent / "SKILL.md"

PAGE = """<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><title>캐시</title>
<style>main { width: max-content }</style></head>
<body><main>
<p class="core">캐시는 처음 온 요청만 원본에 보내고 같은 요청에는 저장해 둔 응답을 돌려주어서,
원본이 바뀐 것을 모른다.</p>
<p class="example">(가상) 가격을 묻는 같은 요청을 두 번 보내는데, 그 사이에 원본의 가격이 1,000원에서 1,200원으로 오른다.</p>
<section><h2>같은 요청은 두 번째부터 캐시에서 돌아온다.</h2>
<div class="fig"><svg width="600"><text>캐시</text><text>원본</text></svg></div>
<p class="side">첫 요청은 원본까지 갔다 오고, 둘째 요청은 캐시에서 돌아온다.</p>
<ul class="notes">
<li><b>이유</b> 같은 요청마다 원본까지 가면 느리고 원본이 바빠진다.</li>
<li><b>한계</b> 처음 온 요청은 캐시가 있어도 빨라지지 않는다.</li>
<li><b>바꾸면</b> 둘째 요청이 GET /price?currency=usd 처럼 주소가 다르면 캐시는 같은 요청으로 보지 않아 원본까지 간다.</li>
</ul></section>
<section><h2>원본이 1,200원으로 바뀌어도 캐시는 1,000원을 돌려준다.</h2>
<ol class="form"><li>첫 요청</li><li>원본의 값이 오름</li><li>둘째 요청</li></ol>
<p class="side">값이 오른 뒤에도 둘째 요청에는 1,000원이 돌아온다.</p>
<ul class="notes">
<li><b>이유</b> 캐시는 저장해 둔 응답이 낡았는지 원본에 묻지 않는다. 매번 물으면 낡지 않은 값을 받지만, 원본에 가는 일을 줄이려던 것이 없어진다.</li>
<li><b>한계</b> 저장 기간이 지나면 다시 원본에 보낸다. 이 지도는 그 전까지만 그린다.</li>
</ul></section>
</main></body></html>
"""


def record_in_skill():
    text = SKILL.read_text(encoding="utf-8")
    return re.search(r"```html\n(<!-- map 기록\n.*?-->\n)```", text, re.DOTALL).group(1)


def filled():
    return record_in_skill() + PAGE


class CheckMapTest(unittest.TestCase):
    def test_record_in_skill_with_its_page_passes(self):
        self.assertEqual(check_map.check(filled()), [])

    def test_record_alone_fails_only_on_page(self):
        problems = check_map.check(record_in_skill())
        self.assertTrue(problems)
        self.assertEqual([p for p in problems if not p.startswith("3단계 페이지:")], [])

    def test_missing_record_is_named(self):
        self.assertEqual(
            check_map.check(PAGE),
            ["1단계 기록: 파일 맨 위에 첫 줄이 `map 기록` 인 주석이 없다"],
        )

    def test_missing_field_and_unplaced_paragraph_are_named(self):
        broken = filled().replace("줄거리: 어떻게 도나\n", "").replace("- 6 → ② 한계\n", "")
        self.assertEqual(
            check_map.check(broken),
            ["2단계 기록: `줄거리:` 가 없거나 비었다", "2단계 기록: `문단마다 간 자리` 에 글의 문단 6 이 없다"],
        )

    def test_next_layer_without_reason_and_unknown_card_are_named(self):
        broken = filled().replace("- 6 → ② 한계", "- 6 → 다음 층").replace("- 3 → ①", "- 3 → ③")
        self.assertEqual(
            check_map.check(broken),
            [
                "2단계 기록: 문단 3 이 간 카드 ③ 이 `카드` 에 없다",
                "2단계 기록: 다음 층으로 간 문단 6 에 그 문단을 빼도 되는 까닭이 없다",
            ],
        )
        with_reason = filled().replace("- 6 → ② 한계", "- 6 → 다음 층: 빼도 둘째 요청에 무엇이 오는지는 답이 된다")
        self.assertEqual(check_map.check(with_reason), [])

    def test_known_line_without_user_words_is_named(self):
        broken = filled().replace(' — 사용자: "가격은 서버 DB 에 있잖아"', "")
        self.assertEqual(
            check_map.check(broken),
            ["1단계 기록: `사용자가 아는 내용` 의 줄에 근거인 사용자의 말이 없다: - 가격은 원본 서버가 갖고 있다"],
        )

    def test_changed_title_and_moved_note_are_named(self):
        changed = filled().replace("<h2>원본이 1,200원으로 바뀌어도", "<h2>원본이 바뀌어도")
        self.assertIn("3단계 페이지: 카드 ② 의 제목이 앞 카드 뒤에 그대로 없다", check_map.check(changed))
        moved_line = "<li><b>한계</b> 처음 온 요청은 캐시가 있어도 빨라지지 않는다.</li>\n"
        moved = filled().replace(moved_line, "").replace("</ol>", "</ol>" + moved_line)
        self.assertEqual(
            check_map.check(moved),
            ["3단계 페이지: 카드 ① 의 풀이 `한계` 줄이 그 카드 안에 그대로 없다"],
        )

    def test_note_without_label_is_named(self):
        broken = filled().replace("<li><b>바꾸면</b> 둘째", "<li>둘째")
        self.assertEqual(
            check_map.check(broken),
            ["3단계 페이지: 카드 ① 의 풀이 `바꾸면` 줄 앞에 이름표가 없다"],
        )

    def test_swapped_core_and_example_are_named(self):
        core = '<p class="core">캐시는 처음 온 요청만 원본에 보내고 같은 요청에는 저장해 둔 응답을 돌려주어서,\n원본이 바뀐 것을 모른다.</p>\n'
        swapped = filled().replace(core, "").replace("<section>", core + "<section>", 1)
        self.assertIn("3단계 페이지: 기록의 `예시 한 줄` 이 앞의 것 뒤에 그대로 없다", check_map.check(swapped))


if __name__ == "__main__":
    unittest.main()
