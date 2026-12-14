import argparse
import re
import sys

SIZE_COLUMNS = ["날짜", "할 일", "남은 결정", "결과물 가운데 draft", "지도의 줄 수"]
VALUE_NAMES = ["할 일", "남은 결정", "draft", "줄 수"]
KIND_COLUMN = "바탕 여부"
PROVISIONAL_COLUMN = "임시 선택"
WAITING = "없다"
BASIS_COLUMNS = ["#", "근거의 종류", "다시 만들 결과물", "드러나는 자리"]
BASIS_KINDS_IN_READING_ORDER = ["짐작", "실물", "사용자의 말"]
QUOTED_KIND = "사용자의 말"
QUOTE_MARKS = ('"', "“")
COUNTED_SECTIONS = ["남은 결정", "범위", "결과물", "크기"]
UNESCAPED_PIPE = re.compile(r"(?<!\\)\|")


class ChartShapeError(Exception):
    pass


def cells(row):
    return [cell.strip() for cell in UNESCAPED_PIPE.split(row.strip())[1:-1]]


def section_ranges(lines):
    starts = [index for index, line in enumerate(lines) if line.startswith("## ")]
    ends = starts[1:] + [len(lines)]
    return {lines[start][3:].strip(): (start + 1, end) for start, end in zip(starts, ends)}


def first_table_range(lines, start, end):
    table_start = next((index for index in range(start, end) if lines[index].startswith("|")), None)
    if table_start is None:
        return None
    table_end = table_start
    while table_end < end and lines[table_end].startswith("|"):
        table_end += 1
    return table_start, table_end


def table_ranges(lines, start, end):
    found = []
    table_range = first_table_range(lines, start, end)
    while table_range is not None:
        found.append(table_range)
        table_range = first_table_range(lines, table_range[1], end)
    return found


def table_at(lines, table_range):
    rows = [cells(lines[index]) for index in range(*table_range)]
    return rows[0], rows[2:]


def first_table(lines, section_range):
    table_range = first_table_range(lines, *section_range)
    if table_range is None:
        return [], []
    return table_at(lines, table_range)


def first_number(cell):
    found = re.search(r"\d[\d,]*", cell)
    return int(found.group().replace(",", "")) if found else None


def require_sections(sections):
    missing = [name for name in COUNTED_SECTIONS if name not in sections]
    if missing:
        raise ChartShapeError("지도에 이 절이 없다: " + ", ".join(missing))


def is_waiting(provisional_cell):
    return provisional_cell.startswith(WAITING)


def basis_kind(basis_cell):
    kind, _, detail = basis_cell.partition(":")
    kind = kind.strip()
    return kind if kind in BASIS_KINDS_IN_READING_ORDER and detail.strip() else None


def decision_problems(header, rows):
    provisional_at = header.index(PROVISIONAL_COLUMN)
    problems = []
    for row in rows:
        if len(row) != len(header):
            problems.append(f"남은 결정 표 {row[0]}번 줄의 칸 수가 표의 머리와 다르다")
            continue
        chosen = row[provisional_at]
        if not chosen:
            problems.append(f"남은 결정 표 {row[0]}번 줄의 {PROVISIONAL_COLUMN} 칸이 비었다")
        elif is_waiting(chosen) and not chosen.partition(":")[2].strip():
            problems.append(f"남은 결정 표 {row[0]}번 줄의 {PROVISIONAL_COLUMN} 칸이 '{WAITING}: <사용자의 답을 기다리는 까닭>'의 모양이 아니다")
    return problems


