import argparse
import html
import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import size

REPORT_FOLDER = "CHART-REPORT"
KEPT_FILE = "kept.md"
LOG_FILE = "CHART-LOG.md"
MIDWAY = "중간"
CLOSING = "마무리"
ORIGIN_KINDS = ("사용자가 꺼냄", "agent 가 꺼냄", "조사에서 나옴")
PART_STATES = ("있다", "고친다", "새로 만든다", "없앤다")
EVIDENCE_KINDS = ("사용자의 말", "실물", "조사", "짐작")
GUESS = "짐작"
QUOTED = "사용자의 말"
HURDLE_ENDS = ("풀었다", "돌아갔다", "남았다")
TASK_CHANGES = ("같다", "바뀌었다", "뺐다")
DROPPED = "뺐다"
SAME = "같다"
PURPOSE_CHANGES = ("같다", "바뀌었다")
DONE = "됐다"
MISTAKE_MARK = " 실수:"
WORK_MARK = " 한 일:"
FAILED = "실패"
RESULT_ARROW = "→"
NOTHING = "없다"
DRAWN_LINE = "고쳐 그린 날:"
CAUSE_DOCUMENT = re.compile(r"CAUSE-[^`\s|/]*\.md")
OPTION_LABEL = re.compile(r"\(([가-힣A-Za-z0-9])\)")
PURPOSE_LINE = "요청의 목적:"
OPTIONS_COLUMN = "선택지와 득실"

STYLE = """
:root{--bg:#fbfaf7;--card:#fff;--ink:#1f2328;--soft:#5b6470;--line:#e3e0d8;--mark:#f1eee6;
--warn:#b42318;--seen:#1d5fa8;--said:#3f6b35;--dug:#7a4fa3;--guess:#8a6d1f}
@media (prefers-color-scheme:dark){:root{--bg:#15171a;--card:#1d2024;--ink:#e6e3dc;--soft:#9aa3ad;--line:#30353b;--mark:#262a2f;
--warn:#ff8a7a;--seen:#7db7f5;--said:#93c586;--dug:#c9a6ea;--guess:#dcbf6a}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.65 -apple-system,"Apple SD Gothic Neo","Pretendard","Noto Sans KR",sans-serif;word-break:keep-all;overflow-wrap:anywhere}
main{max-width:1080px;margin:0 auto;padding:40px 24px 140px}
h1{font-size:26px;margin:0 0 12px}
h2{font-size:20px;margin:0 0 6px}
h3{font-size:15px;margin:26px 0 8px;color:var(--soft)}
p{margin:8px 0}
ul{margin:6px 0;padding-left:22px}
code{background:var(--mark);padding:1px 5px;border-radius:4px;font:13px/1.5 ui-monospace,Menlo,monospace}
a{color:inherit}
.lead{font-size:16px}
.meta{color:var(--soft);font-size:13px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:22px 0}
.tile{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}
.tile b{display:block;font-size:24px;line-height:1.2}
.tile span{color:var(--soft);font-size:13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin:18px 0;scroll-margin-top:16px}
.facts{display:grid;grid-template-columns:120px 1fr;gap:6px 14px;margin:10px 0 0}
.facts dt{color:var(--soft)}
.facts dd{margin:0}
.chip{display:inline-block;border:1px solid var(--line);border-radius:999px;padding:0 9px;margin:0 4px 4px 0;font-size:13px;white-space:nowrap}
.chip.advised{border-color:var(--said);color:var(--said)}
.chip.provisional{border-color:var(--seen);color:var(--seen)}
.chip.warn{border-color:var(--warn);color:var(--warn)}
.badge{font-size:12px;font-weight:600;border-radius:4px;padding:1px 7px;margin-right:6px;color:#fff;white-space:nowrap}
.badge.said{background:var(--said)}
.badge.seen{background:var(--seen)}
.badge.dug{background:var(--dug)}
.badge.guess{background:var(--guess)}
.badge.warn{background:var(--warn)}
@media (prefers-color-scheme:dark){.badge{color:#15171a}}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%;margin:10px 0;font-size:14px}
th,td{border:1px solid var(--line);padding:6px 9px;text-align:left;vertical-align:top}
th{background:var(--mark);font-weight:600;white-space:nowrap}
td{min-width:72px}
td.empty{color:var(--soft)}
blockquote{margin:8px 0;padding:8px 12px;background:var(--mark);border-radius:8px}
details{margin:8px 0}
summary{cursor:pointer;color:var(--soft);font-size:13px}
.evidence{border-left:3px solid var(--line);padding:2px 0 2px 12px;margin:8px 0}
.evidence .where{color:var(--soft);font-size:13px}
.choice{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:center;border-top:1px solid var(--line);margin-top:16px;padding-top:12px}
.choice input[type=text]{flex:1 1 240px;padding:5px 8px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink);font:inherit}
.answerbar{position:fixed;left:0;right:0;bottom:0;background:var(--card);border-top:1px solid var(--line);padding:10px 24px;display:flex;gap:10px;align-items:center}
.answerbar textarea{flex:1;height:44px;resize:none;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink);font:13px/1.5 ui-monospace,Menlo,monospace;padding:6px 8px}
.answerbar button{padding:6px 14px;border:1px solid var(--line);border-radius:6px;background:var(--mark);color:var(--ink);font:inherit;cursor:pointer}
.contents ol{margin:6px 0 0;padding-left:22px}
"""

