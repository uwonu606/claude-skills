import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "topic.py"
GOOD_MESSAGE = "greeting: 인사말을 바꾼다\n\n처음 보는 사람에게 맞는 말이 아니어서 바꿨다.\n"


def git(cwd, *args):
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {done.stderr}")
    return done.stdout.strip()


def topic(cwd, *args, message=None):
    return subprocess.run(
        [sys.executable, "-I", "-B", str(SCRIPT), *args], cwd=cwd, input=message, capture_output=True, text=True
    )


class TopicTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.repo = Path(self.temp.name).resolve() / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.name", "tester")
        git(self.repo, "config", "user.email", "tester@example.invalid")
        git(self.repo, "config", "commit.gpgsign", "false")
        self.write(self.repo, "a.txt", "one\ntwo\nthree\n")
        self.write(self.repo, "b.txt", "bee\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "base: 처음 상태를 둔다\n\n시험의 바탕이다.")

    def tearDown(self):
        self.temp.cleanup()

    def write(self, root, name, text):
        (root / name).write_text(text, encoding="utf-8")

    def opened(self, name="greeting"):
        done = topic(self.repo, "open", name)
        self.assertEqual(done.returncode, 0, done.stderr)
        return self.repo / ".claude" / "worktrees" / name

    def committed(self, name="greeting", file_name="a.txt", text="ONE\ntwo\nthree\n"):
        worktree = self.opened(name)
        self.write(worktree, file_name, text)
        done = topic(self.repo, "commit", name, message=GOOD_MESSAGE)
        self.assertEqual(done.returncode, 0, done.stderr)
        return worktree

    def move_main(self, file_name, text):
        self.write(self.repo, file_name, text)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "other: 다른 대화가 고친다\n\n그사이 main 이 움직인다.")

    def test_open_creates_worktree_and_untracked_branch_from_main(self):
        worktree = self.opened()
        self.assertEqual(git(worktree, "branch", "--show-current"), "greeting")
        self.assertEqual(git(worktree, "rev-parse", "HEAD"), git(self.repo, "rev-parse", "main"))
        upstream = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "greeting@{upstream}"], cwd=self.repo, capture_output=True
        )
        self.assertNotEqual(upstream.returncode, 0)

    def test_open_from_inside_a_worktree_places_the_new_one_under_the_primary(self):
        first = self.opened("first")
        done = topic(first, "open", "second")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertTrue((self.repo / ".claude" / "worktrees" / "second").is_dir())

    def test_open_refuses_a_bad_name_and_an_existing_branch(self):
        self.assertEqual(topic(self.repo, "open", "has space").returncode, 1)
        self.opened()
        again = topic(self.repo, "open", "greeting")
        self.assertEqual(again.returncode, 1)
        self.assertIn("이미 있다", again.stderr)

    def test_open_tells_when_origin_main_has_commits_main_lacks(self):
        self.move_main("b.txt", "bee two\n")
        newer = git(self.repo, "rev-parse", "HEAD")
        git(self.repo, "reset", "-q", "--hard", "HEAD~1")
        git(self.repo, "update-ref", "refs/remotes/origin/main", newer)
        done = topic(self.repo, "open", "greeting")
        self.assertIn("origin/main 에 main 에 없는 commit 이 1개", done.stdout)

    def test_commit_gathers_earlier_commits_and_uncommitted_changes_into_one(self):
        worktree = self.opened()
        self.write(worktree, "a.txt", "ONE\ntwo\nthree\n")
        git(worktree, "commit", "-q", "-am", "wip")
        self.write(worktree, "b.txt", "BEE\n")
        git(worktree, "commit", "-q", "-am", "wip 2")
        self.write(worktree, "c.txt", "new\n")
        git(worktree, "add", "-A")
        expected_tree = git(worktree, "write-tree")
        git(worktree, "reset", "-q")
        done = topic(self.repo, "commit", "greeting", message=GOOD_MESSAGE)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(git(worktree, "rev-list", "--count", "main..HEAD"), "1")
        self.assertEqual(git(worktree, "rev-parse", "HEAD^{tree}"), expected_tree)
        self.assertEqual(git(worktree, "status", "--porcelain"), "")
        self.assertEqual(git(worktree, "log", "-1", "--format=%s"), "greeting: 인사말을 바꾼다")
        self.assertIn(expected_tree, done.stdout)

    def test_commit_again_after_more_changes_still_leaves_one(self):
        worktree = self.committed()
        self.write(worktree, "b.txt", "BEE\n")
        done = topic(self.repo, "commit", "greeting", message=GOOD_MESSAGE)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(git(worktree, "rev-list", "--count", "main..HEAD"), "1")
        self.assertEqual(git(worktree, "show", "HEAD:b.txt"), "BEE")

    def test_commit_refuses_messages_that_break_the_rules_and_changes_nothing(self):
        worktree = self.opened()
        self.write(worktree, "a.txt", "ONE\ntwo\nthree\n")
        broken = {
            "인사말을 바꾼다\n\n본문.\n": "모양이 아니다",
            "greeting: 인사말을 바꾼다.\n\n본문.\n": "마침표",
            "greeting: 인사말을 바꾼다\n": "본문이 없다",
            "greeting: 인사말을 바꾼다\n본문.\n": "비어 있지 않다",
            "greeting: " + "가" * 32 + "\n\n본문.\n": "칼럼",
        }
        for text, expected in broken.items():
            done = topic(self.repo, "commit", "greeting", message=text)
            self.assertEqual(done.returncode, 1, text)
            self.assertIn(expected, done.stderr)
        self.assertEqual(git(worktree, "rev-list", "--count", "main..HEAD"), "0")
        self.assertEqual(git(worktree, "status", "--porcelain"), "M a.txt")

    def test_commit_accepts_a_title_of_exactly_72_columns(self):
        worktree = self.opened()
        self.write(worktree, "a.txt", "ONE\ntwo\nthree\n")
        widest = "greeting: " + "가" * 31 + "\n\n본문.\n"
        self.assertEqual(topic(self.repo, "commit", "greeting", message=widest).returncode, 0)

    def test_commit_refuses_when_nothing_differs_from_main(self):
        self.opened()
        done = topic(self.repo, "commit", "greeting", message=GOOD_MESSAGE)
        self.assertEqual(done.returncode, 1)
        self.assertIn("다른 것이 없다", done.stderr)

    def test_commit_restores_earlier_commits_when_a_hook_rejects(self):
        worktree = self.opened()
        self.write(worktree, "a.txt", "ONE\ntwo\nthree\n")
        git(worktree, "commit", "-q", "-am", "wip")
        earlier = git(worktree, "rev-parse", "HEAD")
        hook = self.repo / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)
        done = topic(self.repo, "commit", "greeting", message=GOOD_MESSAGE)
        self.assertEqual(done.returncode, 1)
        self.assertEqual(git(worktree, "rev-parse", "HEAD"), earlier)

    def test_land_fast_forwards_main_and_removes_worktree_and_branch(self):
        worktree = self.committed()
        commit = git(worktree, "rev-parse", "HEAD")
        done = topic(worktree, "land", "greeting")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(git(self.repo, "rev-parse", "main"), commit)
        self.assertEqual(git(self.repo, "rev-list", "--count", "--merges", "main"), "0")
        self.assertFalse(worktree.exists())
        self.assertEqual(git(self.repo, "branch", "--list", "greeting"), "")
        self.assertEqual((self.repo / "a.txt").read_text(encoding="utf-8"), "ONE\ntwo\nthree\n")

    def test_land_refuses_uncommitted_changes_and_keeps_everything(self):
        worktree = self.committed()
        self.write(worktree, "b.txt", "BEE\n")
        main_before = git(self.repo, "rev-parse", "main")
        done = topic(self.repo, "land", "greeting")
        self.assertEqual(done.returncode, 1)
        self.assertIn("commit 하지 않은 변경", done.stderr)
        self.assertTrue(worktree.exists())
        self.assertEqual(git(self.repo, "rev-parse", "main"), main_before)

    def test_land_refuses_untracked_files(self):
        worktree = self.committed()
        self.write(worktree, "note.txt", "아직 넣지 않은 파일\n")
        self.assertEqual(topic(self.repo, "land", "greeting").returncode, 1)
        self.assertTrue((worktree / "note.txt").exists())

    def test_land_refuses_when_commits_are_not_exactly_one(self):
        worktree = self.opened()
        self.assertIn("0개", topic(self.repo, "land", "greeting").stderr)
        for text in ("ONE\ntwo\nthree\n", "ONE\nTWO\nthree\n"):
            self.write(worktree, "a.txt", text)
            git(worktree, "commit", "-q", "-am", "wip")
        done = topic(self.repo, "land", "greeting")
        self.assertEqual(done.returncode, 1)
        self.assertIn("2개", done.stderr)

    def test_land_moves_the_commit_onto_a_moved_main_and_waits_for_a_second_call(self):
        worktree = self.committed()
        self.move_main("b.txt", "bee two\n")
        moved_main = git(self.repo, "rev-parse", "main")
        first = topic(self.repo, "land", "greeting")
        self.assertEqual(first.returncode, 3, first.stderr)
        self.assertIn("옮겨 붙임", first.stdout)
        self.assertEqual(git(self.repo, "rev-parse", "main"), moved_main)
        self.assertEqual(git(worktree, "rev-parse", "HEAD~1"), moved_main)
        self.assertTrue(worktree.exists())
        second = topic(self.repo, "land", "greeting")
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(git(self.repo, "rev-list", "--count", "--merges", "main"), "0")
        self.assertEqual(git(self.repo, "log", "--format=%s", "main").splitlines()[:2],
                         ["greeting: 인사말을 바꾼다", "other: 다른 대화가 고친다"])
        self.assertFalse(worktree.exists())

    def test_land_stops_on_a_conflict_and_lands_after_it_is_resolved(self):
        worktree = self.committed()
        self.move_main("a.txt", "uno\ntwo\nthree\n")
        stopped = topic(self.repo, "land", "greeting")
        self.assertEqual(stopped.returncode, 2, stopped.stderr)
        self.assertIn("a.txt", stopped.stdout)
        self.assertTrue(worktree.exists())
        waiting = topic(self.repo, "land", "greeting")
        self.assertEqual(waiting.returncode, 1)
        self.assertIn("rebase 가 멈춰 있다", waiting.stderr)
        self.write(worktree, "a.txt", "UNO\ntwo\nthree\n")
        git(worktree, "add", "a.txt")
        git(worktree, "-c", "core.editor=true", "rebase", "--continue")
        landed = topic(self.repo, "land", "greeting")
        self.assertEqual(landed.returncode, 0, landed.stderr)
        self.assertEqual((self.repo / "a.txt").read_text(encoding="utf-8"), "UNO\ntwo\nthree\n")

    def test_land_tells_when_it_landed_but_could_not_remove(self):
        worktree = self.committed()
        git(self.repo, "worktree", "lock", str(worktree))
        done = topic(self.repo, "land", "greeting")
        self.assertEqual(done.returncode, 4, done.stderr)
        self.assertIn("들였다. 지우지 못했다", done.stdout)
        self.assertEqual(git(self.repo, "log", "-1", "--format=%s", "main"), "greeting: 인사말을 바꾼다")
        self.assertTrue(worktree.exists())

    def test_list_survives_a_worktree_whose_folder_is_gone(self):
        worktree = self.opened()
        shutil.rmtree(worktree)
        self.assertEqual(topic(self.repo, "list").returncode, 0)

    def test_land_refuses_main_itself(self):
        self.assertEqual(topic(self.repo, "land", "main").returncode, 1)

    def test_list_shows_what_each_branch_still_holds(self):
        self.committed("done-work")
        dirty = self.opened("half-work")
        self.write(dirty, "b.txt", "BEE\n")
        git(self.repo, "branch", "no-worktree")
        rows = {line.split("\t")[0]: line.split("\t")[1:] for line in topic(self.repo, "list").stdout.splitlines()[1:]}
        self.assertEqual(rows["done-work"][:2], ["1", "없음"])
        self.assertEqual(rows["half-work"][:2], ["0", "있음"])
        self.assertEqual(rows["no-worktree"], ["0", "없음", "없음"])
        self.assertNotIn("main", rows)

    def dropped_patch(self, name):
        return self.repo / ".git" / "topic-dropped" / f"{name}.patch"

    def test_drop_keeps_committed_uncommitted_and_new_files_in_one_patch(self):
        worktree = self.committed()
        self.write(worktree, "b.txt", "BEE\n")
        self.write(worktree, "new.txt", "fresh\n")
        done = topic(self.repo, "drop", "greeting")
        self.assertEqual(done.returncode, 0, done.stderr)
        patch = self.dropped_patch("greeting")
        self.assertIn(f"남김 {patch}", done.stdout)
        self.assertFalse(worktree.exists())
        self.assertEqual(git(self.repo, "branch", "--list", "greeting"), "")
        git(self.repo, "apply", str(patch))
        self.assertEqual((self.repo / "a.txt").read_text(encoding="utf-8"), "ONE\ntwo\nthree\n")
        self.assertEqual((self.repo / "b.txt").read_text(encoding="utf-8"), "BEE\n")
        self.assertEqual((self.repo / "new.txt").read_text(encoding="utf-8"), "fresh\n")

    def test_drop_writes_no_patch_when_nothing_changed(self):
        worktree = self.opened()
        done = topic(self.repo, "drop", "greeting")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("남길 변경이 없다", done.stdout)
        self.assertFalse(self.dropped_patch("greeting").exists())
        self.assertFalse(worktree.exists())

    def test_drop_refuses_to_overwrite_an_earlier_patch_and_keeps_the_work(self):
        self.committed()
        self.assertEqual(topic(self.repo, "drop", "greeting").returncode, 0)
        worktree = self.committed()
        done = topic(self.repo, "drop", "greeting")
        self.assertEqual(done.returncode, 1)
        self.assertIn("이미 있다", done.stderr)
        self.assertTrue(worktree.exists())

    def test_drop_keeps_the_commits_of_a_branch_whose_folder_is_gone(self):
        worktree = self.committed()
        shutil.rmtree(worktree)
        done = topic(self.repo, "drop", "greeting")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("ONE", self.dropped_patch("greeting").read_text(encoding="utf-8"))
        self.assertEqual(git(self.repo, "branch", "--list", "greeting"), "")

    def test_drop_keeps_bytes_that_are_not_text(self):
        worktree = self.opened()
        (worktree / "blob.bin").write_bytes(bytes([0, 255, 254, 10, 13, 128]))
        done = topic(self.repo, "drop", "greeting")
        self.assertEqual(done.returncode, 0, done.stderr)
        git(self.repo, "apply", str(self.dropped_patch("greeting")))
        self.assertEqual((self.repo / "blob.bin").read_bytes(), bytes([0, 255, 254, 10, 13, 128]))

    def test_drop_refuses_main_and_unknown_branches(self):
        self.assertEqual(topic(self.repo, "drop", "main").returncode, 1)
        self.assertEqual(topic(self.repo, "drop", "nothing").returncode, 1)


if __name__ == "__main__":
    unittest.main()
