import hashlib
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ledger
from ledger import report

KIND_CLASSES = {"고친다": "corrected", "만든다": "explained", "묻지 않게 한다": "accepted"}
KIND_MEANINGS = {
    "고친다": "만들어 둔 자동화가 있었는데 어긋난 곳이다",
    "만든다": "그 일을 맡은 자동화가 없던 곳이다",
    "묻지 않게 한다": "agent 가 묻고 멈췄는데 사용자가 그대로 받기만 한 곳이다",
}
FILTERED = (
    ("settled", "이미 들어간 것", "what", "where"),
    ("not_automatable", "사용자만 정하는 것", "why", None),
    ("once", "한 번뿐이라 미룬 것", "what", "revisit"),
    ("unknown", "가르지 못한 것", "need", None),
)
ANSWER_SOURCES = ("사용자의 물음", "관점", "조언")

STYLE = report.STYLE + """
.proposal{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin:18px 0;scroll-margin-top:120px}
.proposal>header{display:flex;flex-wrap:wrap;gap:8px;align-items:baseline}
.proposal h2{flex:1 1 60%}
.advice{font-size:13px;border:1px solid var(--line);border-radius:999px;padding:1px 10px;white-space:nowrap}
.advice.take{border-color:var(--asked);color:var(--asked)}
.swap{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:12px 0}
@media (max-width:720px){.swap{grid-template-columns:1fr}}
.swap>div{background:var(--mark);border-radius:8px;padding:10px 12px;white-space:pre-wrap;font-size:13.5px}
.swap b{display:block;font-size:12px;color:var(--soft);margin-bottom:4px}
.proposal .facts{grid-template-columns:104px 1fr}
.choice{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin-top:12px;padding-top:12px;border-top:1px solid var(--line)}
.choice label{border:1px solid var(--line);border-radius:8px;padding:4px 12px;cursor:pointer;font-size:14px}
.choice input{margin-right:5px}
.choice input[type=text]{flex:1 1 220px;font:inherit;font-size:14px;padding:5px 8px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--ink)}
.filters{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0}
.filters button{font:inherit;font-size:13px;background:var(--card);color:var(--soft);border:1px solid var(--line);border-radius:999px;padding:3px 12px;cursor:pointer}
.filters button[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.answerbar{position:sticky;bottom:0;display:flex;gap:10px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:12px 12px 0 0;padding:8px 14px;margin-top:28px;font-size:13px}
.answerbar b{white-space:nowrap}
.answerbar textarea{flex:1;height:34px;resize:vertical;font:13px/1.5 ui-monospace,Menlo,monospace;background:var(--mark);color:var(--ink);border:0;border-radius:8px;padding:8px}
.answerbar button{font:inherit;font-size:13px;padding:4px 12px;border-radius:8px;border:1px solid var(--line);background:var(--ink);color:var(--bg);cursor:pointer}
.verdict{font-weight:600}
.settled-choice{font-size:13px;border-radius:999px;padding:1px 10px;background:var(--mark);white-space:nowrap}
@media print{.answerbar{display:none}}
"""

CHOICE_SCRIPT = """
const proposals=[...document.querySelectorAll('.proposal')];
const answer=document.querySelector('#answer');
function composed(){
  return proposals.map(card=>{
    const picked=card.querySelector('input[type=radio]:checked');
    if(!picked)return null;
    const note=card.querySelector('input[type=text]').value.trim();
    return card.dataset.name+' '+picked.value+(note?' ('+note+')':'');
  }).filter(Boolean).join(' · ');
}
function answerLine(){const picked=composed();return picked?'회고 '+document.body.dataset.name+': '+picked:'아직 고른 안건이 없다.'}
function remembered(){try{return JSON.parse(localStorage.getItem(document.body.dataset.retro)||'{}')}catch(error){return {}}}
function keep(){
  const state={};
  proposals.forEach(card=>{
    const picked=card.querySelector('input[type=radio]:checked');
    state[card.dataset.name]={choice:picked?picked.value:'',note:card.querySelector('input[type=text]').value};
  });
  try{localStorage.setItem(document.body.dataset.retro,JSON.stringify(state))}catch(error){}
  answer.value=answerLine();
}
const state=remembered();
proposals.forEach(card=>{
  const saved=state[card.dataset.name];
  if(saved){
    card.querySelectorAll('input[type=radio]').forEach(radio=>{radio.checked=radio.value===saved.choice});
    card.querySelector('input[type=text]').value=saved.note||'';
  }
  card.addEventListener('input',keep);
});
keep();
document.querySelector('#copy').addEventListener('click',()=>{answer.select();navigator.clipboard.writeText(answer.value)});
document.querySelectorAll('.filters button').forEach(button=>button.addEventListener('click',()=>{
  document.querySelectorAll('.filters button').forEach(other=>other.setAttribute('aria-pressed',other===button));
  proposals.forEach(card=>{card.hidden=button.dataset.kind!=='전체'&&card.dataset.kind!==button.dataset.kind});
}));
"""