CHOICE_SCRIPT = """
const cards=[...document.querySelectorAll('.decision')];
const answer=document.querySelector('#answer');
function line(){
  const picked=cards.map(card=>{
    const radio=card.querySelector('input[type=radio]:checked');
    const note=card.querySelector('input[type=text]').value.trim();
    if(!radio&&!note)return null;
    return card.dataset.number+'번 '+(radio?radio.value:'보인 것 밖')+(note?' ('+note+')':'');
  }).filter(Boolean);
  return picked.length?'지도 답: '+picked.join(' · '):'아직 고른 결정이 없다.';
}
function remembered(){try{return JSON.parse(localStorage.getItem(document.body.dataset.key)||'{}')}catch(error){return {}}}
function keep(){
  const state={};
  cards.forEach(card=>{
    const radio=card.querySelector('input[type=radio]:checked');
    state[card.dataset.number]={choice:radio?radio.value:'',note:card.querySelector('input[type=text]').value};
  });
  try{localStorage.setItem(document.body.dataset.key,JSON.stringify(state))}catch(error){}
  answer.value=line();
}
const state=remembered();
cards.forEach(card=>{
  const saved=state[card.dataset.number];
  if(saved){
    card.querySelectorAll('input[type=radio]').forEach(radio=>{radio.checked=radio.value===saved.choice});
    card.querySelector('input[type=text]').value=saved.note||'';
  }
  card.addEventListener('input',keep);
});
keep();
document.querySelector('#copy').addEventListener('click',()=>{answer.select();navigator.clipboard.writeText(answer.value)});
"""


class ReportShapeError(Exception):
    pass


def report_folder(chart_path):
    return os.path.join(os.path.dirname(os.path.abspath(chart_path)), REPORT_FOLDER)


def kept_path(chart_path):
    return os.path.join(report_folder(chart_path), KEPT_FILE)


def is_placeholder(row):
    return row[0].startswith(NOTHING) and not any(row[1:])


def tables_in(lines, sections, name):
    if name not in sections:
        return []
    return [size.table_at(lines, table_range) for table_range in size.table_ranges(lines, *sections[name])]


def records_with_column(tables, column):
    for header, rows in tables:
        if column in header:
            return [dict(zip(header, row)) for row in rows if len(row) == len(header) and not is_placeholder(row)]
    return []


def line_after(lines, mark):
    return next((line.strip()[len(mark):].strip() for line in lines if line.strip().startswith(mark)), "")


def bold_line(lines, name):
    return line_after(lines, f"**{name}**:")


def quoted_lines(lines, section_range):
    return [lines[index][1:].strip() for index in range(*section_range) if lines[index].startswith(">")]


def read_chart(chart_path):
    lines = size.read_lines(chart_path)
    sections = size.section_ranges(lines)
    size.require_sections(sections)
    decision_tables = tables_in(lines, sections, "남은 결정")
    path_tables = tables_in(lines, sections, "지나온 길")
    decided_tables = tables_in(lines, sections, "결정")
    return {
        "name": lines[0].partition(":")[2].strip() if lines and lines[0].startswith("#") else "",
        "drawn": line_after(lines, DRAWN_LINE),
        "now": bold_line(lines, "지금"),
        "next": bold_line(lines, "다음 걸음"),
        "goal": quoted_lines(lines, sections.get("목표", (0, 0))),
        "purpose": line_after(lines, PURPOSE_LINE),
        "decisions": records_with_column(decision_tables, "남은 결정"),
        "bases": {row["#"]: row for row in records_with_column(decision_tables, size.BASIS_COLUMNS[1])},
        "tasks": records_with_column(tables_in(lines, sections, "범위"), "할 일"),
        "made": records_with_column(tables_in(lines, sections, "결과물"), size.KIND_COLUMN),
        "turns": records_with_column(path_tables, "계기"),
        "abandoned": records_with_column(path_tables, "버린 까닭"),
        "chosen_by_user": records_with_column(decided_tables, "사용자의 말"),
        "chosen_by_agent": records_with_column(decided_tables, "까닭"),
        "documents": records_with_column(tables_in(lines, sections, "다른 문서"), "문서"),
    }


def log_lines(chart_path):
    log_path = os.path.join(os.path.dirname(os.path.abspath(chart_path)), LOG_FILE)
    if not os.path.exists(log_path):
        return []
    return [line.lstrip("- ").strip() for line in size.read_lines(log_path) if line.startswith("-")]


