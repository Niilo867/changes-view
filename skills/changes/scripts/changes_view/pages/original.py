"""The original design (v1): everything on one page, including the module view."""
import base64
import hashlib
from datetime import datetime
from html import escape
from pathlib import Path

from .. import diagram, modules
from ..highlight import Highlighter
from .nav import switcher

ASSETS = Path(__file__).parent.parent / "assets"
STATUS = {"built": "✔ built", "partial": "◐ partial", "missing": "○ missing", "unrequested": "⚠ not requested"}
ROLE = {"feature": "Feature", "tests": "Tests", "support": "Support"}


def delta(f):
    return f'<span class="plus">+{f["added"]}</span> <span class="minus">−{f["deleted"]}</span>'


def diff_table(f):
    rows, old, new = [], Highlighter(f["path"]), Highlighter(f["path"])
    for h in f["hunks"]:
        old.until = new.until = None
        rows.append(f'<tr class="hunk"><td colspan="3">{escape(h["header"])}</td></tr>')
        for kind, a, b, text in h["lines"]:
            code = old.line(text) if kind != "+" else ""
            code = new.line(text) if kind != "-" else code
            css = {"+": "add", "-": "rem", " ": "same"}[kind]
            anchor = f' id="{f["id"]}l{b}"' if b else ""
            rows.append(f'<tr class="{css}"{anchor}><td class="n">{a or ""}</td><td class="n">{b or ""}</td>'
                        f'<td><i>{kind}</i>{code}</td></tr>')
    if not rows:
        return "<p>No text change, for example an empty file, a pure rename or changed permissions.</p>"
    cut = f'<p>{f["cut"]} more lines are not shown here.</p>' if f["cut"] else ""
    return f'<table>{"".join(rows)}</table>{cut}'


def file_block(f, info):
    old = f', was {escape(f["old_path"])}' if f["old_path"] else ""
    head = (f'<span class="path">{escape(f["path"])}</span> <span class="st">{escape(f["status"])}{old} {delta(f)}</span>')
    summary = f'<span class="sum">{escape(info["summary"])}</span>' if info else ""
    if f["hidden"]:
        return (f'<div class="file plain" id="file-{f["id"]}">{head} <span class="st">Content hidden: '
                f'{escape(f["hidden"])}</span>{summary}</div>')
    notes = "".join(f'<p><a href="#{f["id"]}l{n["line"]}">Line {n["line"]}</a> {escape(n["text"])}</p>'
                    for n in (info or {}).get("notes", []))
    side = f'<div class="notes">{notes}</div>' if notes else ""
    return (f'<details class="file" id="file-{f["id"]}"><summary>{head}{summary}</summary>'
            f'<div class="{"split" if notes else "whole"}"><div class="diff" tabindex="0">{diff_table(f)}</div>{side}</div></details>')


def chain(title, steps):
    if not steps:
        return f'<div class="chain"><b>{title}</b><span class="step none">did not exist</span></div>'
    boxes = '<span class="arrow">→</span>'.join(
        f'<span class="step {s["kind"]}">{escape(s["label"])}</span>' for s in steps)
    return f'<div class="chain"><b>{title}</b>{boxes}</div>'


def idea_block(n, idea, files, quotes):
    said = "".join(f"<blockquote>{escape(quotes[q])}</blockquote>" for q in idea["prompts"][:2] if q in quotes)
    flow = ""
    if idea["after"]:
        flow = f'<div class="flow">{chain("Before", idea["before"])}{chain("After", idea["after"])}</div>'
    branches = ""
    for role, name in ROLE.items():
        mine = [(files[i["id"]], i) for i in idea["files"] if files[i["id"]]["role"] == role]
        if mine:
            branches += (f'<li><h4>{name} <span class="st">{len(mine)}</span></h4><ul>'
                         + "".join(f"<li>{file_block(f, i)}</li>" for f, i in mine) + "</ul></li>")
    wanted = f'<b>You wanted:</b> {escape(idea["wanted"])}' if idea["status"] != "unrequested" else "You did not ask for this."
    result = f' <b>Result:</b> {escape(idea["result"])}' if idea["result"] else ""
    return (f'<article class="ideabox" id="idea-{n}"><h3>{escape(idea["title"])} '
            f'<span class="chip {idea["status"]}">{STATUS[idea["status"]]}</span></h3>'
            f'<p>{wanted}{result}</p>{said}{flow}'
            + (f'<ul class="branches">{branches}</ul>' if branches else "") + "</article>")


def structure(change):
    changed = {f["path"]: f for f in change["files"]}
    peak = max([f["added"] + f["deleted"] for f in changed.values()] + [1])
    tree = {}
    for path in sorted(set(change["map"]["files"]) | set(changed)):
        node = tree
        *folders, name = path.split("/")
        for part in folders:
            node = node.setdefault(part + "/", {})
        node[name] = path

    def total(node):
        return sum(total(v) if isinstance(v, dict) else v in changed for v in node.values())

    def draw(node):
        out, quiet = "", 0
        for name, value in node.items():
            if isinstance(value, dict):
                while len(value) == 1 and isinstance(next(iter(value.values())), dict):
                    sub, value = next(iter(value.items()))
                    name += sub
                if total(value):
                    out += (f'<li><details open="open"><summary>{escape(name)} <span class="st">{total(value)} changed</span>'
                            f"</summary>{draw(value)}</details></li>")
                else:
                    quiet += 1
            elif value in changed:
                f = changed[value]
                size = max(4, round(90 * (f["added"] + f["deleted"]) / peak))
                share = round(size * f["added"] / max(1, f["added"] + f["deleted"]))
                out += (f'<li class="leaf {f["role"]}"><a href="#file-{f["id"]}">{escape(name)}</a> <span class="st">{escape(f["status"])}</span>'
                        f'<span class="bar"><i class="p" style="width:{share}px"></i><i class="m" style="width:{size - share}px"></i></span></li>')
            else:
                quiet += 1
        if quiet:
            out += f'<li class="quiet">{quiet} unchanged</li>'
        return f"<ul>{out}</ul>"

    return f'<div class="tree">{draw(tree)}</div>'


