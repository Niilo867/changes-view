"""Tour design: every idea is a stop on a line, one visible at a time."""
from html import escape

from .original import STATUS, file_block, timeline
from .shared import MARK, code, concepts, count, flow, look_here, proof, shell, split, wish


def page(change, x):
    files, rest = split(change, x)
    stops = [("start", "Start", "", f'<h1>{escape(x["title"])}</h1><p class="lead">{escape(x["intent"])}</p>{proof(change, x)}')]
    for n, idea in enumerate(x["ideas"], 1):
        s = idea["status"]
        mine = [(files[i["id"]], i) for i in idea["files"]]
        spots = "".join(f'<div class="spot"><p class="path">{escape(f["path"])}</p>{code(f, [note], note["line"])}</div>'
                        for f, i in mine if not f["hidden"] for note in i["notes"])
        spots = f"<h3>Key places</h3>{spots}" if spots else ""
        all_files = (f'<details class="all"><summary>All changes at this stop ({count(len(mine), "file", "files")})</summary>'
                     f'{"".join(file_block(f, i) for f, i in mine)}</details>') if mine else ""
        stops.append((f"idea-{n}", idea["title"], s, f'<p><span class="chip {s}">{STATUS[s]}</span></p><h2>{escape(idea["title"])}</h2>'
                      f'{wish(idea)}{flow(idea)}{spots}{all_files}'))
    end = look_here(x) or ("<p>Everything you wanted has been built.</p>" if x["ideas"] else "")
    if x["concepts"]:
        end += f'<h3>Learn more</h3>{concepts(x)}'
    if rest:
        end += (f'<details class="all"><summary>Other files, not explained ({len(rest)})</summary>'
                f'{"".join(file_block(f, None) for f in rest)}</details>')
    if change["prompts"]:
        end += f'<details class="all"><summary>History of your prompts</summary>{timeline(change)}</details>'
    stops.append(("end", "End", "", f"<h2>What remains</h2>{end}"))

    line = "".join(f'<li><a href="#{key}"><span class="dot {s}">{MARK.get(s, "")}</span><small>{escape(name)}</small></a></li>'
                   for key, name, s, _ in stops)
    views = ""
    for i, (key, _, _, body) in enumerate(stops):
        back = f'<a href="#{stops[i - 1][0]}" rel="prev">← Back</a>' if i else "<span></span>"
        go = f'<a class="go" href="#{stops[i + 1][0]}" rel="next">Next: {escape(stops[i + 1][1])} →</a>' if i + 1 < len(stops) else "<span></span>"
        views += (f'<section class="pane" id="{key}" tabindex="-1"{" hidden=" + chr(34) + "hidden" + chr(34) if i else ""}>{body}'
                  f'<div class="steps">{back}{go}</div></section>')
    return shell("tour", change, x, f'<nav class="metro" aria-label="Stops"><ol>{line}</ol></nav>{views}')