def basis_row_problems(row):
    number = row[0]
    if len(row) != len(BASIS_COLUMNS):
        return [f"임시 선택의 근거 표 {number}번 줄의 칸 수가 표의 머리와 다르다"]
    problems = []
    kind = basis_kind(row[1])
    if kind is None:
        expected = ", ".join(f"'{name}: …'" for name in BASIS_KINDS_IN_READING_ORDER)
        problems.append(f"임시 선택의 근거 표 {number}번 줄의 {BASIS_COLUMNS[1]} 칸이 {expected} 가운데 하나가 아니다")
    elif kind == QUOTED_KIND and not any(mark in row[1] for mark in QUOTE_MARKS):
        problems.append(f"임시 선택의 근거 표 {number}번 줄의 {QUOTED_KIND}이 따옴표 안에 없다")
    for name, cell in zip(BASIS_COLUMNS[2:], row[2:]):
        if not cell:
            problems.append(f"임시 선택의 근거 표 {number}번 줄의 {name} 칸이 비었다")
    return problems


def reading_rank(provisional_cell, basis_row):
    if is_waiting(provisional_cell):
        return len(BASIS_KINDS_IN_READING_ORDER)
    kind = basis_kind(basis_row[1]) if basis_row and len(basis_row) > 1 else None
    return BASIS_KINDS_IN_READING_ORDER.index(kind) if kind else None


def order_problems(decision_numbers, ranks, basis_numbers):
    known = [(number, rank) for number, rank in zip(decision_numbers, ranks) if rank is not None]
    problems = []
    if [rank for _, rank in known] != sorted(rank for _, rank in known):
        expected = ", ".join(BASIS_KINDS_IN_READING_ORDER + [f"{PROVISIONAL_COLUMN}이 없는 줄"])
        problems.append(f"남은 결정 표의 줄이 {expected}의 차례가 아니다")
    provisional_in_decision_order = [number for number in decision_numbers if number in basis_numbers]
    basis_in_known_order = [number for number in basis_numbers if number in decision_numbers]
    if provisional_in_decision_order != basis_in_known_order:
        problems.append("임시 선택의 근거 표의 줄 차례가 남은 결정 표와 다르다")
    return problems


def provisional_problems(lines, sections):
    ranges = table_ranges(lines, *sections["남은 결정"])
    if not ranges:
        return []
    header, rows = table_at(lines, ranges[0])
    if PROVISIONAL_COLUMN not in header:
        return ["남은 결정 표에 이 칸이 없다: " + PROVISIONAL_COLUMN]
    problems = decision_problems(header, rows)
    provisional_at = header.index(PROVISIONAL_COLUMN)
    complete_rows = [row for row in rows if len(row) == len(header) and row[provisional_at]]
    provisional_numbers = [row[0] for row in complete_rows if not is_waiting(row[provisional_at])]
    basis_header, basis_rows = table_at(lines, ranges[1]) if len(ranges) > 1 else (BASIS_COLUMNS, [])
    if basis_header != BASIS_COLUMNS:
        return problems + ["임시 선택의 근거 표의 칸이 양식과 다르다. 양식의 칸: " + " | ".join(BASIS_COLUMNS)]
    basis_by_number = {row[0]: row for row in basis_rows}
    for number in provisional_numbers:
        if number not in basis_by_number:
            problems.append(f"남은 결정 표 {number}번 줄에 임시 선택이 있는데 임시 선택의 근거 표에 {number}번 줄이 없다")
    for row in basis_rows:
        if row[0] not in provisional_numbers:
            problems.append(f"임시 선택의 근거 표 {row[0]}번 줄은 남은 결정 표에서 임시 선택이 있는 줄이 아니다")
        problems.extend(basis_row_problems(row))
    ranks = [reading_rank(row[provisional_at], basis_by_number.get(row[0])) for row in complete_rows]
    return problems + order_problems([row[0] for row in complete_rows], ranks, [row[0] for row in basis_rows])


def require_provisional_shape(lines, sections):
    problems = provisional_problems(lines, sections)
    if problems:
        raise ChartShapeError("\n".join(problems))


def measure(lines, sections):
    _, todo_rows = first_table(lines, sections["범위"])
    _, decision_rows = first_table(lines, sections["남은 결정"])
    made_header, made_rows = first_table(lines, sections["결과물"])
    return [len(todo_rows), len(decision_rows), len(draft_rows(made_header, made_rows)), len(lines)]