def timeline(change):
    ids = {f["path"]: f["id"] for f in change["files"]}
    out = ""
    for p in change["prompts"]:
        when = datetime.fromisoformat(p["time"].replace("Z", "+00:00")).astimezone().strftime("%d %b %H:%M")
        chips = "".join(
            f'<a class="chipfile{"" if sure else " unsure"}" href="#file-{ids[path]}">{escape(path.rsplit("/", 1)[-1])}'
            f'{"" if sure else " (probably)"}</a>' for path, sure in p["files"] if path in ids)
        out += (f'<li class="{"did" if chips else ""}"><time>{when}</time><div><p>{escape(p["text"])}</p>'
                f'{f"<div>{chips}</div>" if chips else ""}</div></li>')
    return f'<ol class="time">{out}</ol>'


def page(change, x):
    files = {f["id"]: f for f in change["files"]}
    quotes = {p["id"]: p["text"] for p in change["prompts"]}
    commits = {k["id"]: k["subject"] for k in change["commits"]}
    summaries = {i["id"]: i["summary"] for idea in x["ideas"] for i in idea["files"]}

    proof = "".join(f"<blockquote>{escape(quotes[q])}</blockquote>" for q in x["quotes"] if q in quotes)
    proof += "".join(f'<blockquote>Commit: {escape(commits[q])}</blockquote>' for q in x["quotes"] if q in commits)
    if not proof:
        proof = '<p class="basis"><b>Guess</b>: no matching prompt or commit message was found for this change.</p>'

    nodes = []
    for n, idea in enumerate(x["ideas"], 1):
        parts = [f'{sum(files[i["id"]]["role"] == r for i in idea["files"])} {name}' for r, name in ROLE.items()
                 if any(files[i["id"]]["role"] == r for i in idea["files"])]
        nodes.append({"title": idea["title"], "css": idea["status"], "status": STATUS[idea["status"]],
                      "href": f"idea-{n}", "parts": " · ".join(parts)})
    tree = f'<div class="scroll">{diagram.idea_tree(x["title"], nodes)}</div>' if nodes else ""
    ideas = "".join(idea_block(n, idea, files, quotes) for n, idea in enumerate(x["ideas"], 1))
    rest = [f for f in change["files"] if f["id"] not in summaries]
    if rest:
        ideas += (f'<details class="rest"><summary>Other files, not explained ({len(rest)})</summary>'
                  + "".join(file_block(f, None) for f in rest) + "</details>")

    concepts = "".join(
        f'<div class="concept"><div><b>{escape(c["name"])}</b><p>{escape(c["text"])}</p></div>'
        f'<button data-q="{escape(c["question"])}">Copy question</button></div>' for c in x["concepts"])
    if concepts:
        concepts = f'<h2>Concepts to learn</h2><p class="meta">Copy a question and explore it with Claude or your learning tool.</p>{concepts}'
    history = f"<h2>History</h2><p class=\"meta\">Your prompts and the files changed after each one.</p>{timeline(change)}" if change["prompts"] else ""

    cost = x["cost"]
    cents = f'{cost["usd"] * 100:.2f}'
    dropped = f' {x["dropped"]} statements by Claude did not match the diff and were removed.' if x["dropped"] else ""
    added, deleted = sum(f["added"] for f in files.values()), sum(f["deleted"] for f in files.values())
    count = "1 file" if len(files) == 1 else f"{len(files)} files"
    css = (ASSETS / "original.css").read_text(encoding="utf-8")
    script = (ASSETS / "original.js").read_text(encoding="utf-8")
    digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{digest}'">
<title>{escape(x["title"])}</title><style>{css}</style></head><body><main>
<header class="top"><span></span>{switcher("v1")}</header>
<h1>{escape(x["title"])}</h1>
<p class="meta">{escape(change["repo"])}, {escape(change["label"])}. {count}, <span class="plus">+{added}</span> <span class="minus">−{deleted}</span> lines</p>
<h2>What you wanted</h2><p class="why">{escape(x["intent"])}</p>{proof}
<h2>Ideas</h2>{tree}{ideas}
<h2>Structure</h2>{structure(change)}
{history}
{concepts}
<details class="modules" id="modules"><summary>Explore modules <span class="st">optional, more visual</span></summary>
<div class="board">{modules.html(change, summaries)}<div class="panel" id="panel" hidden="hidden"></div></div></details>
<footer>This page: <b>{cents} US cents</b> (API price), {cost["input"]:,} tokens in, {cost["output"]:,} out, model {escape(cost["model"])}, {cost["seconds"]} seconds.
The diff comes straight from Git. The explanations are written by Claude and may be wrong.{dropped}</footer>
</main><script>{script}</script></body></html>
"""
