import argparse
import html
import os
import re
import sys
from collections import Counter
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import turns

CELL_BREAK = re.compile(r"(?<!\\)\|")
SEPARATOR_ROW = re.compile(r"^\|\s*:?-{3,}")
INLINE_CODE = re.compile(r"`([^`]+)`")
BOLD = re.compile(r"\*\*([^*]+)\*\*")
ROW_SPAN = re.compile(r"(\d+)\s*[~∼-]\s*(\d+)|(\d+)")
ROWS_OF_A_STRETCH = re.compile(r"\(([\d\s,~∼-]+)\)")
BEFORE_AND_AFTER = " → "
ANSWER_BEFORE_CHARACTERS = 900
ANSWER_AFTER_CHARACTERS = 500
FIRST_WORD_CHARACTERS = 240
KIND_CLASSES = {"바로잡음": "corrected", "설명": "explained", "요청": "asked"}

STYLE = """
:root{--bg:#fbfaf7;--card:#fff;--ink:#1f2328;--soft:#5b6470;--line:#e3e0d8;--mark:#f1eee6;
--corrected:#b42318;--explained:#1d5fa8;--asked:#3f6b35;--accepted:#7a6a45}
@media (prefers-color-scheme:dark){:root{--bg:#15171a;--card:#1d2024;--ink:#e6e3dc;--soft:#9aa3ad;--line:#30353b;--mark:#262a2f;
--corrected:#ff8a7a;--explained:#7db7f5;--asked:#93c586;--accepted:#cdb57c}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"Apple SD Gothic Neo","Pretendard","Noto Sans KR",sans-serif}
main{max-width:980px;margin:0 auto;padding:40px 24px 96px}
h1{font-size:26px;margin:0 0 12px}
h2{font-size:19px;margin:0}
h3{font-size:15px;margin:28px 0 8px;color:var(--soft)}
p{margin:8px 0}
code{background:var(--mark);padding:1px 5px;border-radius:4px;font:13px/1.5 ui-monospace,Menlo,monospace}
a{color:inherit}
.lead{font-size:16px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px;margin:22px 0}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.tile b{display:block;font-size:24px;line-height:1.2}
.tile span{color:var(--soft);font-size:13px}
.legend,.contents,.session,.reference{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin:18px 0}
.legend dt{font-weight:600;margin-top:8px}
.legend dd{margin:2px 0 0;color:var(--soft)}
.contents ol{margin:6px 0 0;padding-left:22px}
.contents li{margin:8px 0}
.contents small,.meta{color:var(--soft);font-size:13px}
.session>header{border-bottom:1px solid var(--line);padding-bottom:12px;margin-bottom:6px}
.facts{display:grid;grid-template-columns:92px 1fr;gap:4px 12px;margin:10px 0 0;font-size:14px}
.facts dt{color:var(--soft)}
.facts dd{margin:0}
.chip{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:0 9px;margin:0 4px 4px 0;font-size:13px}
.item{border-left:3px solid var(--line);padding:10px 0 10px 16px;margin:14px 0}
.item.corrected{border-color:var(--corrected)}
.item.explained{border-color:var(--explained)}
.item.asked{border-color:var(--asked)}
.item.accepted{border-color:var(--accepted);padding-top:4px;padding-bottom:4px}
.badge{font-size:12px;font-weight:600;border-radius:4px;padding:1px 7px;margin-right:6px;color:#fff}
.corrected .badge{background:var(--corrected)}
.explained .badge{background:var(--explained)}
.asked .badge{background:var(--asked)}
.accepted .badge{background:var(--accepted)}
@media (prefers-color-scheme:dark){.badge{color:#15171a}}
.turn{font-weight:600;margin:6px 0}
.turn .from{color:var(--soft);font-weight:400}
blockquote{margin:8px 0;padding:8px 12px;background:var(--mark);border-radius:8px}
details{margin:6px 0}
summary{cursor:pointer;color:var(--soft);font-size:13px}
.answer{white-space:pre-wrap;background:var(--mark);border-radius:8px;padding:10px 12px;margin:6px 0;font-size:13.5px}
table{border-collapse:collapse;width:100%;margin:10px 0;font-size:14px}
th,td{border:1px solid var(--line);padding:6px 9px;text-align:left;vertical-align:top}
th{background:var(--mark)}
pre{background:var(--mark);padding:12px;border-radius:8px;overflow:auto;font:13px/1.6 ui-monospace,Menlo,monospace}
.tabs{position:sticky;top:0;z-index:1;display:flex;flex-wrap:wrap;gap:6px;padding:10px 0;margin:8px 0 0;background:var(--bg);border-bottom:1px solid var(--line)}
.tabs button{font:inherit;font-size:13px;color:var(--soft);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:5px 10px;cursor:pointer}
.tabs button b{color:var(--ink);margin-right:4px}
.tabs button small{margin-left:4px}
.tabs button[aria-selected="true"]{background:var(--ink);border-color:var(--ink);color:var(--bg)}
.tabs button[aria-selected="true"] b{color:var(--bg)}
[role="tabpanel"],.item{scroll-margin-top:120px}
@media print{.tabs{display:none}[role="tabpanel"][hidden]{display:block!important}}
"""

