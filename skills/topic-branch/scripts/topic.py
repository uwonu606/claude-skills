import argparse
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

MAIN = "main"
WORKTREES = Path(".claude") / "worktrees"
DROPPED = "topic-dropped"
NAME = re.compile(r"[A-Za-z0-9._-]{1,64}")
TITLE = re.compile(r"[^:]+: \S.*")
TITLE_MAX_COLUMNS = 72
SENTENCE_ENDS = ".。．｡…"

DONE = 0
REFUSED = 1
CONFLICT = 2
MOVED_ONTO_MAIN = 3
LANDED_BUT_NOT_REMOVED = 4


class Refused(Exception):
    pass


def run(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def git(*args, cwd=None):
    done = run(*args, cwd=cwd)
    if done.returncode != 0:
        raise Refused(f"git {' '.join(args)}: {(done.stderr or done.stdout).strip()}")
    return done.stdout.strip()


def rebase_states(worktree):
    git_dir = Path(git("rev-parse", "--absolute-git-dir", cwd=worktree))
    return [state for state in (git_dir / "rebase-merge", git_dir / "rebase-apply") if state.exists()]


def branch_being_rebased(worktree):
    for state in rebase_states(worktree):
        head_name = state / "head-name"
        if head_name.exists():
            return head_name.read_text(encoding="utf-8").strip()
    return ""


def worktrees(cwd=None):
    found = []
    for block in git("worktree", "list", "--porcelain", cwd=cwd).split("\n\n"):
        fields = dict(line.split(" ", 1) for line in block.splitlines() if " " in line)
        path = Path(fields["worktree"])
        ref = fields.get("branch") or (branch_being_rebased(path) if path.exists() else "")
        found.append((path, ref.replace("refs/heads/", "", 1)))
    return found


def worktree_of(branch, cwd=None):
    for path, checked_out in worktrees(cwd):
        if checked_out == branch:
            return path
    return None


def required_worktree(branch, cwd=None):
    path = worktree_of(branch, cwd)
    if path is None:
        raise Refused(f"{branch} 를 checkout 한 worktree 가 없다")
    return path


def exists(ref, cwd=None):
    return run("rev-parse", "-q", "--verify", f"{ref}^{{commit}}", cwd=cwd).returncode == 0


def columns(text):
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def message_problems(message):
    lines = message.splitlines()
    title = lines[0] if lines else ""
    problems = []
    if not TITLE.fullmatch(title):
        problems.append("제목이 '<scope>: <설명>' 모양이 아니다")
    if columns(title) > TITLE_MAX_COLUMNS:
        problems.append(f"제목이 {columns(title)}칼럼이다({TITLE_MAX_COLUMNS}칼럼까지)")
    if title and title[-1] in SENTENCE_ENDS:
        problems.append("제목이 마침표로 끝난다")
    if len(lines) > 1 and lines[1].strip():
        problems.append("제목 다음 줄이 비어 있지 않다")
    if not any(line.strip() for line in lines[2:]):
        problems.append("본문이 없다")
    return problems


def refuse_while_rebasing(worktree):
    if rebase_states(worktree):
        raise Refused(
            f"{worktree} 에서 rebase 가 멈춰 있다. 충돌을 풀고 git add 와 git rebase --continue 를 한 뒤 다시 부른다"
        )


def commits_ahead_of_main(branch, cwd):
    return int(git("rev-list", "--count", f"{MAIN}..{branch}", cwd=cwd))


def open_work(name):
    if not NAME.fullmatch(name):
        raise Refused("이름은 영숫자·점·밑줄·하이픈으로 64자까지다")
    if not exists(MAIN):
        raise Refused(f"{MAIN} branch 가 없다")
    if exists(f"refs/heads/{name}"):
        raise Refused(f"{name} branch 가 이미 있다")
    primary = worktrees()[0][0]
    path = primary / WORKTREES / name
    if path.exists():
        raise Refused(f"{path} 가 이미 있다")
    git("worktree", "add", "-q", "-b", name, "--no-track", str(path), MAIN, cwd=primary)
    print(f"worktree {path}")
    print(f"branch {name} ({MAIN} {git('rev-parse', '--short', MAIN)} 에서)")
    upstream = f"origin/{MAIN}"
    if exists(upstream):
        missing = int(git("rev-list", "--count", f"{MAIN}..{upstream}"))
        if missing:
            print(f"알림: {upstream} 에 {MAIN} 에 없는 commit 이 {missing}개 있다")
    return DONE


def commit_as_one(branch, message):
    worktree = required_worktree(branch)
    refuse_while_rebasing(worktree)
    problems = message_problems(message)
    if problems:
        raise Refused("메시지를 고친다: " + "; ".join(problems))
    git("add", "-A", cwd=worktree)
    tree = git("write-tree", cwd=worktree)
    base = git("merge-base", MAIN, "HEAD", cwd=worktree)
    if tree == git("rev-parse", f"{base}^{{tree}}", cwd=worktree):
        raise Refused(f"{branch} 에 {MAIN} 과 다른 것이 없다")
    before = git("rev-parse", "HEAD", cwd=worktree)
    git("reset", "-q", "--soft", base, cwd=worktree)
    committed = subprocess.run(
        ["git", "commit", "-q", "-F", "-"], cwd=worktree, input=message, capture_output=True, text=True
    )
    if committed.returncode != 0:
        git("reset", "-q", "--soft", before, cwd=worktree)
        raise Refused(f"git commit: {(committed.stderr or committed.stdout).strip()}")
    if git("rev-parse", "HEAD^{tree}", cwd=worktree) != tree:
        raise Refused(f"commit 의 tree 가 모으기 전의 {tree} 와 다르다")
    print(f"commit {git('log', '-1', '--format=%h %s', cwd=worktree)}")
    print(f"tree {tree}")
    return DONE


def land(branch):
    if branch == MAIN:
        raise Refused(f"{MAIN} 은 들일 branch 가 아니다")
    worktree = required_worktree(branch)
    main_worktree = required_worktree(MAIN)
    refuse_while_rebasing(worktree)
    if git("status", "--porcelain", cwd=worktree):
        raise Refused("commit 하지 않은 변경이 있다. commit 으로 먼저 모은다")
    ahead = commits_ahead_of_main(branch, worktree)
    if ahead != 1:
        raise Refused(f"{MAIN} 에 없는 commit 이 {ahead}개다. commit 으로 하나로 모은 뒤 부른다")
    main_tip = git("rev-parse", MAIN, cwd=worktree)
    if git("merge-base", MAIN, branch, cwd=worktree) != main_tip:
        return move_onto_main(branch, worktree)
    git("merge", "-q", "--ff-only", branch, cwd=main_worktree)
    print(f"{MAIN} {git('log', '-1', '--format=%h %s', MAIN, cwd=main_worktree)}")
    for removal in (("worktree", "remove", str(worktree)), ("branch", "-q", "-d", branch)):
        removed = run(*removal, cwd=main_worktree)
        if removed.returncode != 0:
            print(f"들였다. 지우지 못했다: git {' '.join(removal)}: {removed.stderr.strip()}")
            return LANDED_BUT_NOT_REMOVED
    print(f"지움 worktree {worktree}, branch {branch}")
    return DONE


def move_onto_main(branch, worktree):
    moved_by = int(git("rev-list", "--count", f"{branch}..{MAIN}", cwd=worktree))
    rebased = run("rebase", MAIN, cwd=worktree)
    if rebased.returncode != 0:
        conflicted = git("diff", "--name-only", "--diff-filter=U", cwd=worktree)
        print(f"충돌: {MAIN} 이 commit {moved_by}개만큼 움직였고 같은 곳을 고쳤다")
        print(conflicted)
        print(f"{worktree} 에서 충돌을 풀고 git add 와 git rebase --continue 를 한다")
        print("그다음 이 작업의 확인을 다시 돌린 뒤 다시 부른다")
        return CONFLICT
    print(f"옮겨 붙임: {MAIN} 이 commit {moved_by}개만큼 움직여서 {branch} 의 commit 을 그 위로 옮겼다")
    print(f"아직 {MAIN} 에 들이지 않았다. 이 작업의 확인을 다시 돌린 뒤 다시 부른다")
    return MOVED_ONTO_MAIN


def write_changes_since_main(branch, worktree, cwd, patch):
    base = git("merge-base", MAIN, branch, cwd=cwd)
    if worktree is None:
        git("diff", "--binary", f"--output={patch}", base, branch, cwd=cwd)
        return
    git("add", "-A", cwd=worktree)
    git("diff", "--cached", "--binary", f"--output={patch}", base, cwd=worktree)


def drop(branch):
    if branch == MAIN:
        raise Refused(f"{MAIN} 은 버릴 branch 가 아니다")
    main_worktree = required_worktree(MAIN)
    if not exists(f"refs/heads/{branch}", cwd=main_worktree):
        raise Refused(f"{branch} branch 가 없다")
    worktree = worktree_of(branch, cwd=main_worktree)
    if worktree is not None and not worktree.exists():
        worktree = None
    if worktree is not None:
        refuse_while_rebasing(worktree)
    folder = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=main_worktree)) / DROPPED
    patch = folder / f"{branch}.patch"
    if patch.exists():
        raise Refused(f"{patch} 가 이미 있다. 옮기거나 지운 뒤 다시 부른다")
    folder.mkdir(exist_ok=True)
    write_changes_since_main(branch, worktree, main_worktree, patch)
    if patch.stat().st_size:
        print(f"남김 {patch}")
        print(f"되살리려면 새 worktree 에서 git apply {patch}")
    else:
        patch.unlink()
        print("남길 변경이 없다")
    if worktree is not None:
        git("worktree", "remove", "--force", str(worktree), cwd=main_worktree)
    git("worktree", "prune", cwd=main_worktree)
    git("branch", "-q", "-D", branch, cwd=main_worktree)
    print(f"지움 worktree {worktree or '없음'}, branch {branch}")
    return DONE


