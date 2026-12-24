"""Tree design: only the tree at first; a click shows exactly one thing next to it."""
from html import escape

from .original import ROLE, STATUS, delta, timeline
from .shared import MARK, code, concepts, count, flow, look_here, neighbours, proof, said, shell, split, wish


def page(change, x):
    files, rest = split(change, x)

    def leaf(f):
        return (f'<li><a class="node leaf" href="#file-{f["id"]}"><span class="path">{escape(f["path"].rsplit("/", 1)[-1])}</span>'
                f'<small>{ROLE[f["role"]]} {delta(f)}</small></a></li>')

    def file_pane(f, info, back):
        old = f', was {escape(f["old_path"])}' if f["old_path"] else ""
        body = (f'<p class="meta">Content hidden: {escape(f["hidden"])}</p>' if f["hidden"]
                else code(f, (info or {}).get("notes", [])))
        summary = f'<p class="lead">{escape(info["summary"])}</p>' if info else ""
        return pane(f'file-{f["id"]}', f["path"], f'<p class="meta">{escape(f["status"])}{old} {delta(f)}</p>{summary}'
                    f'{neighbours(change, f)}{body}', back)

    def pane(key, title, body, back=None):
        up = f'<a href="#{back[0]}">← {escape(back[1])}</a>' if back else "<span></span>"
        return (f'<section class="pane" id="{key}" tabindex="-1" hidden="hidden"><div class="bar2">{up}'
                f'<a href="#" class="close">Close</a></div><h2>{escape(title)}</h2>{body}</section>')

    branches, panes = "", pane("goal", "What you wanted", f'<p class="lead">{escape(x["intent"])}</p>{proof(change, x)}{look_here(x)}')
    for n, idea in enumerate(x["ideas"], 1):
        mine = sorted(((files[i["id"]], i) for i in idea["files"]), key=lambda m: list(ROLE).index(m[0]["role"]))
        s = idea["status"]
        sub = f'<ul>{"".join(leaf(f) for f, _ in mine)}</ul>' if mine else ""
        size = f', {count(len(mine), "file", "files")}' if mine else ""
        branches += (f'<li class="branch"><a class="node" href="#idea-{n}"><span class="dot {s}">{MARK[s]}</span><span>'
                     f'<b>{escape(idea["title"])}</b><small>{STATUS[s][2:]}{size}</small></span></a>{sub}</li>')
        panes += pane(f"idea-{n}", idea["title"], f'<p><span class="chip {s}">{STATUS[s]}</span></p>{wish(idea)}{flow(idea)}'
                      f'{said(change, idea["prompts"][:2])}', ("goal", "What you wanted"))
        panes += "".join(file_pane(f, i, (f"idea-{n}", idea["title"])) for f, i in mine)

    def extra(key, title, small, body, sub=""):
        nonlocal branches, panes
        branches += (f'<li class="branch quiet"><a class="node" href="#{key}"><span class="dot"></span><span><b>{title}</b>'
                     f'<small>{small}</small></span></a>{sub}</li>')
        panes += pane(key, title, body)

    if rest:
        extra("other", "Other files", f"{len(rest)}, not explained", "<p>Claude wrote nothing about these files. "
              "Click one on the left to see its diff.</p>", f'<ul>{"".join(map(leaf, rest))}</ul>')
        panes += "".join(file_pane(f, None, ("other", "Other files")) for f in rest)
    if change["prompts"]:
        extra("history", "History", count(len(change["prompts"]), "prompt", "prompts"), timeline(change))
    if x["concepts"]:
        extra("learn", "Learn more", count(len(x["concepts"]), "concept", "concepts"),
              f'<p class="meta">Copy a question and explore it with Claude or your learning tool.</p>{concepts(x)}')
    return shell("tree", change, x, f"""<div class="stage"><nav class="ideas" aria-label="Tree"><a class="node root" href="#goal">
<div><h1>{escape(x["title"])}</h1><p>{escape(x["intent"])}</p></div></a><ul>{branches}</ul></nav>
<div class="panes">{panes}</div></div>""")