TABS_SCRIPT = """
const tabs=[...document.querySelectorAll('[role=tab]')];
const panels=[...document.querySelectorAll('[role=tabpanel]')];
const bar=document.querySelector('.tabs');
function bringBelowTheTabs(element){
  scrollTo(0,element.getBoundingClientRect().top+scrollY-bar.offsetHeight-8);
}
function show(id){
  panels.forEach(panel=>{panel.hidden=panel.id!==id});
  tabs.forEach(tab=>{const on=tab.getAttribute('aria-controls')===id;tab.setAttribute('aria-selected',on);tab.tabIndex=on?0:-1});
}
function showWhatTheAddressNames(){
  const named=location.hash?document.getElementById(decodeURIComponent(location.hash.slice(1))):null;
  const panel=named?named.closest('[role=tabpanel]'):null;
  show(panel?panel.id:panels[0].id);
  if(named)bringBelowTheTabs(named);
}
tabs.forEach((tab,index)=>{
  tab.addEventListener('click',()=>{location.hash=tab.getAttribute('aria-controls')});
  tab.addEventListener('keydown',event=>{
    const step={ArrowRight:1,ArrowLeft:-1}[event.key];
    if(!step)return;
    const next=tabs[(index+step+tabs.length)%tabs.length];
    next.focus();next.click();
  });
});
addEventListener('hashchange',showWhatTheAddressNames);
showWhatTheAddressNames();
"""


def cells_of(line):
    return [cell.strip().replace("\\|", "|") for cell in CELL_BREAK.split(line.strip())[1:-1]]


def inline(text):
    escaped = html.escape(text, quote=False)
    return BOLD.sub(r"<b>\1</b>", INLINE_CODE.sub(r"<code>\1</code>", escaped))


def split_by_heading(text):
    opening, sections, current = [], {}, None
    for line in text.splitlines():
        if line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        elif current is None:
            opening.append(line)
        else:
            sections[current].append(line)
    return opening, sections


def table_rows(lines):
    header, rows = None, []
    for line in lines:
        if not line.startswith("|"):
            if header:
                break
            continue
        if SEPARATOR_ROW.match(line):
            continue
        if header is None:
            header = cells_of(line)
            continue
        rows.append(dict(zip(header, cells_of(line))))
    return rows


def text_in_fence(lines):
    inside, kept = False, []
    for line in lines:
        if line.startswith("```"):
            inside = not inside
            continue
        if inside:
            kept.append(line)
    return kept


def row_numbers(stretch_line):
    numbers = set()
    for group in ROWS_OF_A_STRETCH.findall(stretch_line):
        for first, last, single in ROW_SPAN.findall(group):
            if single:
                numbers.add(int(single))
            else:
                numbers.update(range(int(first), int(last) + 1))
    return numbers


def stretches(picture_lines):
    return [(line.strip(), row_numbers(line)) for line in picture_lines if row_numbers(line)]


def sessions_read(directories):
    found = {}
    for directory in directories:
        loaded = turns.skills_loaded_by_session(directory)
        for started, session_id, session_turns in turns.sessions(directory):
            found[session_id] = {"started": started, "turns": session_turns, "skills": loaded.get(session_id, [])}
    return found


def place_in_session(quotes, session):
    if not session:
        return None
    for index, (role, _, text) in enumerate(session["turns"]):
        if role == "U" and any(turns.said_by_the_user(quote, [turns.as_printed(text)]) for quote in quotes):
            return index
    return None


def answer_next_to(session, index, step):
    position = index + step
    while session and 0 <= position < len(session["turns"]):
        role, _, text = session["turns"][position]
        if role == "A":
            return text
        if role == "U" and step > 0:
            return ""
        position += step
    return ""


