import argparse
import re
import sys

SIZE_COLUMNS = ["날짜", "할 일", "남은 결정", "결과물 가운데 slop", "지도의 줄 수"]
VALUE_NAMES = ["할 일", "남은 결정", "slop", "줄 수"]
KIND_COLUMN = "바탕 여부"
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


def first_table(lines, section_range):
    table_range = first_table_range(lines, *section_range)
    if table_range is None:
        return [], []
    rows = [cells(lines[index]) for index in range(*table_range)]
    return rows[0], rows[2:]


def first_number(cell):
    found = re.search(r"\d[\d,]*", cell)
    return int(found.group().replace(",", "")) if found else None


def require_sections(sections):
    missing = [name for name in COUNTED_SECTIONS if name not in sections]
    if missing:
        raise ChartShapeError("지도에 이 절이 없다: " + ", ".join(missing))


def measure(lines, sections):
    _, todo_rows = first_table(lines, sections["범위"])
    _, decision_rows = first_table(lines, sections["남은 결정"])
    made_header, made_rows = first_table(lines, sections["결과물"])
    if KIND_COLUMN not in made_header:
        raise ChartShapeError("결과물 표에 이 칸이 없다: " + KIND_COLUMN)
    kind_column = made_header.index(KIND_COLUMN)
    slop_rows = [row for row in made_rows if "slop" in row[kind_column]]
    return [len(todo_rows), len(decision_rows), len(slop_rows), len(lines)]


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


def report(path):
    lines = read_lines(path)
    sections = section_ranges(lines)
    require_sections(sections)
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
    lines = read_lines(path)
    sections = section_ranges(lines)
    require_sections(sections)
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