def row_card(row, trace_page):
    kind = row.get("종류", "")
    quotes = report.turns.QUOTED.findall(row.get("근거", ""))
    return (
        f"<article class=\"item {report.KIND_CLASSES.get(kind, 'asked')}\">"
        f"<div class=\"meta\"><span class=\"badge\">{html.escape(kind)}</span>"
        f"<a href=\"{trace_page}#row-{row['#']}\">행 {row['#']}</a> · {html.escape(row.get('시각', ''))} · 궤적 보고서에서 앞뒤 답을 본다</div>"
        f"<p class=\"turn\">{report.inline(row.get('전 → 후', ''))}</p>{report.quotes_block(quotes)}"
        f"<p class=\"meta\">계기: {report.inline(row.get('계기', ''))}</p></article>"
    )


def word_card(word, trace_page):
    quotes = report.turns.QUOTED.findall(word.get("받은 말", ""))
    return (
        "<article class=\"item accepted\">"
        f"<div class=\"meta\"><span class=\"badge\">받은 말</span>"
        f"<a href=\"{trace_page}#accepted-{word['#'][1:]}\">{word['#']}</a> · {html.escape(word.get('시각', ''))}</div>"
        f"{report.quotes_block(quotes)}<p class=\"meta\">받은 구절: {report.inline(word.get('받은 구절', ''))}</p></article>"
    )


def mistake_card(line):
    return f"<article class=\"item corrected\"><div class=\"meta\"><span class=\"badge\">실수 줄</span></div><p class=\"turn\">{report.inline(line)}</p></article>"


def evidence(numbers, names, rows_by_number, words_by_name, trace_page, mistakes=()):
    cards = [row_card(rows_by_number[number], trace_page) for number in numbers if number in rows_by_number]
    cards += [word_card(words_by_name[name], trace_page) for name in names if name in words_by_name]
    cards += [mistake_card(line) for line in mistakes]
    return "".join(cards)


def folded_evidence(proposal, rows_by_number, words_by_name, trace_page, shown=2):
    cited = [("row", number) for number in proposal.get("evidence_rows", []) if number in rows_by_number]
    cited += [("word", name) for name in proposal.get("evidence_accepted", []) if name in words_by_name]
    cited += [("mistake", line) for line in proposal.get("evidence_mistakes", [])]

    def cards(part):
        return evidence(
            [value for kind, value in part if kind == "row"], [value for kind, value in part if kind == "word"],
            rows_by_number, words_by_name, trace_page, [value for kind, value in part if kind == "mistake"],
        )

    rest = cited[shown:]
    return cards(cited[:shown]) + (f"<details><summary>근거 {len(rest)}개 더 보기</summary>{cards(rest)}</details>" if rest else "")


