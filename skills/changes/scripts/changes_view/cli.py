"""Usage:

changes.py prepare "<model? design? commit|a..b?>" [--session ID]   read the change and estimate the price
changes.py build <folder>                                           ask Claude and build the page in every design
changes.py redraw <folder> [tree|tour|v1]                           rebuild the designs, without Claude and free of charge
changes.py run "<...>"                                              prepare and build, straight from the terminal
"""
import json
import os
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

from . import explain, intent, modules
from .collect import ChangeError, collect
from .pages import original, tour, tree
from .pages.nav import PAGES

OUT = Path.home() / ".claude" / "changes-view"
ASK_ABOVE = 0.05


def cents(usd):
    return f"{usd * 100:.1f}"


def prepare(text, session=None):
    words = text.split()
    model, design = "haiku", "tree"
    while words and words[0].lower() in (*explain.PRICES, *PAGES):
        word = words.pop(0).lower()
        model, design = (word, design) if word in explain.PRICES else (model, word)
    change = collect(Path.cwd(), " ".join(words) or None)
    change["map"] = modules.repo_map(Path(change["root"]), change["rev"])
    change["prompts"] = intent.read(change, session)
    change["model"], change["design"] = model, design
    folder = OUT / change["repo"] / datetime.now().strftime("%Y-%m-%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    (folder / "change.json").write_text(json.dumps(change, ensure_ascii=False), encoding="utf-8")
    low, high = explain.estimate(change, change["prompts"], model)
    print(f"Folder: {folder}\nScope: {change['label']}, files: {len(change['files'])}, prompts found: {len(change['prompts'])}\n"
          f"Estimate with {model}: {cents(low)} to {cents(high)} US cents (API price)")
    if high > ASK_ABOVE:
        print("CONFIRM: the price may exceed 5 cents.")
    return folder, high


def draw(folder, change, x, design):
    """Writes every design and returns the page of the requested one."""
    for name, make in (("v1", original.page), ("tree", tree.page), ("tour", tour.page)):
        (folder / PAGES[name]).write_text(make(change, x), encoding="utf-8")
    return (folder / PAGES.get(design, PAGES["tree"])).resolve()


def redraw(folder, design, show=True):
    change, x = (json.loads((folder / n).read_text(encoding="utf-8")) for n in ("change.json", "explain.json"))
    target = draw(folder, change, x, design)
    print(f"Page: {target}")
    if show:
        webbrowser.open(target.as_uri())


def build(folder, show=True):
    change = json.loads((folder / "change.json").read_text(encoding="utf-8"))
    x = explain.ask(change, change["prompts"], change["model"])
    (folder / "explain.json").write_text(json.dumps(x, ensure_ascii=False, indent=1), encoding="utf-8")
    target = draw(folder, change, x, change.get("design"))
    cost = x["cost"]
    print(f"Page: {target}\nPrice: {cost['usd'] * 100:.2f} US cents, {cost['input']} tokens in, {cost['output']} out ({cost['model']})\n"
          f"Intent: {x['intent']}")
    for idea in x["ideas"]:
        print(f"- [{idea['status']}] {idea['title']}")
    if show:
        webbrowser.open(target.as_uri())


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    show = "--no-open" not in argv
    argv = [a for a in argv if a != "--no-open"]
    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if "--session" in argv:
        i = argv.index("--session")
        session, argv = (argv[i + 1:i + 2] or [""])[0] or session, argv[:i] + argv[i + 2:]
    if not argv or argv[0] not in ("prepare", "build", "redraw", "run"):
        print(__doc__, file=sys.stderr)
        return 1
    try:
        if argv[0] == "build":
            build(Path(argv[1]), show)
        elif argv[0] == "redraw":
            redraw(Path(argv[1]), (argv[2:3] or ["tree"])[0], show)
        else:
            folder, high = prepare(" ".join(argv[1:]), session)
            if argv[0] == "run":
                if high > ASK_ABOVE and input("Continue? (y/n) ").strip().lower() not in ("y", "yes"):
                    return 0
                build(folder, show)
    except (ChangeError, explain.ExplainError) as err:
        print(err, file=sys.stderr)
        return 1
    return 0
