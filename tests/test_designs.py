import copy
import re
import tempfile
import unittest
import xml.dom.minidom
from pathlib import Path

from changes_view import cli
from changes_view.pages import nav, original, shared, tour, tree

from tests.test_original import CHANGE, X


class DesignsTest(unittest.TestCase):
    def setUp(self):
        self.pages = {"tree": tree.page(CHANGE, copy.deepcopy(X)), "tour": tour.page(CHANGE, copy.deepcopy(X))}

    def each(self):
        return self.pages.values()

    def test_all_information_is_there(self):
        for html in self.each():
            for text in ("Wants ", "Before", "After", "Here ", "Guard", "probably", "secret", "Needs your attention", "Open",
                         "not explained", "1.23 US cents", "2 statements"):
                self.assertIn(text, html)

    def test_escaped_and_offline(self):
        for html in self.each():
            self.assertNotIn("<script>alert", html)
            self.assertNotRegex(html, r'(src|href)="(https?:)?//')
            self.assertIn("default-src 'none'", html)

    def test_ids_are_unique_and_links_have_targets(self):
        for html in self.each():
            html = html[:html.index("</main>")]
            ids = re.findall(r'\bid="([^"]+)"', html)
            self.assertEqual(len(ids), len(set(ids)))
            self.assertEqual(set(re.findall(r'href="#([^"]+)"', html)) - set(ids), set())

    def test_every_file_exists(self):
        for html in self.each():
            for f in CHANGE["files"]:
                self.assertIn(f'id="file-{f["id"]}"', html)

    def test_every_page_can_switch_to_every_design(self):
        for name, html in {**self.pages, "v1": original.page(CHANGE, copy.deepcopy(X))}.items():
            for file in ("index.html", "tree.html", "tour.html"):
                self.assertIn(f'href="{file}"', html)
            self.assertEqual(re.findall(r'href="(\w+\.html)" aria-current="page"', html), [nav.PAGES[name]])

    def test_tree_starts_with_only_the_tree(self):
        self.assertNotRegex(self.pages["tree"], r'<section(?![^>]*hidden="hidden")')

    def test_tour_starts_with_one_station(self):
        self.assertEqual(len(re.findall(r'<section(?![^>]*hidden="hidden")', self.pages["tour"])), 1)

    def test_neighbours_come_from_imports(self):
        near = shared.neighbours(CHANGE, CHANGE["files"][2])
        self.assertIn('href="#file-f1"', near)
        self.assertEqual(shared.neighbours(CHANGE, CHANGE["files"][1]), "")

    def test_markup_is_balanced_also_when_empty(self):
        empty = {**CHANGE, "prompts": []}, {**X, "quotes": [], "ideas": [], "concepts": []}
        for html in [*self.pages.values(), tree.page(*empty), tour.page(*empty)]:
            xml.dom.minidom.parseString(html[html.index("<main>"):html.index("</main>") + 7])

    def test_draw_keeps_v1_as_it_is(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = cli.draw(Path(tmp), CHANGE, X, "tour")
            self.assertEqual(page.name, "tour.html")
            self.assertEqual((Path(tmp) / "index.html").read_text(encoding="utf-8"), original.page(CHANGE, X))
            self.assertTrue((Path(tmp) / "tree.html").exists())


if __name__ == "__main__":
    unittest.main()