def list_branches():
    print("branch\tmain 에 없는 commit\tcommit 하지 않은 변경\tworktree")
    for branch in git("branch", "--format=%(refname:short)").splitlines():
        if branch == MAIN:
            continue
        worktree = worktree_of(branch)
        dirty = "없음"
        if worktree is not None and not worktree.exists():
            dirty = "폴더가 없다"
        elif worktree is not None and git("status", "--porcelain", cwd=worktree):
            dirty = "있음"
        print(f"{branch}\t{commits_ahead_of_main(branch, None)}\t{dirty}\t{worktree or '없음'}")
    return DONE


def main(argv=None):
    parser = argparse.ArgumentParser(description="작업 하나를 branch 에서 하고 main 에 commit 하나로 들인다")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("open", help="main 에서 worktree 와 branch 를 연다").add_argument("name")
    commands.add_parser(
        "commit", help="branch 의 모든 변경을 commit 하나로 모은다. 메시지는 stdin 으로 받는다"
    ).add_argument("branch")
    commands.add_parser("land", help="commit 하나를 main 에 들이고 worktree 와 branch 를 지운다").add_argument("branch")
    commands.add_parser(
        "drop", help="branch 의 변경을 patch 하나로 남기고 worktree 와 branch 를 지운다"
    ).add_argument("branch")
    commands.add_parser("list", help="main 이 아닌 branch 마다 남은 것을 보인다")
    args = parser.parse_args(argv)
    try:
        if args.command == "open":
            return open_work(args.name)
        if args.command == "commit":
            return commit_as_one(args.branch, sys.stdin.read())
        if args.command == "land":
            return land(args.branch)
        if args.command == "drop":
            return drop(args.branch)
        return list_branches()
    except Refused as refusal:
        print(f"거절: {refusal}", file=sys.stderr)
        return REFUSED


if __name__ == "__main__":
    sys.exit(main())
