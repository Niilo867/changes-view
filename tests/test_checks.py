import unittest

from changes_view import checks
from changes_view.collect import role


def entry(path, status="changed", old=None, added=1):
    return {"id": path.replace("/", "-"), "path": path, "old_path": old, "status": status, "role": role(path),
            "added": added, "deleted": 0, "hidden": None}


def change(files, names, edges=()):
    return {"files": files, "map": {"files": names, "edges": [list(e) for e in edges]}}


class AffectedTest(unittest.TestCase):
    def paths(self, *args):
        return [(e["path"], e["broken"]) for e in checks.affected(change(*args))]

    def test_only_unchanged_users_of_existing_code(self):
        files = [entry("src/a.ts"), entry("src/new.ts", "new"), entry("src/b.ts")]
        edges = [("src/b.ts", "src/a.ts"), ("src/c.ts", "src/a.ts"), ("src/d.ts", "src/new.ts"), ("tests/a.test.ts", "src/a.ts")]
        self.assertEqual(self.paths(files, ["src/a.ts", "src/b.ts", "src/c.ts", "src/d.ts", "src/new.ts"], edges), [("src/c.ts", False)])

    def test_deleted_and_moved_files_come_first(self):
        files = [entry("a.ts"), entry("gone.ts", "deleted"), entry("lib/moved.ts", "renamed", "moved.ts", 0)]
        edges = [("b.ts", "a.ts"), ("x.ts", "gone.ts"), ("y.ts", "moved.ts"), ("z.ts", "lib/moved.ts")]
        self.assertEqual(self.paths(files, ["a.ts", "b.ts", "x.ts", "y.ts", "z.ts", "lib/moved.ts"], edges),
                         [("x.ts", True), ("y.ts", True), ("b.ts", False)])

    def test_folder_imports(self):
        files = [entry("p/x.go"), entry("p/sub/y.go"), entry("shared/src/i.ts")]
        edges = [("main.go", "p/"), ("cmd.go", "q/"), ("web.ts", "shared/")]
        hit = checks.affected(change(files, ["main.go", "cmd.go", "web.ts"], edges))
        self.assertEqual([(e["path"], [f["path"] for f in e["files"]]) for e in hit], [("main.go", ["p/x.go"]), ("web.ts", ["shared/src/i.ts"])])


class UntestedTest(unittest.TestCase):
    def run_on(self, *args):
        result, has_tests = checks.untested(change(*args))
        return {u["file"]["path"]: u["tests"] for u in result}, has_tests

    def test_matches_by_name_and_import(self):
        files = [entry("src/a.py"), entry("src/b.py"), entry("src/c.py"), entry("src/d.py"), entry("tests/test_a.py"),
                 entry("tests/all_test.py"), entry("README.md"), entry("src/style.css"), entry("src/old.py", "deleted")]
        self.assertEqual(self.run_on(files, ["tests/test_c.py"], [("tests/all_test.py", "src/b.py")]),
                         ({"src/c.py": ["tests/test_c.py"], "src/d.py": []}, True))

    def test_deleted_test_does_not_count(self):
        self.assertEqual(self.run_on([entry("a.ts"), entry("a.test.ts", "deleted")], ["a.ts"]), ({"a.ts": []}, False))

    def test_names(self):
        for path in ("a/foo.test.ts", "foo_test.go", "test_foo.py", "FooTest.java", "foo.spec.tsx", "foo.py"):
            self.assertEqual(checks.stem(path), "foo")
        self.assertEqual(checks.stem("latest.py"), "latest")


if __name__ == "__main__":
    unittest.main()
