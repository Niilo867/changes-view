import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from changes_view import collect as c


class RepoCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        self.root.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "core.autocrlf", "false")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True,
                              capture_output=True, text=True, encoding="utf-8").stdout.strip()

    def write(self, path, text):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))

    def commit(self, msg):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def files(self, spec=None, cwd=None):
        self.change = c.collect(cwd or self.root, spec)
        return {f["path"]: f for f in self.change["files"]}


class CollectTest(RepoCase):
    def test_worktree_changed_staged_new_deleted(self):
        self.write("a.txt", "one\ntwo\n")
        self.write("b.txt", "b\n")
        self.write("s.txt", "old\n")
        self.commit("start")
        self.write("a.txt", "one\nthree\n")
        self.write("s.txt", "new\n")
        self.git("add", "s.txt")
        self.write("new ü.txt", "Grüße\n")
        (self.root / "b.txt").unlink()
        f = self.files()
        self.assertEqual({k: v["status"] for k, v in f.items()},
                         {"a.txt": "changed", "s.txt": "changed", "new ü.txt": "new", "b.txt": "deleted"})
        self.assertEqual(f["a.txt"]["hunks"][0]["lines"],
                         [[" ", 1, 1, "one"], ["-", 2, None, "two"], ["+", None, 2, "three"]])
        self.assertEqual(f["new ü.txt"]["hunks"][0]["lines"], [["+", None, 1, "Grüße"]])
        self.assertEqual((f["a.txt"]["added"], f["a.txt"]["deleted"]), (1, 1))

    def test_clean_repo_falls_back_to_last_commit(self):
        self.write("a.txt", "1\n")
        self.commit("first")
        self.write("a.txt", "2\n")
        self.commit("second\n\nbecause it was needed")
        self.assertEqual(list(self.files()), ["a.txt"])
        self.assertEqual(self.change["commits"][0]["subject"], "second")
        self.assertIn("needed", self.change["commits"][0]["body"])

    def test_root_commit(self):
        self.write("a.txt", "1\n")
        self.assertEqual(self.files(self.commit("first"))["a.txt"]["status"], "new")

    def test_repo_without_commits(self):
        self.write("a.txt", "1\n")
        self.write("b.txt", "1\n")
        self.git("add", "b.txt")
        self.assertEqual(set(self.files()), {"a.txt", "b.txt"})

    def test_rename(self):
        self.write("old.txt", "x\n" * 30)
        self.commit("a")
        self.git("mv", "old.txt", "new.txt")
        f = self.files()["new.txt"]
        self.assertEqual((f["status"], f["old_path"]), ("renamed", "old.txt"))

    def test_branch_range_shows_only_branch_changes(self):
        self.write("a.txt", "1\n")
        self.commit("a")
        self.git("switch", "-qc", "feature")
        self.write("f.txt", "f\n")
        self.commit("f")
        self.git("switch", "-q", "main")
        self.write("m.txt", "m\n")
        self.commit("m")
        self.assertEqual(list(self.files("main..feature")), ["f.txt"])
        self.assertEqual([x["subject"] for x in self.change["commits"]], ["f"])

    def test_binary_and_lockfile_only_by_name(self):
        self.write("a.txt", "1\n")
        self.commit("a")
        self.write("image.png", b"\x89PNG\x00\x01")
        self.write("package-lock.json", "{}\n")
        f = self.files()
        for name in ("image.png", "package-lock.json"):
            self.assertTrue(f[name]["hidden"])
            self.assertEqual(f[name]["hunks"], [])

    def test_secrets_never_leave_git(self):
        self.write("a.txt", "1\n")
        self.write("old.env", "x\n")
        self.write("id_rsa", "SECRET123\n" * 20)
        self.commit("a")
        self.write(".env", "TOKEN=SECRET123\n")
        self.write("conf/.env.local", "TOKEN=SECRET123\n")
        self.write("server.KEY", "SECRET123\n")
        self.git("mv", "id_rsa", "harmless.txt")
        self.write("harmless.txt", "SECRET123\n" * 21)
        self.files()
        self.assertNotIn("SECRET123", json.dumps(self.change))
        self.assertNotIn("SECRET123", c.excerpt(self.change))
        self.assertIn(".env", c.excerpt(self.change))

    def test_env_example_is_visible(self):
        self.write(".env.example", "TOKEN=\n")
        self.assertIsNone(self.files()[".env.example"]["hidden"])

    def test_subdirectory_shows_whole_repo(self):
        self.write("a.txt", "1\n")
        self.write("sub/b.txt", "1\n")
        self.assertEqual(set(self.files(cwd=self.root / "sub")), {"a.txt", "sub/b.txt"})

    def test_special_filename_and_user_diff_config(self):
        self.git("config", "diff.noprefix", "true")
        self.git("config", "color.ui", "always")
        self.write("[id].ts", "a\n")
        self.write("i.ts", "a\n")
        self.commit("a")
        self.write("[id].ts", "b\n")
        self.write("i.ts", "c\n")
        f = self.files()
        self.assertEqual(f["[id].ts"]["hunks"][0]["lines"][-1][3], "b")
        self.assertEqual(f["i.ts"]["hunks"][0]["lines"][-1][3], "c")

    def test_large_change_excerpt_names_omitted_files(self):
        for i in range(12):
            self.write(f"f{i:02}.txt", "line\n" * 390)
        self.files()
        text = c.excerpt(self.change)
        self.assertLess(len(text.splitlines()), c.EXCERPT_TOTAL + 100)
        self.assertIn("f11.txt", text)
        self.assertIn("NOT IN EXCERPT", text)

    def test_small_file_after_many_large_ones_is_complete(self):
        for i in range(12):
            self.write(f"f{i:02}.txt", "line\n" * 390)
        self.write("z.txt", "important\n" * 50)
        self.files()
        self.assertEqual(c.excerpt(self.change).count("important"), 50)

    def test_errors_are_clear(self):
        with self.assertRaisesRegex(c.ChangeError, "No change"):
            c.collect(self.root, None)
        self.write("a.txt", "1\n")
        self.commit("a")
        for bad in ("doesnotexist", "--output=x"):
            with self.assertRaisesRegex(c.ChangeError, "not found"):
                c.collect(self.root, bad)
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(c.ChangeError, "Not a Git repo"):
                c.collect(Path(d), None)

    def test_window_and_roles(self):
        self.write("a.txt", "1\n")
        first = self.commit("a")
        self.write("src/a.ts", "1\n")
        self.write("src/a.test.ts", "1\n")
        self.write("README.md", "1\n")
        f = self.files()
        self.assertEqual({k: v["role"] for k, v in f.items()},
                         {"src/a.ts": "feature", "src/a.test.ts": "tests", "README.md": "support"})
        self.assertEqual(self.change["window"], [int(self.git("show", "-s", "--format=%ct", first)), None])
        self.assertIn("=== f1 ", c.excerpt(self.change))

    def test_role_by_path(self):
        for path, role in {"pkg/x_test.go": "tests", "tests/data.json": "tests", "test_a.py": "tests",
                           "src/latest.ts": "feature", "src/contest/a.py": "feature", "docs/a.md": "support",
                           ".github/workflows/ci.yml": "support", "package.json": "support",
                           "src/i18n/de.json": "feature"}.items():
            self.assertEqual(c.role(path), role, path)

    def test_repo_is_not_modified(self):
        self.write("a.txt", "1\n")
        self.commit("a")
        self.write("a.txt", "2\n")
        before = self.git("status", "--porcelain")
        index = (self.root / ".git/index").read_bytes()
        self.files()
        self.assertEqual(index, (self.root / ".git/index").read_bytes())
        self.assertEqual(before, self.git("status", "--porcelain"))


if __name__ == "__main__":
    unittest.main()
