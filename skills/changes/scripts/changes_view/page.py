"""The page: one lane per idea, from the wish to the changed files to what could break. Details open next to it.

Colour rule: cool colours say which idea something belongs to, warm colours always mean "look here", green means fine."""
from html import escape

from . import checks
from .parts import ROLE, STATUS, code, concepts, count, delta, flow, neighbours, proof, said, shell, split, timeline, wish

MARKS = {"broken": "✖", "breaks": "⚠", "untested": "◇", "partial": "◐", "missing": "○", "unrequested": "?"}
MAX_FILES, MAX_HITS, HUES = 9, 5, 7


def mark(kind, text):
    return f'<span class="mk {kind}">{MARKS[kind]} {text}</span>'


def fold(cards, limit):
    """Marked cards come first, so the hidden rest is the quiet part."""
    if len(cards) <= limit + 1:
        return "".join(cards)
    return f'{"".join(cards[:limit])}<details class="v-more"><summary>{len(cards) - limit} more</summary>{"".join(cards[limit:])}</details>'


def page(change, x):
    files, rest = split(change, x)
    hits, (untested, has_tests) = checks.affected(change), checks.untested(change)
    for n, h in enumerate(hits, 1):
        h["id"] = f"use-{n}"
    users = {f["id"]: [h for h in hits if f in h["files"]] for f in change["files"]}
    tests = {u["file"]["id"]: u["tests"] for u in untested} if has_tests else {}

    def kinds(f):
        found = ["broken"] if any(h["broken"] for h in users[f["id"]]) else ["breaks"] if users[f["id"]] else []
        return found + (["untested"] if f["id"] in tests else [])

    def keys(found, status=""):
        """What the filter tiles look for."""
        names = {"broken": "breaks", "partial": "open", "missing": "open", "unrequested": "open"}
        return " ".join(sorted({names.get(k, k) for k in [*found, status] if k in MARKS}))

    def hit_card(h):
        name = h["path"].rsplit("/", 1)[-1]
        kind = "broken" if h["broken"] else "breaks"
        text = "imports a missing file" if h["broken"] else "could break"
        return (f'<a class="v-card v-hit {kind}" href="#{h["id"]}" data-k="breaks" data-name="{escape(h["path"].lower())}" title="{escape(h["path"])}">'
                f'<b class="v-name">{escape(name)}</b><small>{escape(h["path"][:-len(name)]) or "/"}</small>{mark(kind, text)}</a>')

    def file_card(f, status):
        found, name = kinds(f), f["path"].rsplit("/", 1)[-1]
        marks = mark(found[0], f'affects {len(users[f["id"]])}') if users[f["id"]] else ""
        marks += mark("untested", "no new test") if "untested" in found else ""
        return (f'<a class="v-card {found[0] if found else ""}" href="#file-{f["id"]}" data-k="{keys(found, status)}" '
                f'data-name="{escape(f["path"].lower())}" title="{escape(f["path"])}"><b class="v-name">{escape(name)}</b>'
                f'<small>{escape(f["path"][:-len(name)]) or "/"}</small><span class="v-tags"><i class="{f["role"]}">{ROLE[f["role"]]}</i>'
                f'<i class="s-{escape(f["status"].split()[0])}">{escape(f["status"])}</i> {delta(f)}</span>{marks}</a>')

    def alerts(mine):
        """The same warnings as on the cards, spelled out."""
        out, own = "", [h for h in hits if any(f in h["files"] for f in mine)]
        for kind, text in (("broken", "Imports a file that is gone"), ("breaks", "Could break: not changed, but uses this")):
            links = "".join(f'<a href="#{h["id"]}">{escape(h["path"])}</a>' for h in own if h["broken"] == (kind == "broken"))
            out += f'<div class="v-alert {kind}"><b>{MARKS[kind]} {text}</b>{links}</div>' if links else ""
        lines = ""
        for f in mine:
            if f["id"] in tests:
                old = tests[f["id"]]
                lines += f'<span>{escape(f["path"])}: {"existing test not changed, " + escape(old[0]) if old else "no matching test found"}</span>'
        return out + (f'<div class="v-alert untested"><b>{MARKS["untested"]} Code changed, test not</b>{lines}</div>' if lines else "")

    def pane(key, title, body, hue="", back=None):
        up = f'<a href="#{back[0]}">← {escape(back[1])}</a>' if back else "<span></span>"
        return (f'<section class="pane {hue}" id="{key}" tabindex="-1" hidden="hidden"><div class="bar2">{up}'
                f'<a href="#" class="close">Close ✕</a></div><h2>{escape(title)}</h2>{body}</section>')

    def file_pane(f, info, hue, back):
        old = f', was {escape(f["old_path"])}' if f["old_path"] else ""
        body = (f'<p class="meta">Content hidden: {escape(f["hidden"])}</p>' if f["hidden"]
                else code(f, (info or {}).get("notes", [])))
        summary = f'<p class="lead">{escape(info["summary"])}</p>' if info else ""
        risky = {h["path"]: h["id"] for h in users[f["id"]]}
        return pane(f'file-{f["id"]}', f["path"], f'<p class="meta">{escape(f["status"])}{old} {delta(f)}</p>{summary}'
                    f'{alerts([f])}{neighbours(change, f, risky)}{body}', hue, back)

    def lane(key, hue, badge, title, text, status, mine):
        own = [h for h in hits if any(f in h["files"] for f, _ in mine)]
        found = {k for f, _ in mine for k in kinds(f)}
        marks = mark(status, STATUS[status][2:]) if status in MARKS else ""
        if own:
            marks += mark("broken" if "broken" in found else "breaks", f"{len(own)} could break")
        missing = sum(f["id"] in tests for f, _ in mine)
        marks += mark("untested", f"{missing} without new test") if missing else ""
        marks = marks or '<span class="mk fine">✔ nothing to check</span>'
        ordered = sorted(mine, key=lambda m: (not kinds(m[0]), list(ROLE).index(m[0]["role"])))
        cards = fold([file_card(f, status) for f, _ in ordered], MAX_FILES) or '<p class="v-none">Nothing was changed for this.</p>'
        broken = fold([hit_card(h) for h in own], MAX_HITS) or '<p class="v-none">No other file found.</p>'
        return (f'<section class="v-lane {hue}"><a class="v-idea {escape(status)}" href="#{key}" data-k="{keys(found, status)}">'
                f'<span class="v-no">{badge}</span><span><b>{escape(title)}</b><small>{escape(text)}</small>'
                f'<span class="v-marks">{marks}</span></span></a><div class="v-files">{cards}</div><div class="v-hits">{broken}</div></section>')

    lanes = panes = ""
    for n, idea in enumerate(x["ideas"], 1):
        hue, s = f"hue{(n - 1) % HUES + 1}", idea["status"]
        mine = [(files[i["id"]], i) for i in idea["files"]]
        lanes += lane(f"idea-{n}", hue, n, idea["title"], idea["result"] or idea["wanted"], s, mine)
        links = "".join(file_card(f, s) for f, _ in mine)
        panes += pane(f"idea-{n}", idea["title"], f'<p><span class="chip {s}">{STATUS[s]}</span></p>{wish(idea)}{alerts([f for f, _ in mine])}'
                      f'{flow(idea)}<div class="v-files">{links}</div>{said(change, idea["prompts"][:2])}', hue)
        panes += "".join(file_pane(f, i, hue, (f"idea-{n}", idea["title"])) for f, i in mine)
    if rest:
        lanes += lane("other", "hue0", "·", "Other files", "Claude wrote nothing about these.", "", [(f, None) for f in rest])
        panes += pane("other", "Other files", alerts(rest) + f'<div class="v-files">{"".join(file_card(f, "") for f in rest)}</div>', "hue0")
        panes += "".join(file_pane(f, None, "hue0", ("other", "Other files")) for f in rest)
    for h in hits:
        kind = "broken" if h["broken"] else "breaks"
        text = ("This file was not changed, but it still imports a file that was deleted or moved." if h["broken"] else
                "This file was not changed, but it uses code that was. Check whether it still fits.")
        panes += pane(h["id"], h["path"], f'<div class="v-alert {kind}"><b>{MARKS[kind]} {text}</b></div><h3>Look at these changes</h3>'
                      f'<div class="v-files">{"".join(file_card(f, "") for f in h["files"])}</div>'
                      '<p class="meta">Found through imports, without Claude. Some links may be missing.</p>', kind)

    more = '<a href="#goal">What you wanted</a>'
    panes += pane("goal", "What you wanted", f'<p class="lead">{escape(x["intent"])}</p>{proof(change, x)}')
    if change["prompts"]:
        more += f'<a href="#history">History <b>{len(change["prompts"])}</b></a>'
        panes += pane("history", "History", timeline(change))
    if x["concepts"]:
        more += f'<a href="#learn">Learn <b>{len(x["concepts"])}</b></a>'
        panes += pane("learn", "Learn more", concepts(x))

    def tile(key, css, number, title, text):
        off = "" if key else ' disabled="disabled"'
        return (f'<button type="button" class="v-tile {css}" data-filter="{key}" aria-pressed="false"{off}><b>{number}</b>'
                f"<span>{title}<small>{text}</small></span></button>")

    ideas = x["ideas"]
    still_open = [i for i in ideas if i["status"] != "built"]
    worst = next((k for k in ("missing", "partial", "unrequested") if any(i["status"] == k for i in ideas)), "")
    broken = sum(h["broken"] for h in hits)
    tiles = (tile("open", worst, len(still_open), "Ideas to check", f"of {count(len(ideas), 'idea', 'ideas')}") if still_open else
             tile("", "fine", "✔", "Ideas", f"{len(ideas)} of {len(ideas)} built" if ideas else "none recognised"))
    tiles += (tile("breaks", "broken" if broken else "breaks", len(hits), "Could break",
                   f"{broken} with a missing import" if broken else "unchanged, but affected") if hits else
              tile("", "fine", "✔", "Could break", "no affected file found"))
    tiles += (tile("", "untested", "0", "Tests", "no tests in this repo") if untested and not has_tests else
              tile("untested", "untested", len(untested), "Without new test", "code changed, test not") if untested else
              tile("", "fine", "✔", "Tests", "nothing to report"))
    total = max(1, sum(f["added"] + f["deleted"] for f in change["files"]))
    owner = {i["id"]: (n - 1) % HUES + 1 for n, idea in enumerate(ideas, 1) for i in idea["files"]}
    shares = {}
    for f in change["files"]:
        hue = owner.get(f["id"], 0)
        shares[hue] = shares.get(hue, 0) + f["added"] + f["deleted"]
    bar = "".join(f'<i class="hue{h}" style="width:{100 * n / total:.1f}%"></i>' for h, n in sorted(shares.items(), key=lambda s: s[0] or 99))

    return shell(change, x, f"""<div class="v-head"><div><h1>{escape(x["title"])}</h1><p>{escape(x["intent"])}</p></div>
<nav aria-label="More">{more}</nav></div>
<div class="v-tiles">{tiles}<div class="v-tile v-size"><b>{len(files)}</b><span>Files changed<small>lines per idea</small></span><span class="v-bar">{bar}</span></div></div>
<div class="v-tools"><input type="search" id="find" placeholder="Find a file" aria-label="Find a file"/>
<button type="button" id="all" hidden="hidden">Show everything</button>
<p class="v-legend"><span class="mk broken">✖ missing import</span><span class="mk breaks">⚠ could break</span><span class="mk untested">◇ no new test</span><span class="mk fine">✔ fine</span></p></div>
<div class="v-stage"><div class="v-board"><div class="v-cols"><b>What you wanted</b><b>What changed</b><b>What it could break</b></div>{lanes}</div>
<div class="v-detail">{panes}</div></div>""")