def proposal_card(position, proposal, written, rows_by_number, words_by_name, trace_page):
    kind = proposal["kind"]
    take = proposal["recommend"] == "받음"
    counted = sum(len(proposal.get(key, [])) for key in ("evidence_rows", "evidence_accepted", "evidence_mistakes"))
    facts = [("있던 자동화", proposal["existing"]), ("자리", f"{proposal['place']} · {proposal['where']}"), ("왜", proposal["why"]),
             ("확인할 방법", proposal["check"]), ("얻는 것", proposal["gain"]), ("치르는 것", proposal["cost"]), ("권고의 까닭", proposal["recommend_reason"])]
    radios = "".join(
        f"<label><input type=\"radio\" name=\"choice-{position}\" value=\"{choice}\">{choice}</label>" for choice in ledger.CHOICES
    )
    in_ledger = f"<span class=\"settled-choice\">장부: {html.escape(written)}</span>" if written else ""
    return (
        f"<section class=\"proposal {KIND_CLASSES.get(kind, 'asked')}\" id=\"proposal-{position}\" data-name=\"안건 {position}\" data-kind=\"{html.escape(kind)}\">"
        f"<header><span class=\"badge\">{html.escape(kind)}</span><h2>안건 {position}. {report.inline(proposal['title'])}</h2>"
        f"<span class=\"advice{' take' if take else ''}\">권고: {html.escape(proposal['recommend'])}</span>{in_ledger}</header>"
        f"<div class=\"swap\"><div><b>지금</b>{report.inline(proposal['now'])}</div><div><b>바꾼 뒤</b>{report.inline(proposal['change'])}</div></div>"
        "<dl class=\"facts\">" + "".join(f"<dt>{name}</dt><dd>{report.inline(value)}</dd>" for name, value in facts) + "</dl>"
        f"<h3>근거 {counted}개</h3>"
        f"{folded_evidence(proposal, rows_by_number, words_by_name, trace_page)}"
        f"<div class=\"choice\">{radios}<input type=\"text\" placeholder=\"고쳐 말하거나 버리는 까닭 (적지 않아도 된다)\"></div></section>"
    )


def filtered_section(draft, rows_by_number, words_by_name, trace_page):
    out = []
    for bucket, heading, first, second in FILTERED:
        entries = draft.get(bucket, [])
        counted = sum(len(entry.get("rows", [])) for entry in entries)
        body = "".join(
            "<div class=\"item\">"
            f"<p class=\"turn\">{report.inline(entry.get(first, ''))}</p>"
            + (f"<p class=\"meta\">{report.inline(entry.get(second, ''))}</p>" if second and entry.get(second) else "")
            + f"<details><summary>개입 {len(entry.get('rows', []))}개</summary>{evidence(entry.get('rows', []), [], rows_by_number, words_by_name, trace_page)}</details></div>"
            for entry in entries
        )
        out.append(f"<section class=\"reference\"><h2>{heading} <small class=\"meta\">묶음 {len(entries)} · 개입 {counted}</small></h2>{body or '<p>없다.</p>'}</section>")
    once = "".join(f"<li>{report.inline(line)}</li>" for line in draft.get("mistakes_once", []))
    out.append(f"<section class=\"reference\"><h2>한 번 나온 실수</h2>{'<ul>' + once + '</ul>' if once else '<p>없다.</p>'}</section>")
    return "".join(out)


def answers_section(draft, rows_by_number, words_by_name, trace_page):
    out = []
    for source in ANSWER_SOURCES:
        answers = [answer for answer in draft.get("answers", []) if answer.get("from") == source]
        body = "".join(
            f"<div class=\"item\"><h3>{report.inline(answer['asked'])}</h3><p class=\"turn\">{report.inline(answer['answer'])}</p>"
            + "".join(
                f"<p class=\"meta\">{label}: {report.inline(answer[key])}</p>"
                for key, label in (("confirmed", "확인된 원인"), ("guess", "추정"), ("evidence", "그 밖의 근거")) if answer.get(key)
            )
            + (f"<details><summary>가리킨 개입 {len(answer['evidence_rows'])}개</summary>{evidence(answer['evidence_rows'], [], rows_by_number, words_by_name, trace_page)}</details>" if answer.get("evidence_rows") else "")
            + "</div>"
            for answer in answers
        )
        out.append(f"<section class=\"reference\"><h2>{source}</h2>{body or '<p>없다.</p>'}</section>")
    return "".join(out)