def mistakes_in_log(chart_path):
    return [line for line in log_lines(chart_path) if MISTAKE_MARK in line]


def failed_work_in_log(chart_path):
    return [line for line in log_lines(chart_path) if WORK_MARK in line and FAILED in line.partition(RESULT_ARROW)[2]]


def cause_documents(chart):
    found = []
    for row in chart["documents"]:
        for name in CAUSE_DOCUMENT.findall(" ".join(row.values())):
            if name not in found:
                found.append(name)
    return found


def numbered(prefix, items):
    return {f"{prefix}{position}": item for position, item in enumerate(items, start=1)}


def references(chart_path, chart):
    return {
        **numbered("T", chart["turns"]),
        **numbered("M", mistakes_in_log(chart_path)),
        **numbered("F", failed_work_in_log(chart_path)),
        **numbered("C", cause_documents(chart)),
    }


def kept_chart(chart_path):
    path = kept_path(chart_path)
    return read_chart(path) if os.path.exists(path) else None


def kept_tasks(chart_path):
    kept = kept_chart(chart_path)
    return None if kept is None else kept["tasks"]


def task_name(row):
    return row.get("할 일", "")


def keep_chart(chart_path):
    target = kept_path(chart_path)
    if os.path.exists(target):
        print("남겨 둔 지도가 이미 있다: " + target)
        return 0
    read_chart(chart_path)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copyfile(chart_path, target)
    print("지도를 남겨 두었다: " + target)
    return 0


def brief(chart_path):
    chart = read_chart(chart_path)
    print("# 남은 결정 (중간 보고서의 decisions 가 이 번호를 모두 가진다)")
    for row in chart["decisions"]:
        print(f"{row['#']}: {row.get('남은 결정', '')} — 임시 선택: {row.get('임시 선택', '')}")
    if not chart["decisions"]:
        print("없다")
    kept_rows = kept_tasks(chart_path)
    print("# 남겨 둔 지도의 할 일 (마무리 보고서의 tasks 가 이 번호를 모두 가진다)")
    if kept_rows is None:
        print("남겨 둔 지도가 없다: " + kept_path(chart_path))
    for name, row in numbered("K", kept_rows or []).items():
        print(f"{name}: {task_name(row)}")
    print("# 지금 지도의 할 일 (tasks 의 now 이거나 added 에 든다)")
    for name, row in numbered("N", chart["tasks"]).items():
        print(f"{name}: {task_name(row)} — {row.get('지금 위치', '')}")
    print("# 지나온 길 T, 기록의 실수 M, 기록에서 확인이 실패한 한 일 F, 원인 문서 C (hurdles 의 refs 이거나 passed_over 에 든다)")
    known = references(chart_path, chart)
    for name, item in known.items():
        print(f"{name}: {' | '.join(item.values()) if isinstance(item, dict) else item}")
    if not known:
        print("없다")
    return 0


def filled(value):
    return isinstance(value, str) and value.strip() != ""


def missing_fields(where, record, names):
    return [f"{where}의 {name} 이 비었다" for name in names if not filled(record.get(name))]


def not_one_of(where, record, name, allowed):
    if record.get(name) in allowed:
        return []
    return [f"{where}의 {name} 이 {', '.join(allowed)} 가운데 하나가 아니다"]


def label_of(option_name):
    found = OPTION_LABEL.match(option_name.strip()) if isinstance(option_name, str) else None
    return found.group(0) if found else None


def first_label_in(cell):
    found = OPTION_LABEL.search(cell)
    return found.group(0) if found else None


def evidence_problems(where, evidence):
    problems = not_one_of(where, evidence, "kind", EVIDENCE_KINDS) + missing_fields(where, evidence, ("says", "where"))
    if evidence.get("kind") == QUOTED and not any(mark in str(evidence.get("says", "")) for mark in size.QUOTE_MARKS):
        problems.append(f"{where}의 says 에 따옴표에 든 사용자의 말이 없다")
    return problems


def option_problems(where, option, criteria_count):
    problems = missing_fields(where, option, ("name", "origin", "first_step", "gain", "cost", "undo"))
    problems += not_one_of(where, option, "origin_kind", ORIGIN_KINDS)
    if filled(option.get("name")) and label_of(option["name"]) is None:
        problems.append(f"{where}의 name 이 '(가) …'처럼 이름표로 시작하지 않는다")
    parts = option.get("parts") or []
    if not parts:
        problems.append(f"{where}에 parts 가 없다")
    for position, part in enumerate(parts, start=1):
        part_where = f"{where} parts {position}"
        problems += missing_fields(part_where, part, ("part", "does")) + not_one_of(part_where, part, "state", PART_STATES)
    by_criteria = option.get("by_criteria") or []
    if len(by_criteria) != criteria_count or not all(filled(cell) for cell in by_criteria):
        problems.append(f"{where}의 by_criteria 가 criteria 의 수({criteria_count})만큼 차 있지 않다")
    evidence = option.get("evidence") or []
    if not evidence:
        problems.append(f"{where}에 evidence 가 없다")
    for position, one in enumerate(evidence, start=1):
        problems += evidence_problems(f"{where} evidence {position}", one)
    return problems