def moment_written(text, year):
    try:
        return datetime.strptime(f"{year}-{text.strip()}", "%Y-%m-%d %H:%M").astimezone()
    except ValueError:
        return None


def placed(entry, quotes, sessions):
    session = sessions.get(entry.get("session", ""))
    index = place_in_session(quotes, session)
    year = session["started"].year if session else datetime.now().year
    moment = session["turns"][index][1] if index is not None else moment_written(entry.get("시각", ""), year)
    return {
        **entry,
        "quotes": quotes,
        "moment": moment,
        "before": answer_next_to(session, index, -1) if index is not None else "",
        "after": answer_next_to(session, index, 1) if index is not None else "",
    }


def interventions(trace_sections, sessions):
    rows = table_rows(trace_sections.get(turns.TRACE_TABLE_HEADING[3:], []))
    return [placed(row, turns.QUOTED.findall(row.get("근거", "")), sessions) for row in rows if row.get("#", "").isdigit()]


def accepted_words(trace_sections, sessions):
    listed = [row for row in table_rows(trace_sections.get("받은 말", [])) if row.get("session")]
    return [
        {**placed(row, turns.QUOTED.findall(row.get("받은 말", "")), sessions), "position": position}
        for position, row in enumerate(listed, start=1)
    ]


def answer_block(label, text):
    if not text:
        return ""
    return f"<details><summary>{label}</summary><div class=\"answer\">{html.escape(text, quote=False)}</div></details>"


def clipped_end(text, characters):
    return text if len(text) <= characters else turns.ELISION + text[-characters:]


def clipped_start(text, characters):
    return text if len(text) <= characters else text[:characters] + turns.ELISION


def quotes_block(quotes):
    return "".join(f"<blockquote>{html.escape(quote, quote=False)}</blockquote>" for quote in quotes)


def evidence_besides_quotes(cell):
    rest = turns.QUOTED.sub("", cell).strip(" ,·")
    return rest if re.search(r"\w", rest) else ""


def intervention_card(row):
    kind = row.get("종류", "")
    before, _, after = row.get("전 → 후", "").partition(BEFORE_AND_AFTER)
    facts = [("계기", row.get("계기", "")), ("열린 skill", row.get("열린 skill", "")), ("근거", evidence_besides_quotes(row.get("근거", "")))]
    return (
        f"<article class=\"item {KIND_CLASSES.get(kind, 'asked')}\" id=\"row-{row['#']}\">"
        f"<div class=\"meta\"><span class=\"badge\">{inline(kind)}</span>#{row['#']} · {inline(row.get('시각', ''))}</div>"
        f"<p class=\"turn\"><span class=\"from\">{inline(before)}</span>{' → ' if after else ''}{inline(after)}</p>"
        f"{quotes_block(row['quotes'])}"
        "<dl class=\"facts\">" + "".join(f"<dt>{name}</dt><dd>{inline(value)}</dd>" for name, value in facts if value) + "</dl>"
        f"{answer_block('그 말 앞의 agent 답 (끝부분)', clipped_end(row['before'], ANSWER_BEFORE_CHARACTERS))}"
        f"{answer_block('그 말 뒤의 agent 답 (첫부분)', clipped_start(row['after'], ANSWER_AFTER_CHARACTERS))}"
        "</article>"
    )


def accepted_card(word):
    return (
        f"<article class=\"item accepted\" id=\"accepted-{word['position']}\">"
        f"<div class=\"meta\"><span class=\"badge\">받은 말</span>A{word['position']} · {inline(word.get('시각', ''))}</div>"
        f"{quotes_block(word['quotes'])}"
        f"<p class=\"meta\">받은 구절: {inline(word.get('받은 구절', ''))}</p>"
        f"{answer_block('그 말 앞의 agent 답 (끝부분)', clipped_end(word['before'], ANSWER_BEFORE_CHARACTERS))}"
        "</article>"
    )


def in_order(items):
    return sorted(items, key=lambda item: (item["moment"] is None, item["moment"] or datetime.min.astimezone(), int(item.get("#", 0) or 0)))


def kinds_counted(rows):
    counted = Counter(row.get("종류", "") for row in rows)
    return ", ".join(f"{kind} {counted[kind]}" for kind in KIND_CLASSES if counted[kind])


