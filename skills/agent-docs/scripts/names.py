import re
import sys
from pathlib import Path

PLACEHOLDER_ENDINGS = ("것", "곳", "쪽")
NAME_COLUMNS = ("낱말", "항목", "이름표", "절")
BACKTICKED = re.compile(r"`([^`\n]+)`")
BOLD = re.compile(r"\*\*([^*\n]+)\*\*")
HEADING = re.compile(r"^\s*#{2,} (?:\d+\. )?(.+?)\s*$")
LINE_LABEL = re.compile(r"^\s*(?:[-*]\s+|\d+\.\s+)?(?:\*\*)?([^:|`*\n]+?)(?:\*\*)?\s*:(?:\s|$)")
TRAILING_NOTE = re.compile(r"\s{2,}#.*$")


def ends_with_placeholder(name):
    return name.rstrip().endswith(PLACEHOLDER_ENDINGS)


def table_cells(line):
    return [cell.strip().strip("`*") for cell in line.strip().strip("|").split("|")]


def is_table_line(line):
    return line.lstrip().startswith("|")


def is_separator(cells):
    return all(set(cell) <= set("-: ") for cell in cells)


def names_in(markdown):
    found = []
    name_column_open = False
    previous_was_table = False
    fenced = False
    for number, line in enumerate(markdown.splitlines(), start=1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            previous_was_table = False
            continue
        if is_table_line(line):
            cells = table_cells(line)
            if not previous_was_table:
                found.extend((number, cell) for cell in cells)
                name_column_open = cells[0] in NAME_COLUMNS
            elif name_column_open and not is_separator(cells):
                found.append((number, cells[0]))
            previous_was_table = True
            if not fenced:
                found.extend((number, name) for name in BACKTICKED.findall(line))
            continue
        previous_was_table = False
        name_column_open = False
        heading = HEADING.match(TRAILING_NOTE.sub("", line))
        if heading:
            found.append((number, heading.group(1)))
        label = LINE_LABEL.match(line)
        if label:
            found.append((number, label.group(1).strip()))
        found.extend((number, name.strip()) for name in BOLD.findall(line))
        if not fenced:
            found.extend((number, name) for name in BACKTICKED.findall(line))
    return found


def placeholder_names(markdown):
    seen = set()
    for number, name in names_in(markdown):
        if ends_with_placeholder(name) and (number, name) not in seen:
            seen.add((number, name))
            yield number, name


def main(argv):
    if len(argv) != 2:
        print("usage: names.py <글이 든 폴더나 파일>", file=sys.stderr)
        return 2
    root = Path(argv[1])
    files = [root] if root.is_file() else sorted(root.rglob("*.md"))
    count = 0
    for path in files:
        for number, name in placeholder_names(path.read_text(encoding="utf-8")):
            print(f"{path}:{number}  {name}")
            count += 1
    print(f"종류를 말하지 않는 말로 끝난 이름: {count}")
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