def labels_in(cell):
    found = []
    for label in OPTION_LABEL.finditer(cell):
        if label.group(0) not in found:
            found.append(label.group(0))
    return found


def label_problems(number, chart_row, labels):
    charted = labels_in(chart_row.get(OPTIONS_COLUMN, ""))
    problems = [f"지도의 남은 결정 {number}번 {OPTIONS_COLUMN} 칸의 {label} 이 재료의 options 에 없다" for label in charted if label not in labels]
    return problems + [f"결정 {number}번의 선택지 {label} 은 지도의 {OPTIONS_COLUMN} 칸에 없다" for label in labels if charted and label not in charted]


def decision_problems(decision, chart_row):
    number = decision.get("number")
    where = f"결정 {number}번"
    problems = missing_fields(where, decision, ("title", "split", "stake"))
    criteria = decision.get("criteria") or []
    if not criteria or not all(filled(one) for one in criteria):
        problems.append(f"{where}에 criteria 가 없다")
    options = decision.get("options") or []
    if len(options) < 2:
        problems.append(f"{where}의 options 가 둘보다 적다")
    for position, option in enumerate(options, start=1):
        problems += option_problems(f"{where} 선택지 {position}", option, len(criteria))
    labels = [label_of(option.get("name")) for option in options]
    if None not in labels:
        if len(set(labels)) != len(labels):
            problems.append(f"{where}의 선택지 이름표가 겹친다")
        problems += label_problems(number, chart_row, labels)
    return problems


def midway_problems(draft, chart):
    problems = missing_fields("재료", draft, ("summary",))
    chart_rows = {row["#"]: row for row in chart["decisions"]}
    decisions = draft.get("decisions") or []
    given = [str(decision.get("number")) for decision in decisions]
    problems += [f"지도의 남은 결정 {number}번이 재료의 decisions 에 없다" for number in chart_rows if number not in given]
    problems += [f"재료의 결정 {number}번은 지도의 남은 결정 표에 없다" for number in given if number not in chart_rows]
    for decision in decisions:
        if str(decision.get("number")) in chart_rows:
            problems += decision_problems(decision, chart_rows[str(decision["number"])])
    return problems


def hurdle_problems(draft, known):
    problems = []
    used = []
    for position, hurdle in enumerate(draft.get("hurdles") or [], start=1):
        where = f"어려움 {position}"
        problems += missing_fields(where, hurdle, ("title", "seen", "how")) + not_one_of(where, hurdle, "end", HURDLE_ENDS)
        used += hurdle.get("refs") or []
    for position, skipped in enumerate(draft.get("passed_over") or [], start=1):
        problems += missing_fields(f"passed_over {position}", skipped, ("ref", "why"))
        used.append(skipped.get("ref"))
    problems += [f"{name} 은 지도와 기록에 없는 번호다" for name in used if name not in known]
    problems += [f"{name} 이 hurdles 의 refs 에도 passed_over 에도 없다" for name in known if name not in used]
    return problems


def against_kept_problems(draft, kept_rows, now_names):
    kept_names = list(numbered("K", kept_rows))
    problems = not_one_of("purpose", draft.get("purpose") or {}, "change", PURPOSE_CHANGES)
    if (draft.get("purpose") or {}).get("change") == "바뀌었다":
        problems += missing_fields("purpose", draft["purpose"], ("note",))
    tasks = draft.get("tasks") or []
    told = [task.get("kept") for task in tasks]
    problems += [f"남겨 둔 지도의 할 일 {name} 이 tasks 에 없다" for name in kept_names if name not in told]
    problems += [f"tasks 의 {name} 이 두 번 이상 나온다" for name in set(told) if told.count(name) > 1]
    carried = []
    for task in tasks:
        where = f"tasks 의 {task.get('kept')}"
        if task.get("kept") not in kept_names:
            problems.append(f"{where} 은 남겨 둔 지도에 없는 번호다")
        problems += not_one_of(where, task, "change", TASK_CHANGES)
        dropped = task.get("change") == DROPPED
        if dropped != (task.get("now") is None):
            problems.append(f"{where} 은 change 가 '{DROPPED}'일 때만 now 가 null 이다")
        if task.get("now") is not None:
            carried.append(task["now"])
            if task["now"] not in now_names:
                problems.append(f"{where} 의 now 가 지금 지도에 없는 번호다")
        if task.get("change") != SAME:
            problems += missing_fields(where, task, ("note",))
    added = draft.get("added") or []
    for position, one in enumerate(added, start=1):
        problems += missing_fields(f"added {position}", one, ("now", "why"))
    told_new = [one.get("now") for one in added]
    problems += [f"지금 지도의 할 일 {name} 이 tasks 의 now 에도 added 에도 없다" for name in now_names if name not in carried + told_new]
    problems += [f"added 의 {name} 은 tasks 에 이미 있거나 지금 지도에 없는 번호다" for name in told_new if name in carried or name not in now_names]
    return problems