def waits_section(draft, proposals, rows_by_number, words_by_name, trace_page):
    asked = "".join(
        f"<li><a href=\"#proposal-{position}\">안건 {position}</a> {report.inline(proposal['title'])} <small class=\"meta\">받은 말 {len(proposal.get('evidence_accepted', []))}개</small></li>"
        for position, proposal in proposals if proposal["kind"] == "묻지 않게 한다"
    )
    kept = "".join(
        "<div class=\"item accepted\">"
        f"<p class=\"turn\">{report.inline(group.get('what', ''))}</p><p class=\"meta\">그대로 두는 까닭: {report.inline(group.get('why_keep', ''))}</p>"
        f"<details><summary>받은 말 {len(group.get('accepted', []))}개</summary>{evidence([], group.get('accepted', []), rows_by_number, words_by_name, trace_page)}</details></div>"
        for group in draft.get("waits_kept", [])
    )
    return (
        "<section class=\"reference\"><h2>묻지 않게 할 수 있는 기다림</h2>"
        f"{'<ul>' + asked + '</ul>' if asked else '<p>없다.</p>'}</section>"
        f"<section class=\"reference\"><h2>그대로 둘 기다림</h2>{kept or '<p>없다.</p>'}</section>"
    )


def scores_section(draft, book, retro_name):
    by_id = {score["id"]: score for score in draft.get("scores", [])}
    rows = "".join(
        f"<tr><td>{html.escape(item['id'])}</td><td>{report.inline(item['title'])}</td><td>{html.escape(item['status'])}"
        + (f"<br><small class=\"meta\">{report.inline(item['reason'])}</small>" if item.get("reason") else "")
        + "</td><td>"
        + (f"<span class=\"verdict\">{html.escape(by_id[item['id']]['verdict'])}</span><br>{report.inline(by_id[item['id']]['evidence'])}" if item["id"] in by_id else "답이 없던 안건은 채점하지 않는다")
        + "</td></tr>"
        for item in book["items"] if item["retro"] != retro_name
    )
    return (
        "<section class=\"reference\"><h2>지난 회고의 안건</h2>"
        "<table><tr><th>안건</th><th>무엇</th><th>사용자의 답</th><th>이번 채점</th></tr>" + rows + "</table></section>"
    )


def name_the_browser_remembers_choices_under(retro_name, draft):
    proposals_as_written = json.dumps(draft.get("proposals", []), ensure_ascii=False, sort_keys=True)
    return f"retro-{retro_name}-{hashlib.sha1(proposals_as_written.encode('utf-8')).hexdigest()[:12]}"


