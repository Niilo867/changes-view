import base64
import copy
import hashlib
import re
import tempfile
import unittest
import xml.dom.minidom
from pathlib import Path

from changes_view import cli, page, parts

EVIL = "<script>alert('x')</script>"


def entry(i, path, role="feature", **kw):
    return {"id": f"f{i}", "path": path, "old_path": None, "status": "changed", "added": 1, "deleted": 0, "role": role,
            "hidden": None, "cut": 0,
            "hunks": [{"header": "@@ -1 +1,2 @@", "lines": [[" ", 1, 1, "a"], ["+", None, 2, EVIL]]}], **kw}


CHANGE = {"repo": "demo", "label": "Uncommitted changes", "commits": [],
          "files": [entry(1, "src/a.ts"), entry(2, "tests/a.test.ts", "tests"), entry(3, "src/b.ts"),
                    entry(4, ".env", "support", hidden="secret", hunks=[])],
          "map": {"files": ["src/a.ts", "src/b.ts", "src/c.ts", "tests/a.test.ts"], "edges": [["src/a.ts", "src/b.ts"]]},
          "prompts": [{"id": "p1", "time": "2026-12-01T10:00:00Z", "text": "Build " + EVIL, "files": [["src/a.ts", True], ["src/b.ts", False]]}]}
X = {"title": "Title " + EVIL, "intent": "Wants " + EVIL, "quotes": ["p1"], "dropped": 2, "ideas": [
    {"title": "Idea " + EVIL, "wanted": "W", "result": "R", "status": "built", "prompts": ["p1"],
     "files": [{"id": "f1", "summary": "Does things", "notes": [{"line": 2, "text": "Here " + EVIL}]}, {"id": "f2", "summary": "Tests it", "notes": []}],
     "before": [{"label": "Old", "kind": "same"}], "after": [{"label": "New " + EVIL, "kind": "new"}]},
    {"title": "Open", "wanted": "W", "result": "", "status": "missing", "prompts": [], "files": [], "before": [], "after": []}],
    "concepts": [{"name": "Guard", "text": "t", "question": 'What is a "guard"?'}],
    "cost": {"model": "haiku", "usd": 0.0123, "input": 1234, "output": 567, "seconds": 4}}


class PageTest(unittest.TestCase):
    def setUp(self):
        self.html = page.page(CHANGE, copy.deepcopy(X))

    def test_all_information_is_there(self):
        for text in ("Wants ", "Before", "After", "Here ", "Guard", "probably", "secret", "Open", "Does things", "Other files",
                     "1.23 US cents", "1,234", "567", "2 statements"):
            self.assertIn(text, self.html)

    def test_escaped_and_offline(self):
        self.assertNotIn("<script>alert", self.html)
        self.assertNotRegex(self.html, r'(src|href)="(https?:)?//')
        self.assertIn("default-src 'none'", self.html)

    def test_only_the_own_scripts_may_run(self):
        policy = re.search(r"script-src ([^\"]+)", self.html)[1]
        found = [f"'sha256-{base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()}'"
                 for s in re.findall(r"<script>(.*?)</script>", self.html, re.S)]
        self.assertEqual(policy.split(), found)

    def test_ids_are_unique_and_links_have_targets(self):
        html = self.html[:self.html.index("</main>")]
        ids = re.findall(r'\bid="([^"]+)"', html)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(set(re.findall(r'href="#([^"]+)"', html)) - set(ids), set())

    def test_every_diff_exists_exactly_once(self):
        for f in CHANGE["files"]:
            self.assertEqual(self.html.count(f'id="file-{f["id"]}"'), 1)

    def test_all_details_are_closed_at_first(self):
        self.assertNotRegex(self.html, r'<section class="pane(?![^>]*hidden="hidden")')

    def test_marks_risks_everywhere(self):
        change = copy.deepcopy(CHANGE)
        change["files"].append({**entry(5, "src/old.ts"), "status": "deleted"})
        change["map"] = {"files": [*CHANGE["map"]["files"], "src/z.ts", "tests/b.test.ts"],
                         "edges": [["src/c.ts", "src/a.ts"], ["src/z.ts", "src/old.ts"]]}
        html = page.page(change, copy.deepcopy(X))
        xml.dom.minidom.parseString(html[html.index("<main>"):html.index("</main>") + 7])

        def tag(css, href):
            return re.search(rf'<a class="{css}[^>]*href="#{href}".*?</a>', html, re.S)[0]

        self.assertIn("1 could break", tag("v-idea", "idea-1"))
        self.assertIn("affects 1", tag("v-card breaks", "file-f1"))
        self.assertIn("no new test", tag("v-card untested", "file-f3"))
        self.assertIn("imports a missing file", tag("v-card v-hit broken", "use-1"))
        self.assertIn("⚠ c.ts", tag("near risky", "use-2"))
        for key in ("open", "breaks", "untested"):
            self.assertIn(f'data-filter="{key}"', html)

    def test_folds_long_lanes(self):
        change = {**CHANGE, "files": [entry(i, f"src/x{i}.ts") for i in range(1, 31)]}
        self.assertIn("<summary>19 more</summary>", page.page(change, copy.deepcopy(X)))

    def test_neighbours_come_from_imports(self):
        near = parts.neighbours(CHANGE, CHANGE["files"][2])
        self.assertIn('href="#file-f1"', near)
        self.assertEqual(parts.neighbours(CHANGE, CHANGE["files"][1]), "")

    def test_without_prompts_and_ideas(self):
        html = page.page({**CHANGE, "prompts": []}, {**X, "quotes": [], "ideas": [], "concepts": []})
        self.assertIn("Guess", html)
        for text in (html, self.html):
            xml.dom.minidom.parseString(text[text.index("<main>"):text.index("</main>") + 7])

    def test_draw_writes_one_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(cli.draw(Path(tmp), CHANGE, X).name, "index.html")
            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["index.html"])


if __name__ == "__main__":
    unittest.main()