def closing_problems(draft, chart, chart_path):
    problems = missing_fields("재료", draft, ("summary", "verdict"))
    problems += hurdle_problems(draft, references(chart_path, chart))
    for position, belief in enumerate(draft.get("beliefs") or [], start=1):
        problems += missing_fields(f"beliefs {position}", belief, ("thought", "found", "basis"))
    kept_rows = kept_tasks(chart_path)
    if kept_rows is not None:
        problems += against_kept_problems(draft, kept_rows, list(numbered("N", chart["tasks"])))
    return problems


def problems_in(draft, chart, chart_path):
    if draft.get("kind") == MIDWAY:
        return midway_problems(draft, chart)
    if draft.get("kind") == CLOSING:
        return closing_problems(draft, chart, chart_path)
    return [f"재료의 kind 가 '{MIDWAY}'도 '{CLOSING}'도 아니다"]


def inline(text):
    escaped = html.escape(str(text))
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", escaped)


def tile(value, name):
    return f"<div class=\"tile\"><b>{html.escape(str(value))}</b><span>{html.escape(name)}</span></div>"


def html_table(header, rows):
    head = "".join(f"<th>{inline(cell)}</th>" for cell in header)
    body = "".join(
        "<tr>" + "".join(f"<td>{cell}</td>" if cell else "<td class=\"empty\">없다</td>" for cell in row) + "</tr>" for row in rows
    )
    return f"<div class=\"scroll\"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def records_table(records):
    if not records:
        return "<p class=\"meta\">없다</p>"
    header = list(records[0])
    return html_table(header, [[inline(record.get(name, "")) for name in header] for record in records])


def bullet_list(items):
    return "<ul>" + "".join(f"<li>{inline(item)}</li>" for item in items) + "</ul>" if items else "<p class=\"meta\">없다</p>"


def evidence_class(kind):
    return {"사용자의 말": "said", "실물": "seen", "조사": "dug", "짐작": "guess"}[kind]


def evidence_block(one):
    return (
        f"<div class=\"evidence\"><span class=\"badge {evidence_class(one['kind'])}\">{html.escape(one['kind'])}</span>"
        f"{inline(one['says'])}<div class=\"where\">{inline(one['where'])}</div></div>"
    )


def only_guessed(option):
    return all(one["kind"] == GUESS for one in option["evidence"])


def option_chips(option, advised, provisional):
    label = label_of(option["name"])
    chips = f"<span class=\"chip\">{html.escape(option['origin_kind'])}</span>"
    if label == advised:
        chips += "<span class=\"chip advised\">권고</span>"
    if label == provisional:
        chips += "<span class=\"chip provisional\">임시 선택</span>"
    if only_guessed(option):
        chips += "<span class=\"chip warn\">근거가 짐작뿐</span>"
    return chips


def parts_matrix(options):
    names = []
    for option in options:
        names += [part["part"] for part in option["parts"] if part["part"] not in names]
    rows = []
    for name in names:
        cells = []
        for option in options:
            part = next((part for part in option["parts"] if part["part"] == name), None)
            cells.append(f"<b>{html.escape(part['state'])}</b> {inline(part['does'])}" if part else "")
        rows.append([inline(name)] + cells)
    return html_table(["부분"] + [option["name"] for option in options], rows)


