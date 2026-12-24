"""Simple line-by-line syntax highlighting."""
import re
from html import escape

C_LIKE = "if else for while do switch case default break continue return new this null true false try catch finally throw class public private protected static void int float double char bool boolean long const enum struct import package interface extends implements"
WORDS = {
    "js": "async await break case catch class const continue default delete do else enum export extends false finally for from function if implements import in instanceof interface let new null of private public readonly return satisfies static super switch this throw true try type typeof undefined var void while yield as keyof",
    "py": "and as assert async await break class continue def del elif else except False finally for from global if import in is lambda None nonlocal not or pass raise return True try while with yield match case self",
    "go": "break case chan const continue default defer else fallthrough for func go goto if import interface map nil package range return select struct switch type var true false string int int64 float64 bool byte error any",
    "rs": "as async await break const continue crate dyn else enum extern false fn for if impl in let loop match mod move mut pub ref return self Self static struct super trait true type unsafe use where while",
    "sql": "select from where join left right inner outer on group by order having insert into values update set delete create table alter drop index primary key foreign references not null unique default and or as distinct limit offset union case when then else end",
    "sh": "if then else elif fi for while do done case esac function return in local export param foreach try catch throw",
    "css": "important media supports keyframes import font-face layer theme", "data": "true false null", "c": C_LIKE,
}
LANG = {"js": "js jsx ts tsx mjs cjs mts cts svelte vue astro", "py": "py pyi", "go": "go templ", "rs": "rs", "sql": "sql",
        "sh": "sh bash ps1 psm1", "css": "css scss less", "data": "json jsonc yml yaml toml ini",
        "c": "c h cc cpp hpp cs java kt swift php dart scala", "html": "html xml svg htm"}
BY_EXT = {ext: lang for lang, exts in LANG.items() for ext in exts.split()}
HASH, SLASH = {"py", "sh", "data"}, {"js", "go", "rs", "c", "css"}
MAX_LINE = 2000


def pattern(lang):
    parts = []
    if lang in SLASH:
        parts.append(r"(?P<open>/\*)")
    if lang in SLASH - {"css"}:
        parts.append(r"(?P<c>//.*)")
    elif lang in HASH:
        parts.append(r"(?P<c>(?:(?<=\s)|^)#.*)")
    elif lang == "sql":
        parts.append(r"(?P<c>--.*)")
    elif lang == "html":
        parts.append(r"(?P<c><!--.*?(?:-->|$))|(?P<k></?[A-Za-z][\w:-]*|/?>)")
    if lang == "py":
        parts.append(r'(?P<triple>"""|\'\'\')')
    single = r"'(?:[^'\\]|\\.)'" if lang == "rs" else r"'(?:[^'\\]|\\.)*(?:'|$)"
    tick = r"|`(?:[^`\\]|\\.)*(?:`|$)" if lang in ("js", "go") else ""
    if lang == "html":
        parts.append(r'(?P<s>"[^"]*(?:"|$))')
    else:
        parts.append(rf'(?P<s>"(?:[^"\\]|\\.)*(?:"|$)|{single}{tick})')
        parts.append(r"(?P<m>\b\d[\w.]*\b|#[0-9a-fA-F]{3,8}\b)")
        parts.append(r"(?P<word>[A-Za-z_$][\w$]*)")
    return re.compile("|".join(parts))


RULES = {lang: pattern(lang) for lang in LANG}
KEYWORDS = {lang: set(words.split()) for lang, words in WORDS.items()}


class Highlighter:
    """Remembers across lines whether a block comment or long string is open."""

    def __init__(self, path):
        self.lang = BY_EXT.get(path.rsplit(".", 1)[-1].lower())
        self.until = None

    def line(self, text):
        if not self.lang or len(text) > MAX_LINE:
            return escape(text)
        out, pos = [], 0

        def put(css, value):
            if value:
                out.append(f'<span class="h{css}">{escape(value)}</span>' if css else escape(value))

        while pos < len(text):
            if self.until:
                end = text.find(self.until, pos)
                stop = len(text) if end < 0 else end + len(self.until)
                put("c" if self.until == "*/" else "s", text[pos:stop])
                pos = stop
                if end >= 0:
                    self.until = None
                continue
            m = RULES[self.lang].search(text, pos)
            if not m:
                put("", text[pos:])
                break
            put("", text[pos:m.start()])
            kind, value, pos = m.lastgroup, m.group(), m.end()
            if kind in ("open", "triple"):
                put("c" if kind == "open" else "s", value)
                self.until = "*/" if kind == "open" else value
            elif kind == "word":
                word = value.lower() if self.lang == "sql" else value
                if word in KEYWORDS.get(self.lang, ()):
                    put("k", value)
                elif text[pos:pos + 1] == "(":
                    put("f", value)
                else:
                    put("t" if value[0].isupper() else "", value)
            else:
                put(kind, value)
        return "".join(out)