def draft_rows(made_header, made_rows):
    if not made_header:
        return []
    if KIND_COLUMN not in made_header:
        raise ChartShapeError("결과물 표에 이 칸이 없다: " + KIND_COLUMN)
    kind_column = made_header.index(KIND_COLUMN)
    return [row for row in made_rows if "draft" in row[kind_column]]


def size_table(lines, sections):
    table_range = first_table_range(lines, *sections["크기"])
    if table_range is None:
        raise ChartShapeError("크기 절에 표가 없다")
    header = cells(lines[table_range[0]])
    if header != SIZE_COLUMNS:
        raise ChartShapeError("크기 표의 칸이 양식과 다르다. 양식의 칸: " + " | ".join(SIZE_COLUMNS))
    first_row = table_range[0] + 2
    return first_row, table_range[1]


def row_values(row):
    return [first_number(cell) for cell in row[1:5]]


def described(values):
    return " · ".join(f"{name} {value}" for name, value in zip(VALUE_NAMES, values))


def grown(before, after):
    changes = [
        f"{name} {old} → {new}"
        for name, old, new in zip(VALUE_NAMES, before, after)
        if old is not None and new > old
    ]
    return ", ".join(changes) if changes else "없다"


def read_lines(path):
    with open(path, encoding="utf-8") as chart:
        text = chart.read()
    return text.split("\n")[:-1] if text.endswith("\n") else text.split("\n")


def write_lines(path, lines):
    with open(path, "w", encoding="utf-8") as chart:
        chart.write("\n".join(lines) + "\n")


def checked_chart(path):
    lines = read_lines(path)
    sections = section_ranges(lines)
    require_sections(sections)
    require_provisional_shape(lines, sections)
    return lines, sections


def report(path):
    lines, sections = checked_chart(path)
    first_row, table_end = size_table(lines, sections)
    now = measure(lines, sections)
    print("지금: " + described(now))
    if first_row == table_end:
        print("크기 표에 행이 없다")
        return 1
    last_row = cells(lines[table_end - 1])
    last = row_values(last_row)
    print(f"마지막 행({last_row[0]}): " + described(last))
    print("마지막 행보다 늘어난 값: " + grown(last, now))
    if last == now:
        print("마지막 행이 지금 지도와 같다")
        return 0
    print("마지막 행이 지금 지도와 다르다")
    return 1


def add_row(path, name):
    lines, sections = checked_chart(path)
    first_row, table_end = size_table(lines, sections)
    has_rows = first_row < table_end
    rewrites_last_row = has_rows and cells(lines[table_end - 1])[0] == name
    target = table_end - 1 if rewrites_last_row else table_end
    if not rewrites_last_row:
        lines.insert(target, "")
    values = measure(lines, sections)
    lines[target] = "| " + " | ".join([name] + [str(value) for value in values]) + " |"
    write_lines(path, lines)
    print(("고쳐 쓴 행: " if rewrites_last_row else "더한 행: ") + lines[target])
    if target == first_row:
        print("앞 행이 없다")
        return 0
    previous_row = cells(lines[target - 1])
    print(f"앞 행({previous_row[0]})보다 늘어난 값: " + grown(row_values(previous_row), values))
    return 0


def main():
    parser = argparse.ArgumentParser(description="CHART.md 의 크기를 재고 크기 표에 행을 더한다")
    parser.add_argument("chart", help="CHART.md 의 경로")
    parser.add_argument("--add", metavar="행 이름", help="이 이름으로 크기 표에 행을 더한다. 마지막 행의 이름과 같으면 그 행을 고쳐 쓴다")
    arguments = parser.parse_args()
    try:
        return add_row(arguments.chart, arguments.add) if arguments.add else report(arguments.chart)
    except ChartShapeError as error:
        print(error)
        return 2


if __name__ == "__main__":
    sys.exit(main())