def decision_card(decision, chart_row, basis):
    options = decision["options"]
    number = str(decision["number"])
    provisional_cell = chart_row.get(size.PROVISIONAL_COLUMN, "")
    advised = first_label_in(chart_row.get("권고", ""))
    provisional = None if size.is_waiting(provisional_cell) else first_label_in(provisional_cell)
    names = [option["name"] for option in options]
    origins = "".join(
        f"<dt>{inline(option['name'])}</dt><dd>{option_chips(option, advised, provisional)}<br>{inline(option['origin'])}</dd>" for option in options
    )
    criteria_rows = [
        [inline(criterion)] + [inline(option["by_criteria"][position]) for option in options] for position, criterion in enumerate(decision["criteria"])
    ]
    trade_rows = [
        [title] + [inline(option.get(field, "")) for option in options]
        for title, field in (("첫 걸음", "first_step"), ("얻는 것", "gain"), ("잃는 것", "cost"), ("되돌리기", "undo"), ("직접 보는 법", "view"))
    ]
    evidence = "".join(f"<h3>{inline(option['name'])}</h3>" + "".join(evidence_block(one) for one in option["evidence"]) for option in options)
    basis_facts = (
        "".join(f"<dt>{html.escape(name)}</dt><dd>{inline(basis.get(name, ''))}</dd>" for name in size.BASIS_COLUMNS[1:]) if basis else ""
    )
    radios = "".join(
        f"<label><input type=\"radio\" name=\"decision-{html.escape(number)}\" value=\"{html.escape(label_of(name))}\"> {inline(name)}</label>" for name in names
    )
    return (
        f"<section class=\"card decision\" id=\"decision-{html.escape(number)}\" data-number=\"{html.escape(number)}\">"
        f"<h2>결정 {html.escape(number)}. {inline(decision['title'])}</h2>"
        f"<dl class=\"facts\"><dt>지도에 적힌 줄</dt><dd>{inline(chart_row.get('남은 결정', ''))}</dd>"
        f"<dt>무엇을 두고 갈리나</dt><dd>{inline(decision['split'])}</dd>"
        f"<dt>이 결정에 걸린 것</dt><dd>{inline(decision['stake'])}</dd>"
        f"</dl><h3>방향마다 어디서 나왔나</h3><dl class=\"facts\">{origins}</dl>"
        f"<h3>방향마다 무엇으로 이루어지나</h3>{parts_matrix(options)}"
        f"<h3>견줄 기준마다 어떻게 되나</h3>{html_table(['견줄 기준'] + names, criteria_rows)}"
        f"<h3>얻는 것과 잃는 것</h3>{html_table([''] + names, trade_rows)}"
        f"<h3>근거</h3><p class=\"meta\">근거마다 무엇에 기대는지가 붙어 있다. 짐작은 본 것이 아니고, 아래 줄이 무엇을 보면 알 수 있는지다.</p>{evidence}"
        f"<h3>agent 의 권고와 임시 선택</h3><dl class=\"facts\"><dt>권고</dt><dd>{inline(chart_row.get('권고', ''))}</dd>"
        f"<dt>임시 선택</dt><dd>{inline(provisional_cell)}</dd>{basis_facts}</dl>"
        f"<h3>아직 모르는 것</h3>{bullet_list(decision.get('unknown') or [])}"
        f"<div class=\"choice\"><b>고르기</b>{radios}<input type=\"text\" placeholder=\"까닭이나 여기 없는 길\"></div>"
        "</section>"
    )


def document_rows(chart):
    return records_table(chart["documents"])


def page_shell(title, body, script="", key=""):
    return (
        "<!DOCTYPE html><html lang=\"ko\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<title>{html.escape(title)}</title><style>{STYLE}</style></head>"
        f"<body data-key=\"{html.escape(key)}\"><main>{body}</main>" + (f"<script>{script}</script>" if script else "") + "</body></html>"
    )


def chart_header(kind, draft, chart):
    goal = "".join(f"<blockquote>{inline(line)}</blockquote>" for line in chart["goal"])
    return (
        f"<h1>{html.escape(kind)} 보고서: {html.escape(chart['name'])}</h1>"
        f"<p class=\"meta\">{html.escape(str(draft.get('date', '')))} · 지도 <code>CHART.md</code> 에서 만들었다</p>"
        f"<p class=\"lead\">{inline(draft['summary'])}</p>{goal}"
        f"<dl class=\"facts\"><dt>요청의 목적</dt><dd>{inline(chart['purpose'])}</dd>"
        f"<dt>지금</dt><dd>{inline(chart['now'])}</dd><dt>다음 걸음</dt><dd>{inline(chart['next'])}</dd></dl>"
    )


def midway_page(draft, chart):
    chart_rows = {row["#"]: row for row in chart["decisions"]}
    decisions = draft["decisions"]
    waiting = sum(1 for row in chart["decisions"] if size.is_waiting(row.get(size.PROVISIONAL_COLUMN, "")))
    guessed = sum(1 for basis in chart["bases"].values() if size.basis_kind(basis.get("근거의 종류", "")) == GUESS)
    tiles = (
        tile(len(decisions), "남은 결정")
        + tile(len(decisions) - waiting, "agent 가 임시로 고른 것")
        + tile(waiting, "답을 기다리는 것")
        + tile(guessed, "임시 선택의 근거가 짐작인 것")
    )
    contents = "".join(
        f"<li><a href=\"#decision-{html.escape(str(decision['number']))}\">{inline(decision['title'])}</a></li>"
        for decision in decisions
    )
    cards = "".join(decision_card(decision, chart_rows[str(decision["number"])], chart["bases"].get(str(decision["number"]))) for decision in decisions)
    body = (
        chart_header(MIDWAY, draft, chart)
        + f"<div class=\"tiles\">{tiles}</div>"
        + "<section class=\"card\"><h2>읽는 법</h2><p>결정마다 방향이 어디서 나왔는지, 무엇으로 이루어지는지, 견줄 기준마다 어떻게 되는지, "
        "그렇게 적은 근거가 무엇인지를 차례로 놓았다. 임시 선택은 agent 가 답을 기다리지 않고 권고를 골라 그 위에 다음 것을 만든 선택지이고, 사용자가 고른 것이 아니다. "
        "결정마다 아래에서 하나를 고르면 맨 아래에 답 한 줄이 만들어진다. 그 줄을 복사해 대화에 붙인다. 이 페이지는 아무것도 고치지 않는다.</p>"
        f"<div class=\"contents\"><ol>{contents}</ol></div></section>"
        + cards
        + f"<section class=\"card\"><h2>버린 길</h2>{records_table(chart['abandoned'])}</section>"
        + f"<section class=\"card\"><h2>더 깊이 볼 문서</h2>{document_rows(chart)}</section>"
        + "<div class=\"answerbar\"><b>대화에 붙일 답</b><textarea id=\"answer\" readonly></textarea><button id=\"copy\">복사</button></div>"
    )
    key = "chart-midway:" + chart["name"] + ":" + str(draft.get("date", ""))
    return page_shell(f"{MIDWAY} 보고서: {chart['name']}", body, CHOICE_SCRIPT, key)