def page(draft, trace_path, book, retro_name):
    all_rows, all_words = ledger.trace_parts(trace_path)
    trace_page = os.path.splitext(os.path.basename(trace_path))[0] + ".html"
    run = next((run for run in book["runs"] if run["retro"] == retro_name), {"rows": [], "accepted": []})
    written = {item["position"]: item["status"] for item in book["items"] if item["retro"] == retro_name and item["status"] != ledger.UNANSWERED}
    rows_by_number = {int(row["#"]): row for row in all_rows}
    words_by_name = {word["#"]: word for word in all_words}
    proposals = list(enumerate(draft.get("proposals", []), start=1))
    kinds = [kind for kind in ledger.PROPOSAL_KINDS if any(proposal["kind"] == kind for _, proposal in proposals)]
    tiles = [report.tile(len(run["rows"]), "새 개입"), report.tile(len(run["accepted"]), "새 받은 말"), report.tile(len(proposals), "안건")]
    tiles += [report.tile(sum(1 for _, proposal in proposals if proposal["kind"] == kind), kind) for kind in ledger.PROPOSAL_KINDS]
    tiles.append(report.tile(sum(1 for _, proposal in proposals if proposal["recommend"] == "받음"), "받기를 권함"))
    filters = "<button data-kind=\"전체\" aria-pressed=\"true\">전체</button>" + "".join(
        f"<button data-kind=\"{html.escape(kind)}\" aria-pressed=\"false\">{html.escape(kind)}</button>" for kind in kinds
    )
    legend = "".join(f"<dt>{html.escape(kind)}</dt><dd>{html.escape(meaning)}</dd>" for kind, meaning in KIND_MEANINGS.items())
    cards = "".join(
        proposal_card(position, proposal, written.get(position), rows_by_number, words_by_name, trace_page) for position, proposal in proposals
    )
    scope = draft.get("scope", {})
    scope_html = (
        "<section class=\"reference\"><h2>읽은 범위</h2>"
        f"<p>이번 회고는 지난 회고가 읽은 곳 뒤의 개입 {len(run['rows'])}개와 받은 말 {len(run['accepted'])}개를 읽었다.</p>"
        "<h3>읽은 것</h3><ul>" + "".join(f"<li>{report.inline(line)}</li>" for line in scope.get("read", [])) + "</ul>"
        "<h3>읽지 않은 것</h3><ul>" + "".join(f"<li>{report.inline(line)}</li>" for line in scope.get("not_read", [])) + "</ul></section>"
    )
    tab_names = [("proposals", f"안건 {len(proposals)}"), ("waits", "받은 말"), ("filtered", "걸러 낸 것"), ("answers", "물음과 답"), ("scores", "지난 안건"), ("scope", "읽은 범위")]
    tabs = "".join(f"<button role=\"tab\" aria-controls=\"{name}\">{label}</button>" for name, label in tab_names)
    return (
        "<!DOCTYPE html><html lang=\"ko\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<title>회고 {html.escape(retro_name)}</title><style>{STYLE}</style></head><body data-retro=\"{html.escape(name_the_browser_remembers_choices_under(retro_name, draft))}\" data-name=\"{html.escape(retro_name)}\"><main>"
        f"<h1>회고 {html.escape(retro_name)}</h1><p class=\"lead\">{report.inline(draft.get('summary', ''))}</p>"
        f"<div class=\"tiles\">{''.join(tiles)}</div>"
        f"<nav class=\"tabs\" role=\"tablist\">{tabs}</nav>"
        "<div id=\"proposals\" role=\"tabpanel\">"
        f"<section class=\"legend\"><h2>읽는 법</h2><dl>{legend}</dl>"
        f"<p class=\"meta\">안건마다 근거가 된 말이 붙어 있고, 번호를 누르면 궤적 보고서(<a href=\"{trace_page}\">{trace_page}</a>)의 그 말로 가서 앞뒤의 agent 답을 본다. "
        "받음·버림·미룸을 누르면 맨 아래에 답 한 줄이 만들어진다. 그 줄을 복사해 대화에 붙이면 회고가 그 답을 장부에 적는다. 이 페이지는 아무것도 고치지 않는다. 받은 안건도 사용자가 따로 시킬 때 고친다.</p></section>"
        f"<div class=\"filters\">{filters}</div>{cards or '<p>이번에는 낼 안건이 없다.</p>'}"
        "<div class=\"answerbar\"><b>대화에 붙일 답</b><textarea id=\"answer\" readonly></textarea><button id=\"copy\">복사</button></div></div>"
        f"<div id=\"waits\" role=\"tabpanel\">{waits_section(draft, proposals, rows_by_number, words_by_name, trace_page)}</div>"
        f"<div id=\"filtered\" role=\"tabpanel\">{filtered_section(draft, rows_by_number, words_by_name, trace_page)}</div>"
        f"<div id=\"answers\" role=\"tabpanel\">{answers_section(draft, rows_by_number, words_by_name, trace_page)}</div>"
        f"<div id=\"scores\" role=\"tabpanel\">{scores_section(draft, book, retro_name)}</div>"
        f"<div id=\"scope\" role=\"tabpanel\">{scope_html}</div>"
        f"</main><script>{report.TABS_SCRIPT}{CHOICE_SCRIPT}</script></body></html>"
    )


def main():
    retro_path, trace_path, ledger_path = (os.path.abspath(path) for path in sys.argv[1:4])
    retro_name = ledger.retro_named_by(retro_path)
    target = os.path.splitext(retro_path)[0] + ".html"
    with open(target, "w", encoding="utf-8") as out:
        out.write(page(ledger.read_json(retro_path), trace_path, ledger.read_ledger(ledger_path), retro_name))
    print(target)


if __name__ == "__main__":
    main()
