import copy
import unittest
import xml.dom.minidom

from changes_view.pages import original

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


class RenderTest(unittest.TestCase):
    def setUp(self):
        self.html = original.page(CHANGE, copy.deepcopy(X))

    def test_all_sections(self):
        for text in ("What you wanted", "Ideas", "Before", "After", "Structure", "History", "Concepts", "modules",
                     "Feature", "Tests", "built", "missing", "Does things", "secret"):
            self.assertIn(text, self.html)

    def test_escaped_and_offline(self):
        self.assertNotIn("<script>alert", self.html)
        self.assertNotRegex(self.html, r'(src|href)="(https?:)?//')
        self.assertIn("default-src 'none'", self.html)

    def test_every_diff_exists_exactly_once(self):
        for i in (1, 2, 3):
            self.assertEqual(self.html.count(f'id="file-f{i}"'), 1)

    def test_cost_tokens_and_dropped_are_shown(self):
        for text in ("1.23 US cents", "1,234", "567", "2 statements"):
            self.assertIn(text, self.html)

    def test_probable_link_is_marked(self):
        self.assertIn("probably", self.html)

    def test_modules_are_closed_and_last(self):
        self.assertIn('<details class="modules" id="modules">', self.html)
        self.assertGreater(self.html.index('id="modules"'), self.html.index("Concepts"))

    def test_without_log_and_without_ideas(self):
        change = {**CHANGE, "prompts": []}
        x = {**X, "quotes": [], "ideas": []}
        html = original.page(change, x)
        self.assertIn("Guess", html)
        self.assertIn("not explained", html)

    def test_markup_is_balanced(self):
        body = self.html[self.html.index("<main>"):self.html.index("</main>") + 7]
        xml.dom.minidom.parseString(body)


if __name__ == "__main__":
    unittest.main()