def end_class(end):
    return {"풀었다": "said", "돌아갔다": "seen", "남았다": "warn"}[end]


def reference_block(name, known):
    item = known.get(name)
    if item is None:
        return f"<li>{html.escape(str(name))}</li>"
    text = " · ".join(f"{column}: {value}" for column, value in item.items()) if isinstance(item, dict) else item
    return f"<li><b>{html.escape(name)}</b> {inline(text)}</li>"


def hurdle_card(position, hurdle, known):
    refs = hurdle.get("refs") or []
    sources = f"<details><summary>지도와 기록의 어느 줄에서 왔나 ({len(refs)})</summary><ul>{''.join(reference_block(name, known) for name in refs)}</ul></details>" if refs else ""
    tried = f"<dt>해 본 것</dt><dd>{bullet_list(hurdle['tried'])}</dd>" if hurdle.get("tried") else ""
    cost = f"<dt>이 일로 달라진 것</dt><dd>{inline(hurdle['cost'])}</dd>" if filled(hurdle.get("cost")) else ""
    return (
        f"<section class=\"card\"><h2><span class=\"badge {end_class(hurdle['end'])}\">{html.escape(hurdle['end'])}</span>{position}. {inline(hurdle['title'])}</h2>"
        f"<dl class=\"facts\"><dt>무엇을 보고 알았나</dt><dd>{inline(hurdle['seen'])}</dd>{tried}"
        f"<dt>어떻게 됐나</dt><dd>{inline(hurdle['how'])}</dd>{cost}</dl>{sources}</section>"
    )


def against_kept_section(draft, chart, kept):
    kept_rows = None if kept is None else kept["tasks"]
    if kept_rows is None:
        return (
            "<section class=\"card\"><h2>처음 생각과 견주기</h2>"
            f"<p class=\"lead\">{inline(draft['verdict'])}</p>"
            "<p class=\"meta\">남겨 둔 지도가 없어 할 일을 하나씩 견주지 못했다. 방향이 바뀐 곳은 아래 지나온 길에 있다.</p>"
            f"<h3>지나온 길</h3>{records_table(chart['turns'])}</section>"
        )
    kept_by_name = numbered("K", kept_rows)
    now_by_name = numbered("N", chart["tasks"])
    rows = []
    for task in draft.get("tasks") or []:
        now = task_name(now_by_name[task["now"]]) if task.get("now") else ""
        badge = {"같다": "said", "바뀌었다": "seen", "뺐다": "warn"}[task["change"]]
        rows.append(
            [inline(task_name(kept_by_name[task["kept"]])), inline(now), f"<span class=\"badge {badge}\">{html.escape(task['change'])}</span>{inline(task.get('note') or '')}"]
        )
    for one in draft.get("added") or []:
        rows.append(["", inline(task_name(now_by_name[one["now"]])), f"<span class=\"badge dug\">새로 들었다</span>{inline(one['why'])}"])
    purpose = draft.get("purpose") or {}
    beliefs = [[inline(belief["thought"]), inline(belief["found"]), inline(belief["basis"])] for belief in draft.get("beliefs") or []]
    return (
        "<section class=\"card\"><h2>처음 생각과 견주기</h2>"
        f"<p class=\"lead\">{inline(draft['verdict'])}</p>"
        f"<p class=\"meta\">견준 지도는 {html.escape(kept['drawn'])} 에 남겨 둔 지도다. 그 뒤로 달라진 것만 견줬다.</p>"
        f"<dl class=\"facts\"><dt>남겨 둔 지도의 요청의 목적</dt><dd>{inline(kept['purpose'])}</dd>"
        f"<dt>지금</dt><dd><b>{html.escape(purpose.get('change', ''))}</b> {inline(purpose.get('note') or '')}</dd></dl>"
        f"<h3>할 일</h3>{html_table(['남겨 둔 지도의 할 일', '지금 지도의 할 일', '달라진 것'], rows)}"
        + (f"<h3>처음 생각과 해 보니 달랐던 것</h3>{html_table(['처음 생각', '해 보니', '어디서 봤나'], beliefs)}" if beliefs else "")
        + f"<h3>지나온 길</h3>{records_table(chart['turns'])}</section>"
    )


