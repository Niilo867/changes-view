import re
import unittest
from html import unescape

from changes_view.highlight import Highlighter


class HighlightTest(unittest.TestCase):
    def test_text_is_unchanged_and_escaped(self):
        for path, line in (("a.ts", 'const a = "<b>" // <script> & \'x\''), ("a.rs", "fn f<'a>(x: &'a str) -> char { 'c' }"),
                           ("a.unknown", "<x> & y"), ("a.py", "x = 'open"), ("a.html", '<a href="x">t</a>')):
            html = Highlighter(path).line(line)
            self.assertEqual(unescape(re.sub(r"</?span[^>]*>", "", html)), line)
            self.assertNotIn("<script", html)

    def test_kinds(self):
        html = Highlighter("a.ts").line('const n = 42 // hi')
        for css, text in (("k", "const"), ("m", "42"), ("c", "// hi")):
            self.assertIn(f'<span class="h{css}">{text}</span>', html)
        self.assertIn('<span class="hc"># hi</span>', Highlighter("a.py").line("# hi"))

    def test_block_comment_continues_on_next_line(self):
        h = Highlighter("a.go")
        h.line("/* open")
        self.assertIn('<span class="hc">func inside */</span>', h.line("func inside */ func outside"))
        self.assertIn('<span class="hk">func</span>', h.line("func"))

    def test_long_line_is_fast(self):
        Highlighter("a.js").line('"' * 20000 + "\\" * 20000)


if __name__ == "__main__":
    unittest.main()
