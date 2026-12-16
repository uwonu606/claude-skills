"""usage: terms.py <skills 폴더> [<낱말 표>]

둘 이상의 skill 이 용어 표에 정의한 낱말을 낱말 표와 대 본다. 낱말 표를 주지 않으면 references/shared-terms.md 를 읽는다.
고칠 줄이 있으면 종료 코드 1 이다.
"""
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

GLOSSARY_HEADER = ("낱말", "뜻")
DEPENDENCY_SECTION = "## 의존"
SHARED_SECTION = "## 여러 skill 이 정의한 낱말"
KNOWN_SECTION = "## 알고 둔 겹침"
TEXT_USE = "글"
DEFAULT_TABLE = Path(__file__).resolve().parent.parent / "references" / "shared-terms.md"
BACKTICKED = re.compile(r"`([^`]+)`")

UNCLASSIFIED = "가르지 않은 낱말"
STALE = "낡은 줄"
TWICE = "두 줄에 든 skill"
CONFLICT = "이어진 skill 의 다른 뜻"


@dataclass
class Problem:
    kind: str
    text: str


def table_cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_table_line(line):
    return line.lstrip().startswith("|")


def is_separator(cells):
    return all(cell and set(cell) <= set("-: ") for cell in cells)


def data_rows(lines):
    return [cells for cells in map(table_cells, filter(is_table_line, lines)) if not is_separator(cells)]


def section_lines(markdown, heading):
    inside = False
    found = []
    for line in markdown.splitlines():
        if line.startswith("## "):
            inside = line.strip() == heading
            continue
        if inside:
            found.append(line)
    return found


def glossary_terms(markdown):
    found = []
    in_glossary = False
    for number, line in enumerate(markdown.splitlines(), start=1):
        if not is_table_line(line):
            in_glossary = False
            continue
        cells = table_cells(line)
        if tuple(cells) == GLOSSARY_HEADER:
            in_glossary = True
        elif in_glossary and not is_separator(cells):
            found.append((cells[0].strip("`*"), number))
    return found


def definitions_in(skills_dir):
    places = defaultdict(dict)
    for skill_dir in sorted(path for path in skills_dir.iterdir() if (path / "SKILL.md").is_file()):
        for path in sorted(skill_dir.rglob("*.md")):
            for term, number in glossary_terms(path.read_text(encoding="utf-8")):
                places[term].setdefault(skill_dir.name, f"{path}:{number}")
    return places


def connections_in(skills_dir):
    neighbors = defaultdict(set)
    texts_read = []
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        reader = skill_md.parent.name
        rows = data_rows(section_lines(skill_md.read_text(encoding="utf-8"), DEPENDENCY_SECTION))
        for cells in rows[1:]:
            reads_text = len(cells) > 1 and cells[1].startswith(TEXT_USE)
            for provider in BACKTICKED.findall(cells[0]):
                neighbors[reader].add(provider)
                neighbors[provider].add(reader)
                if reads_text:
                    texts_read.append((reader, provider))
    connected = {frozenset((skill, neighbor)) for skill, others in neighbors.items() for neighbor in others}
    for reader, provider in texts_read:
        connected.update(frozenset((provider, neighbor)) for neighbor in neighbors[reader] if neighbor != provider)
    return connected


def meaning_rows(table_markdown):
    rows = defaultdict(list)
    for cells in data_rows(section_lines(table_markdown, SHARED_SECTION))[1:]:
        rows[cells[0].strip("`*")].append(BACKTICKED.findall(cells[-1]))
    return rows


def known_overlaps(table_markdown):
    return {
        (cells[0].strip("`*"), frozenset(BACKTICKED.findall(cells[1])))
        for cells in data_rows(section_lines(table_markdown, KNOWN_SECTION))[1:]
    }


def problems_in(skills_dir, table_path):
    places = definitions_in(skills_dir)
    connected = connections_in(skills_dir)
    table_markdown = table_path.read_text(encoding="utf-8")
    rows = meaning_rows(table_markdown)
    known = known_overlaps(table_markdown)
    shared = {term: skills for term, skills in places.items() if len(skills) > 1}
    found = []
    conflicts = set()
    for term in sorted(set(shared) | set(rows)):
        defining = shared.get(term, {})
        listed = [skill for row in rows.get(term, []) for skill in row]
        for skill, place in defining.items():
            if skill not in listed:
                found.append(Problem(UNCLASSIFIED, f"{place}  {term} — 낱말 표에 `{skill}` 의 줄이 없다"))
        for skill in sorted(set(listed)):
            if skill not in defining:
                found.append(Problem(STALE, f"{table_path}  {term} — `{skill}` 은 이 낱말을 용어 표에 정의하지 않거나 혼자 정의한다"))
            elif listed.count(skill) > 1:
                found.append(Problem(TWICE, f"{table_path}  {term} — `{skill}` 이 뜻이 다른 두 줄에 있다"))
        for one_row, other_row in combinations(rows.get(term, []), 2):
            for one in one_row:
                for other in other_row:
                    pair = frozenset((one, other))
                    if one in defining and other in defining and pair in connected:
                        conflicts.add((term, pair))
    for term, pair in sorted(conflicts - known, key=lambda item: (item[0], sorted(item[1]))):
        names = ", ".join(f"`{skill}`" for skill in sorted(pair))
        found.append(Problem(CONFLICT, f"{table_path}  {term} — 의존으로 이어진 {names} 이 다른 뜻으로 쓴다"))
    for term, pair in sorted(known - conflicts, key=lambda item: (item[0], sorted(item[1]))):
        names = ", ".join(f"`{skill}`" for skill in sorted(pair))
        found.append(Problem(STALE, f"{table_path}  {term} — 알고 둔 겹침 {names} 이 지금은 없다"))
    return found


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    skills_dir = Path(argv[1])
    table_path = Path(argv[2]) if len(argv) == 3 else DEFAULT_TABLE
    found = problems_in(skills_dir, table_path)
    for problem in found:
        print(f"{problem.kind}  {problem.text}")
    shared_count = sum(1 for skills in definitions_in(skills_dir).values() if len(skills) > 1)
    known_count = len(known_overlaps(table_path.read_text(encoding="utf-8")))
    print(f"여러 skill 이 정의한 낱말: {shared_count}, 알고 둔 겹침: {known_count}, 고칠 줄: {len(found)}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
