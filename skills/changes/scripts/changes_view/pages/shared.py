"""Building blocks shared by the tree and tour designs."""
import base64
import hashlib
from html import escape

from ..highlight import Highlighter
from .nav import switcher
from .original import ASSETS, STATUS

MARK = {"built": "✔", "partial": "◐", "missing": "○", "unrequested": "!"}
AROUND, MAX_NEAR = 3, 5


def count(n, one, many):
    return f"{n} {one if n == 1 else many}"


def code(f, notes, only=None):
    """Diff with notes right below their line. only: just the surroundings of that line, without anchors."""
    texts, rows = {}, []
    for n in notes:
        texts.setdefault(n["line"], []).append(n["text"])
    old, new = Highlighter(f["path"]), Highlighter(f["path"])
    for h in f["hunks"]:
        at = next((i for i, ln in enumerate(h["lines"]) if ln[2] == only), None) if only else None
        if only and at is None:
            continue
        old.until = new.until = None
        if not only:
            rows.append(f'<tr class="hunk"><td colspan="3">{escape(h["header"])}</td></tr>')
        for i, (kind, a, b, text) in enumerate(h["lines"]):
            html = old.line(text) if kind != "+" else ""
            html = new.line(text) if kind != "-" else html
            if only and abs(i - at) > AROUND:
                continue
            css = {"+": "add", "-": "rem", " ": "same"}[kind]
            anchor = f' id="{f["id"]}l{b}"' if b and not only else ""
            rows.append(f'<tr class="{css}"{anchor}><td class="n">{a or ""}</td><td class="n">{b or ""}</td>'
                        f'<td><i>{kind}</i>{html}</td></tr>')
            for note in texts.get(b, []) if b else []:
                rows.append(f'<tr class="say"><td colspan="3"><p>{escape(note)}</p></td></tr>')
    if not rows:
        return '<p class="meta">No text change, for example an empty file or a pure rename.</p>'
    cut = f'<p>{f["cut"]} more lines are not shown here.</p>' if f["cut"] and not only else ""
    return f'<div class="diff" tabindex="0"><table>{"".join(rows)}</table>{cut}</div>'


def flow(idea):
    if not idea["after"] or idea["status"] == "missing":
        return ""

    def track(title, steps, css):
        cells = "".join(f'<li class="{s["kind"]}">{escape(s["label"])}</li>' for s in steps)
        return f'<div class="track {css}"><b>{title}</b><ol>{cells}</ol></div>' if steps else (
            f'<div class="track {css}"><b>{title}</b><span class="none">did not exist</span></div>')

    legend = '<p class="legend"><i class="new"></i> new <i class="changed"></i> changed <i class="same"></i> as before</p>'
    return f'<div class="picture">{track("Before", idea["before"], "past")}{track("After", idea["after"], "now")}{legend}</div>'


def neighbours(change, f):
    """Who uses this file and what it uses, based on imports."""
    ids = {g["path"]: g["id"] for g in change["files"]}
    edges = change["map"]["edges"]
    users = [a for a, b in edges if b == f["path"]]
    uses = [b for a, b in edges if a == f["path"]]
    if not users and not uses:
        return ""

    def column(title, paths):
        paths = sorted(paths, key=lambda p: (p not in ids, p))
        cells = "".join(
            f'<a class="near hot" href="#file-{ids[p]}" title="{escape(p)}">{escape(p.rsplit("/", 1)[-1])}</a>' if p in ids else
            f'<span class="near" title="{escape(p)}">{escape(p.rstrip("/").rsplit("/", 1)[-1])}</span>' for p in paths[:MAX_NEAR])
        more = f'<small>and {len(paths) - MAX_NEAR} more</small>' if len(paths) > MAX_NEAR else ""
        return f'<div><b>{title}</b>{cells or "<small>nothing in this repo</small>"}{more}</div>'

    return (f'<div class="picture around">{column("Used by", users)}<span class="arrow">→</span>'
            f'<div><b>This file</b><span class="near self">{escape(f["path"].rsplit("/", 1)[-1])}</span></div>'
            f'<span class="arrow">→</span>{column("Uses", uses)}</div>')


def wish(idea):
    wanted = "You did not ask for this." if idea["status"] == "unrequested" else f'<b>You wanted</b> {escape(idea["wanted"])}'
    result = f'<p><b>Result</b> {escape(idea["result"])}</p>' if idea["result"] else ""
    return f'<div class="wish"><p>{wanted}</p>{result}</div>'


def said(change, ids):
    texts = {p["id"]: p["text"] for p in change["prompts"]} | {k["id"]: "Commit: " + k["subject"] for k in change["commits"]}
    return "".join(f"<blockquote>{escape(texts[i])}</blockquote>" for i in ids if i in texts)


def proof(change, x):
    return said(change, x["quotes"]) or ('<p class="basis"><b>Guess</b>: no matching prompt or commit message '
                                         'was found for this change.</p>')


def look_here(x):
    items = "".join(f'<li><a href="#idea-{n}"><span class="dot {i["status"]}">{MARK[i["status"]]}</span>'
                    f'<span><b>{escape(i["title"])}</b><small>{STATUS[i["status"]][2:]}</small></span></a></li>'
                    for n, i in enumerate(x["ideas"], 1) if i["status"] != "built")
    return f'<h3>Needs your attention</h3><ul class="look">{items}</ul>' if items else ""


def concepts(x):
    return "".join(f'<div class="concept"><div><b>{escape(c["name"])}</b><p>{escape(c["text"])}</p></div>'
                   f'<button data-q="{escape(c["question"])}">Copy question</button></div>' for c in x["concepts"])


def footer(x):
    cost = x["cost"]
    cents = f'{cost["usd"] * 100:.2f}'
    dropped = f' {x["dropped"]} statements by Claude did not match the diff and were removed.' if x["dropped"] else ""
    return (f'<footer>Price for all designs together: <b>{cents} US cents</b> (API price), {cost["input"]:,} tokens in, '
            f'{cost["output"]:,} out, {escape(cost["model"])}. The explanations are written by Claude and may be wrong.{dropped}</footer>')


def shell(name, change, x, body):
    css = "".join((ASSETS / n).read_text(encoding="utf-8") for n in ("original.css", "designs.css"))
    script = (ASSETS / "designs.js").read_text(encoding="utf-8")
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    files = change["files"]
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{digest}'">
<title>{escape(x["title"])}</title><style>{css}</style></head><body class="design-{name}"><main>
<header class="top"><p class="meta">{escape(change["repo"])}, {escape(change["label"])}. {count(len(files), "file", "files")},
<span class="plus">+{sum(f["added"] for f in files)}</span> <span class="minus">−{sum(f["deleted"] for f in files)}</span></p>
{switcher(name)}</header>
{body}
{footer(x)}
</main><script>{script}</script></body></html>
"""


def split(change, x):
    files = {f["id"]: f for f in change["files"]}
    known = {i["id"] for idea in x["ideas"] for i in idea["files"]}
    return files, [f for f in change["files"] if f["id"] not in known]
