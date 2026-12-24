import unittest
import xml.dom.minidom

from changes_view import diagram, modules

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

    def test_python_go_rust(self):
        self.assertEqual(self.edges({"app/main.py": "from app.db import x\nimport os\nfrom . import util", "app/db.py": "", "app/util.py": ""}),
                         {("app/main.py", "app/db.py"), ("app/main.py", "app/util.py")})
        self.assertEqual(self.edges({"go.mod": "module ex.com/m\n", "main.go": 'import (\n\tp "ex.com/m/internal/p"\n)', "internal/p/p.go": ""}),
                         {("main.go", "internal/p/")})
        self.assertEqual(self.edges({"src/main.rs": "mod ui;\nuse crate::net::x;", "src/ui.rs": "", "src/net/mod.rs": ""}),
                         {("src/main.rs", "src/ui.rs"), ("src/main.rs", "src/net/mod.rs")})


class ViewTest(unittest.TestCase):
    def test_views_drill_down_to_changed_file(self):
        files = ["README.md", "src/api/a.ts", "src/api/b.ts", "src/ui/deep/er/c.ts"]
        change = {"repo": "demo", "map": {"files": files, "edges": [["src/ui/deep/er/c.ts", "src/api/a.ts"]]},
                  "files": [{"id": "f1", "path": "src/api/a.ts", "status": "changed", "added": 1, "deleted": 0}]}
        html = modules.html(change, {"f1": "Does <b>things</b>"})
        self.assertIn('data-file="f1"', html)
        self.assertIn("1 changed", html)
        self.assertNotIn("<b>things", html)
        xml.dom.minidom.parseString(f"<x>{html}</x>")

    def test_large_view_is_capped_but_keeps_changed(self):
        files = [f"src/f{i:03}.ts" for i in range(200)]
        change = {"repo": "demo", "map": {"files": files, "edges": []},
                  "files": [{"id": "f1", "path": "src/f199.ts", "status": "new", "added": 1, "deleted": 0}]}
        html = modules.html(change, {})
        self.assertIn("f199.ts", html)
        self.assertLess(html.count('class="card'), 80)


class DiagramTest(unittest.TestCase):
    def test_cycles_self_edges_and_isolated_cards(self):
        cards = [{"key": k, "title": f"Card {k}", "lines": ["x & y"], "badge": "", "attrs": "", "css": ""} for k in "abcdef"]
        svg = diagram.cards(cards, [("a", "b"), ("b", "c"), ("c", "a"), ("d", "d"), ("a", "c"), ("a", "e")])
        xml.dom.minidom.parseString(svg)
        for k in "abcdef":
            self.assertIn(f"Card {k}", svg)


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