def session_span(session):
    if not session:
        return "log 를 찾지 못했다"
    first, last = session["turns"][0][1], session["turns"][-1][1]
    return f"{first.strftime('%Y-%m-%d %H:%M')} ~ {last.strftime('%m-%d %H:%M')} ({first.strftime('%Z')})"


def skill_chips(session):
    opened = Counter((name, opener) for _, opener, name in session["skills"]) if session else Counter()
    who = {"user": "사용자가 엶", "agent": "agent 가 엶"}
    return "".join(f"<span class=\"chip\">{html.escape(name)} · {who[opener]} {count}번</span>" for (name, opener), count in opened.items())


def first_word(session):
    words = [text for role, _, text in session["turns"] if role == "U" and not turns.BARE_COMMAND.match(text.strip())] if session else []
    return clipped_start(turns.as_printed(words[0]), FIRST_WORD_CHARACTERS) if words else ""


def stretches_of(rows, all_stretches):
    numbers = {int(row["#"]) for row in rows}
    return [line for line, covered in all_stretches if covered & numbers]


def stretch_of(item, all_stretches):
    if "#" not in item:
        return None
    return next((line for line, covered in all_stretches if int(item["#"]) in covered), None)


def cards_under_their_stretches(items, all_stretches):
    out, current = [], None
    for item in items:
        stretch = stretch_of(item, all_stretches)
        if stretch and stretch != current:
            out.append(f"<h3>{inline(stretch)}</h3>")
            current = stretch
        out.append(intervention_card(item) if "#" in item else accepted_card(item))
    return "".join(out)


def session_section(position, session_id, session, rows, words, all_stretches):
    typed = sum(1 for role, _, _ in session["turns"] if role == "U") if session else 0
    facts = [
        ("기간", html.escape(session_span(session))),
        ("사람이 친 말", f"{typed}개" if session else ""),
        ("개입", f"{len(rows)}번" + (f" ({kinds_counted(rows)})" if rows else "")),
        ("받은 말", f"{len(words)}번"),
        ("열린 skill", skill_chips(session)),
        ("첫 말", inline(first_word(session))),
    ]
    cards = cards_under_their_stretches(in_order(rows + words), all_stretches)
    return (
        f"<section class=\"session\" id=\"session-{html.escape(session_id)}\" role=\"tabpanel\">"
        f"<header><h2>{position}. session {html.escape(session_id)}</h2>"
        "<dl class=\"facts\">" + "".join(f"<dt>{name}</dt><dd>{value}</dd>" for name, value in facts if value) + "</dl></header>"
        f"{cards}</section>"
    )