def count_of(items, field, value):
    return sum(1 for item in items if item.get(field) == value)


def closing_page(draft, chart, chart_path):
    known = references(chart_path, chart)
    kept = kept_chart(chart_path)
    kept_rows = None if kept is None else kept["tasks"]
    hurdles = draft.get("hurdles") or []
    tasks = draft.get("tasks") or []
    done = sum(1 for row in chart["tasks"] if row.get("지금 위치", "").startswith(DONE))
    drafts = sum(1 for row in chart["made"] if "draft" in row[size.KIND_COLUMN])
    tiles = tile(f"{done}/{len(chart['tasks'])}", "된 할 일") + tile(f"{len(chart['made']) - drafts}·{drafts}", "결과물 바탕·draft") + tile(len(chart["decisions"]), "남은 결정")
    tiles += "".join(tile(count_of(hurdles, "end", end), "어려움: " + end) for end in HURDLE_ENDS)
    if kept_rows is not None:
        tiles += "".join(tile(count_of(tasks, "change", change), "남겨 둔 할 일: " + change) for change in TASK_CHANGES)
        tiles += tile(len(draft.get("added") or []), "새로 든 할 일")
    tiles += tile(len(chart["turns"]), "방향이 바뀐 곳")
    passed = draft.get("passed_over") or []
    passed_html = (
        f"<details><summary>어려움으로 세지 않은 줄 ({len(passed)})</summary><ul>"
        + "".join(f"<li><b>{html.escape(str(one['ref']))}</b> {inline(one['why'])}</li>" for one in passed)
        + "</ul></details>"
        if passed
        else ""
    )
    body = (
        chart_header(CLOSING, draft, chart)
        + f"<div class=\"tiles\">{tiles}</div>"
        + "<section class=\"card\"><h2>어떻게 끝났나</h2>"
        f"<h3>할 일</h3>{records_table(chart['tasks'])}"
        f"<h3>만든 것과 믿을 수 있는 정도</h3>{records_table(chart['made'])}"
        f"<h3>남은 것</h3>{bullet_list(draft.get('left') or [])}</section>"
        + "<h2 style=\"margin-top:32px\">어려움과 푼 길</h2>"
        + ("".join(hurdle_card(position, hurdle, known) for position, hurdle in enumerate(hurdles, start=1)) or "<p class=\"meta\">없다</p>")
        + passed_html
        + against_kept_section(draft, chart, kept)
        + "<section class=\"card\"><h2>누가 무엇을 정했나</h2>"
        f"<h3>사용자의 선택</h3>{records_table(chart['chosen_by_user'])}"
        f"<h3>agent 의 결정</h3>{records_table(chart['chosen_by_agent'])}"
        f"<h3>버린 길</h3>{records_table(chart['abandoned'])}</section>"
        + f"<section class=\"card\"><h2>더 깊이 볼 문서</h2>{document_rows(chart)}</section>"
    )
    return page_shell(f"{CLOSING} 보고서: {chart['name']}", body)


def write_page(draft_path, chart_path):
    with open(draft_path, encoding="utf-8") as source:
        draft = json.load(source)
    chart = read_chart(chart_path)
    problems = problems_in(draft, chart, chart_path)
    if problems:
        print("\n".join(problems))
        return 2
    target = os.path.splitext(os.path.abspath(draft_path))[0] + ".html"
    content = midway_page(draft, chart) if draft["kind"] == MIDWAY else closing_page(draft, chart, chart_path)
    with open(target, "w", encoding="utf-8") as out:
        out.write(content)
    print(target)
    return 0


def main():
    parser = argparse.ArgumentParser(description="CHART.md 와 재료 파일에서 중간 보고서와 마무리 보고서를 만든다")
    commands = parser.add_subparsers(dest="command", required=True)
    kept = commands.add_parser("keep", help="남겨 둔 지도가 없으면 지금 지도를 남겨 둔 지도로 적는다")
    kept.add_argument("chart", help="CHART.md 의 경로")
    numbers = commands.add_parser("brief", help="재료 파일이 가리킬 번호를 찍는다")
    numbers.add_argument("chart", help="CHART.md 의 경로")
    page = commands.add_parser("page", help="재료 파일을 지도와 대 보고 같은 이름의 .html 을 쓴다")
    page.add_argument("draft", help="재료 파일(.json)의 경로")
    page.add_argument("chart", help="CHART.md 의 경로")
    arguments = parser.parse_args()
    try:
        if arguments.command == "keep":
            return keep_chart(arguments.chart)
        if arguments.command == "brief":
            return brief(arguments.chart)
        return write_page(arguments.draft, arguments.chart)
    except size.ChartShapeError as error:
        print(error)
        return 2


if __name__ == "__main__":
    sys.exit(main())
