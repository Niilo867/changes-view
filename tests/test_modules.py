import unittest

from changes_view import modules

from tests.test_collect import RepoCase


class ImportTest(unittest.TestCase):
    def edges(self, files):
        return {tuple(e) for e in modules.imports(files)}

    def test_typescript(self):
        self.assertEqual(self.edges({
            "packages/web/package.json": '{"name": "@x/web"}',
            "packages/shared/package.json": '{"name": "@x/shared"}',
            "packages/shared/index.ts": "",
            "packages/web/src/a.ts": 'import { b } from "./lib/b";\nimport x from "@x/shared";\nimport y from "react";',
            "packages/web/src/lib/b.ts": 'const c = require("@/c")', "packages/web/src/c/index.tsx": ""}),
            {("packages/web/src/a.ts", "packages/web/src/lib/b.ts"), ("packages/web/src/a.ts", "packages/shared/"),
             ("packages/web/src/lib/b.ts", "packages/web/src/c/index.tsx")})

    def test_typescript_alias_without_src(self):
        self.assertEqual(self.edges({"web/app/page.tsx": 'import a from "@/lib/a"', "web/lib/a.ts": ""}), {("web/app/page.tsx", "web/lib/a.ts")})

    def test_python_multiline_star_and_package(self):
        self.assertEqual(self.edges({
            "app/main.py": "from app import (\n    db,  # the database\n    util as u,\n)\nfrom .star import *\nfrom . import VERSION\n",
            "app/__init__.py": "", "app/db.py": "", "app/util.py": "", "app/star.py": ""}),
            {("app/main.py", f"app/{n}.py") for n in ("db", "util", "star", "__init__")})

    def test_python_import_root_elsewhere(self):
        files = {"tests/test_a.py": "from pkg import a\nimport json", "tools/scripts/pkg/a.py": "", "tools/json.py": ""}
        self.assertEqual(self.edges(files), {("tests/test_a.py", "tools/scripts/pkg/a.py")})
        self.assertEqual(self.edges({**files, "other/pkg/a.py": ""}), set())
        self.assertEqual(self.edges({"tests/test_a.py": "import pkg", "src/pkg/__init__.py": ""}), {("tests/test_a.py", "src/pkg/__init__.py")})

    def test_imports_of_files_that_are_gone(self):
        files = {"a.ts": 'import "./old"', "b.ts": 'import "./moved"', "moved/index.ts": ""}
        self.assertEqual(modules.imports(files, ["old.ts", "moved.ts"]), [["a.ts", "old.ts"], ["b.ts", "moved/index.ts"]])

    def test_python_go_rust(self):
        self.assertEqual(self.edges({"app/main.py": "from app.db import x\nimport os\nfrom . import util", "app/db.py": "", "app/util.py": ""}),
                         {("app/main.py", "app/db.py"), ("app/main.py", "app/util.py")})
        self.assertEqual(self.edges({"go.mod": "module ex.com/m\n", "main.go": 'import (\n\tp "ex.com/m/internal/p"\n)', "internal/p/p.go": ""}),
                         {("main.go", "internal/p/")})
        self.assertEqual(self.edges({"src/main.rs": "mod ui;\nuse crate::net::x;", "src/ui.rs": "", "src/net/mod.rs": ""}),
                         {("src/main.rs", "src/ui.rs"), ("src/main.rs", "src/net/mod.rs")})


class SnapshotTest(RepoCase):
    def test_commit_and_worktree(self):
        self.write("src/a.ts", 'import "./b"\n')
        self.write("src/b.ts", "")
        self.write(".env", "SECRET")
        sha = self.commit("a")
        self.write("src/b.ts", 'import "./c"\n')
        self.write("src/c.ts", "")
        self.assertEqual(modules.repo_map(self.root, sha)["edges"], [["src/a.ts", "src/b.ts"]])
        work = modules.repo_map(self.root, None)
        self.assertIn(["src/b.ts", "src/c.ts"], work["edges"])
        self.assertNotIn("SECRET", str(work))


if __name__ == "__main__":
    unittest.main()