def markdown_block(lines):
    out, paragraph, table, fenced = [], [], [], None

    def close_paragraph():
        if paragraph:
            out.append("<p>" + "<br>".join(inline(line) for line in paragraph) + "</p>")
            paragraph.clear()

    def close_table():
        if table:
            head, *body = [cells_of(line) for line in table if not SEPARATOR_ROW.match(line)]
            out.append(
                "<table><tr>" + "".join(f"<th>{inline(cell)}</th>" for cell in head) + "</tr>"
                + "".join("<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in row) + "</tr>" for row in body)
                + "</table>"
            )
            table.clear()

    for line in lines:
        if line.startswith("```"):
            if fenced is None:
                close_paragraph()
                close_table()
                fenced = []
            else:
                out.append("<pre>" + html.escape("\n".join(fenced), quote=False) + "</pre>")
                fenced = None
        elif fenced is not None:
            fenced.append(line)
        elif line.startswith("|"):
            close_paragraph()
            table.append(line)
        elif not line.strip():
            close_paragraph()
            close_table()
        else:
            close_table()
            paragraph.append(line)
    close_paragraph()
    close_table()
    return "".join(out)


def session_order(sessions, entries):
    named = {entry.get("session", "") for entry in entries}
    known = sorted((session_id for session_id in named if session_id in sessions), key=lambda session_id: sessions[session_id]["started"])
    return known + sorted(named - set(known) - {""})


def session_tab(position, session_id, session, rows):
    day = session["started"].strftime("%m-%d") if session else ""
    return (
        f"<button role=\"tab\" aria-controls=\"session-{html.escape(session_id)}\" title=\"session {html.escape(session_id)}\">"
        f"<b>{position}</b>{day}<small>개입 {len(rows)}</small></button>"
    )


def tile(count, label):
    return f"<div class=\"tile\"><b>{count}</b><span>{label}</span></div>"


def page(trace_path, directories):
    opening, trace_sections = split_by_heading(open(trace_path, encoding="utf-8").read())
    sessions = sessions_read(directories)
    rows = interventions(trace_sections, sessions)
    words = accepted_words(trace_sections, sessions)
    all_stretches = stretches(text_in_fence(trace_sections.get("궤적 그림", [])))
    title = next((line[2:].strip() for line in opening if line.startswith("# ")), "궤적")
    lead = next((line for line in opening if line.strip() and not line.startswith("#")), "")
    order = session_order(sessions, rows + words)
    counted = Counter(row.get("종류", "") for row in rows)
    tiles = [tile(len(order), "session"), tile(len(rows), "개입")]
    tiles += [tile(counted[kind], kind) for kind in KIND_CLASSES]
    tiles.append(tile(len(words), "받은 말"))
    contents = "".join(
        f"<li><a href=\"#session-{html.escape(session_id)}\">{html.escape(session_id)}</a> "
        f"<small>{html.escape(session_span(sessions.get(session_id)))} · 개입 {sum(1 for row in rows if row.get('session') == session_id)}"
        f" · 받은 말 {sum(1 for word in words if word.get('session') == session_id)}</small>"
        f"<div class=\"meta\">{'<br>'.join(inline(line) for line in stretches_of([row for row in rows if row.get('session') == session_id], all_stretches))}</div></li>"
        for session_id in order
    )
    sections = "".join(
        session_section(
            position,
            session_id,
            sessions.get(session_id),
            [row for row in rows if row.get("session") == session_id],
            [word for word in words if word.get("session") == session_id],
            all_stretches,
        )
        for position, session_id in enumerate(order, start=1)
    )
    tabs = "<button role=\"tab\" aria-controls=\"overview\">전체</button>" + "".join(
        session_tab(position, session_id, sessions.get(session_id), [row for row in rows if row.get("session") == session_id])
        for position, session_id in enumerate(order, start=1)
    )
    reference = "".join(
        f"<section class=\"reference\"><h2>{html.escape(heading)}</h2>{markdown_block(trace_sections[heading])}</section>"
        for heading in ("궤적 그림", "개입이 없는 구간", "낱말", "읽은 범위")
        if heading in trace_sections
    )
    return (
        "<!DOCTYPE html><html lang=\"ko\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<title>{html.escape(title)}</title><style>{STYLE}</style></head><body><main>"
        f"<h1>{html.escape(title)}</h1><p class=\"lead\">{inline(lead)}</p>"
        f"<div class=\"tiles\">{''.join(tiles)}</div>"
        f"<nav class=\"tabs\" role=\"tablist\">{tabs}</nav>"
        "<div id=\"overview\" role=\"tabpanel\">"
        "<section class=\"legend\"><h2>읽는 법</h2><dl>"
        "<dt>받은 말</dt><dd>agent 가 권한 것을 사용자가 그대로 민 말이다. 자동화가 사람을 기다린 곳(trigger)이어서, 묻지 않고 가게 자동화할 수 있다.</dd>"
        "<dt>개입 (바로잡음 · 설명 · 요청)</dt><dd>사용자가 자기 말로 방향을 잡은 곳이다. 만들어 둔 자동화(loop)가 예상대로 돌지 않았거나, 아직 loop 를 만들지 않은 곳이다. 한 번뿐인 일일 수도 있다.</dd>"
        "<dt>열린 skill</dt><dd>그 말 앞에 그 session 에서 마지막으로 열린 skill 이다. 그 skill 이 앞 답을 냈다는 뜻은 아니다.</dd>"
        "</dl><p class=\"meta\">위의 탭이 session 하나씩이다. session 안에서는 시간순이고, 줄마다 앞뒤의 agent 답을 펼쳐 볼 수 있다. 원문은 "
        f"<code>{html.escape(os.path.abspath(trace_path))}</code> 이다.</p></section>"
        f"<section class=\"contents\"><h2>session</h2><ol>{contents}</ol></section>"
        f"{reference}</div>{sections}</main><script>{TABS_SCRIPT}</script></body></html>"
    )


def main():
    parser = argparse.ArgumentParser(description="A trace file as one HTML page, grouped by session, with the agent answers around each word.")
    parser.add_argument("trace")
    parser.add_argument("directories", nargs="+")
    args = parser.parse_args()
    target = os.path.splitext(os.path.abspath(args.trace))[0] + ".html"
    with open(target, "w", encoding="utf-8") as out:
        out.write(page(args.trace, args.directories))
    print(target)


if __name__ == "__main__":
    main()
