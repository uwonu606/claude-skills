import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

DEPENDENCY_SECTION = "## 의존"
REQUEST_SECTION = "## 요청"
RESPONSE_LABEL = "**응답**"
HEADER_FIRST_CELL = "의존 skill"
REQUEST, RESPONSE, HEADING, ANYWHERE = "요청", "응답", "절", ""
PLACED_KINDS = (REQUEST, RESPONSE, HEADING)
BACKTICKED = re.compile(r"`([^`]+)`")
UNESCAPED_PIPE = re.compile(r"(?<!\\)\|")
SEPARATOR_CELL = re.compile(r":?-+:?")


@dataclass
class Requirement:
    kind: str
    name: str


@dataclass
class Dependency:
    dependent: str
    provider: str
    uses: str
    requirements: list


@dataclass
class Verdict:
    dependency: Dependency
    problems: list

    @property
    def passed(self):
        return not self.problems


def split_sections(markdown):
    inside, outside = [], []
    in_dependency_section = False
    for line in markdown.splitlines():
        if line.startswith("## "):
            in_dependency_section = line.strip() == DEPENDENCY_SECTION
        (inside if in_dependency_section else outside).append(line)
    return inside, "\n".join(outside)


def table_cells(line):
    return [cell.strip() for cell in UNESCAPED_PIPE.split(line.strip().strip("|"))]


def is_data_row(cells):
    if cells[0] == HEADER_FIRST_CELL:
        return False
    return not all(SEPARATOR_CELL.fullmatch(cell) for cell in cells)


def requirements_in(cell):
    found = []
    kind = ANYWHERE
    previous_end = 0
    for match in BACKTICKED.finditer(cell):
        words_before = cell[previous_end : match.start()].split()
        continues_a_list = words_before == [","]
        if not continues_a_list:
            kind = words_before[-1] if words_before and words_before[-1] in PLACED_KINDS else ANYWHERE
        found.append(Requirement(kind, match.group(1)))
        previous_end = match.end()
    return found


def dependencies_of(skill_dir):
    section_lines, _ = split_sections((skill_dir / "SKILL.md").read_text(encoding="utf-8"))
    found = []
    for line in section_lines:
        if not line.lstrip().startswith("|"):
            continue
        cells = table_cells(line)
        if not is_data_row(cells):
            continue
        provider_names = BACKTICKED.findall(cells[0])
        provider = provider_names[0] if provider_names else cells[0]
        rest = cells[1:]
        found.append(
            Dependency(
                dependent=skill_dir.name,
                provider=provider,
                uses=rest[0] if rest else "",
                requirements=[requirement for cell in rest for requirement in requirements_in(cell)],
            )
        )
    return found


def provided_sections(skill_dir):
    sections = []
    for path in sorted(skill_dir.rglob("*.md")):
        _, outside = split_sections(path.read_text(encoding="utf-8"))
        sections.extend(re.split(r"(?m)^(?=## )", outside))
    return sections


def is_request_section(section):
    return section.splitlines()[:1] == [REQUEST_SECTION]


def has_response_label(section):
    return any(line.startswith(RESPONSE_LABEL) for line in section.splitlines())


def is_path_like(name):
    return "." in name or "/" in name


def is_marked(name, text):
    escaped = re.escape(name)
    return re.search(rf"`{escaped}`|\*\*{escaped}\*\*", text) is not None


def is_heading(name, text):
    return re.search(rf"^#+ .*{re.escape(name)}", text, re.MULTILINE) is not None


def is_named_anywhere(name, text, provider_dir):
    if is_path_like(name):
        return name in text or (provider_dir / name).is_file()
    escaped = re.escape(name)
    label = re.escape(name.rstrip(":") + ":")
    marked_forms = [
        rf"`{escaped}`",
        rf"\*\*{escaped}\*\*",
        rf"<{escaped}>",
        rf'"{escaped}"',
        rf"^#+ .*{escaped}",
        rf"\|\s*{escaped}\s*(?=\|)",
        rf"(?:^|[\s·(\-]){label}",
    ]
    return re.search("|".join(marked_forms), text, re.MULTILINE) is not None


WHERE_TO_LOOK = {
    REQUEST: "'## 요청' 절에 백틱으로 적혀 있지 않다",
    RESPONSE: "응답을 내는 단계에 백틱이나 굵은 글씨로 적혀 있지 않다",
    HEADING: "제목에 없다",
    ANYWHERE: "의존 skill 의 글에 이름으로 적혀 있지 않다",
}


def is_provided(requirement, sections, provider_dir):
    if requirement.kind == REQUEST:
        return any(is_marked(requirement.name, section) for section in sections if is_request_section(section))
    if requirement.kind == RESPONSE:
        return any(is_marked(requirement.name, section) for section in sections if has_response_label(section))
    whole_text = "\n".join(sections)
    if requirement.kind == HEADING:
        return is_heading(requirement.name, whole_text)
    return is_named_anywhere(requirement.name, whole_text, provider_dir)


def judge(dependency, skills_root):
    provider_dir = skills_root / dependency.provider
    if not (provider_dir / "SKILL.md").is_file():
        return Verdict(dependency, [f"의존 skill 이 없다: {dependency.provider}"])
    if not dependency.requirements:
        return Verdict(dependency, ["판정할 이름이 없다: 요구하는 이름을 백틱으로 적는다"])
    sections = provided_sections(provider_dir)
    problems = []
    for kind, where in WHERE_TO_LOOK.items():
        missing = [
            requirement.name
            for requirement in dependency.requirements
            if requirement.kind == kind and not is_provided(requirement, sections, provider_dir)
        ]
        if missing:
            problems.append(f"{where}: {', '.join(missing)}")
    return Verdict(dependency, problems)


def all_dependencies(skills_root):
    found = []
    for skill_md in sorted(skills_root.glob("*/SKILL.md")):
        found.extend(dependencies_of(skill_md.parent))
    return found


def report_line(verdict):
    dependency = verdict.dependency
    head = f"{'통과' if verdict.passed else '실패'}  {dependency.dependent} → {dependency.provider}  {dependency.uses}"
    return head if verdict.passed else f"{head}\n      {'; '.join(verdict.problems)}"


def report(skills_root, skill):
    verdicts = [judge(dependency, skills_root) for dependency in all_dependencies(skills_root)]
    if skill is None:
        groups = [("모든 의존", verdicts)]
    else:
        groups = [
            (f"{skill} 에 기대는 skill 이 요구하는 것", [v for v in verdicts if v.dependency.provider == skill]),
            (f"{skill} 이 기대는 것", [v for v in verdicts if v.dependency.dependent == skill]),
        ]
    lines = []
    for title, group in groups:
        lines.append(f"{title}: {len(group)}")
        lines.extend(report_line(verdict) for verdict in group)
    shown = [verdict for _, group in groups for verdict in group]
    return "\n".join(lines), all(verdict.passed for verdict in shown)


def dependency_map(skills_root):
    skills = sorted(skill_md.parent.name for skill_md in skills_root.glob("*/SKILL.md"))
    uses_by_edge = {}
    for dependency in all_dependencies(skills_root):
        edge = (dependency.dependent, dependency.provider)
        uses = uses_by_edge.setdefault(edge, [])
        if dependency.uses not in uses:
            uses.append(dependency.uses)
    lines = [f"{dependent} → {provider}  {' · '.join(uses)}" for (dependent, provider), uses in sorted(uses_by_edge.items())]
    connected = {name for edge in uses_by_edge for name in edge}
    alone = [name for name in skills if name not in connected]
    lines.append(f"이어지지 않은 skill: {', '.join(alone) if alone else '없음'}")
    return "\n".join(lines)


def main(argv):
    parser = argparse.ArgumentParser(description="skill 의 '## 의존' 표가 요구한 이름이 의존 skill 의 글에 있는지 판정한다")
    parser.add_argument("skills_root", type=Path, help="skill 폴더들이 든 폴더")
    parser.add_argument("skill", nargs="?", help="이 skill 에 걸린 의존만 본다")
    parser.add_argument("--map", action="store_true", help="판정하지 않고 skill 끼리 이어진 것(배치도)을 한 줄씩 찍는다")
    arguments = parser.parse_args(argv)
    if not arguments.skills_root.is_dir():
        parser.error(f"폴더가 아니다: {arguments.skills_root}")
    if arguments.map:
        print(dependency_map(arguments.skills_root))
        return 0
    if arguments.skill and not (arguments.skills_root / arguments.skill / "SKILL.md").is_file():
        parser.error(f"skill 이 없다: {arguments.skill}")
    text, passed = report(arguments.skills_root, arguments.skill)
    print(text)
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
