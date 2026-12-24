"""Module view: folders and files as cards, linked by their imports. Does not use Claude."""
import json
import posixpath
import re
from collections import Counter
from html import escape

from . import diagram
from .collect import ChangeError, git, hidden_reason

CONTAINERS = {"packages", "apps", "src", "internal", "cmd", "pkg", "lib", "libs", "crates", "services", "app"}
SOURCE = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".svelte", ".vue", ".py", ".go", ".rs", "package.json", "go.mod")
JS_EXT = ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".mts", ".svelte", ".vue", "/index.ts", "/index.tsx", "/index.js", "/index.jsx")
MAX_FILES, MAX_BYTES, MAX_CARDS, MAX_VIEWS = 4000, 400_000, 28, 120
JS_IMPORT = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)["']([^"'\n]+)["']""")
PY_IMPORT = re.compile(r"^\s*(?:from\s+([.\w]+)\s+import\s+([\w, ]+)|import\s+([\w., ]+))", re.M)
RUST_IMPORT = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:(mod)\s+(\w+)\s*;|use\s+crate::([\w:]+))", re.M)


def repo_map(root, rev):
    """All repo files at rev (None: working tree) and the imports between them."""
    if rev:
        names = git(root, "ls-tree", "-r", "-z", "--name-only", rev).split("\0")
    else:
        names = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")
        names = [n for n in names if n and (root / n).is_file()]
    names = sorted(set(filter(None, names)))[:MAX_FILES]
    wanted = [n for n in names if n.endswith(SOURCE) and not hidden_reason(n) and "\n" not in n]
    texts = dict.fromkeys(names, "")
    if rev:
        texts.update(read_blobs(root, rev, wanted))
    else:
        for n in wanted:
            path = root / n
            if not path.is_symlink() and path.stat().st_size <= MAX_BYTES:
                texts[n] = path.read_text(encoding="utf-8", errors="replace")
    return {"files": names, "edges": imports(texts)}


def read_blobs(root, rev, names):
    sizes = git(root, "cat-file", "--batch-check=%(objecttype) %(objectsize)",
                stdin="".join(f"{rev}:{n}\n" for n in names).encode("utf-8")).splitlines()
    small = [n for n, s in zip(names, sizes) if s.startswith("blob ") and int(s.split()[1]) <= MAX_BYTES]
    result = {}
    for n in small:
        try:
            result[n] = git(root, "cat-file", "blob", f"{rev}:{n}")
        except ChangeError:
            continue
    return result


def imports(texts):
    names, edges = set(texts), set()
    packages, go_mods = {}, {}
    for n, text in texts.items():
        folder = posixpath.dirname(n)
        if posixpath.basename(n) == "package.json":
            try:
                name = json.loads(text or "{}").get("name")
            except (ValueError, AttributeError):
                name = None
            if name:
                packages[name] = folder
        elif posixpath.basename(n) == "go.mod":
            m = re.search(r"^module\s+(\S+)", text, re.M)
            if m:
                go_mods[m[1]] = folder

    def first(base, endings):
        base = posixpath.normpath(base)
        return next((base + e for e in endings if base + e in names), None)

    def javascript(n, target):
        if target.startswith("."):
            base = posixpath.join(posixpath.dirname(n), target)
            return first(base, JS_EXT) or first(re.sub(r"\.[mc]?jsx?$", "", base), JS_EXT)
        if target[:2] in ("@/", "~/"):
            parts = n.split("/")
            for i in range(len(parts) - 1, -1, -1):
                hit = first("/".join([*parts[:i], "src", target[2:]]), JS_EXT)
                if hit:
                    return hit
            return None
        name = next((p for p in packages if target == p or target.startswith(p + "/")), None)
        return packages[name] + "/" if name and packages[name] else None

    def python(n, dotted):
        dots = len(dotted) - len(dotted.lstrip("."))
        path = dotted.lstrip(".").replace(".", "/")
        folder = posixpath.dirname(n)
        if dots:
            for _ in range(dots - 1):
                folder = posixpath.dirname(folder)
            return first(posixpath.join(folder, path), (".py", "/__init__.py")) if path else None
        while True:
            hit = first(posixpath.join(folder, path), (".py", "/__init__.py"))
            if hit or not folder:
                return hit
            folder = posixpath.dirname(folder)

    for n, text in texts.items():
        found = []
        if n.endswith((".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".svelte", ".vue")):
            found = [javascript(n, t) for t in JS_IMPORT.findall(text)]
        elif n.endswith(".py"):
            for source, what, plain in PY_IMPORT.findall(text):
                for part in (what if source else plain).split(","):
                    part = part.split(" as ")[0].strip()
                    if source:
                        joined = source + part if source.endswith(".") else f"{source}.{part}"
                        found.append(python(n, joined) or python(n, source))
                    elif part:
                        found.append(python(n, part))
        elif n.endswith(".go"):
            for target in re.findall(r'"([^"\s]+)"', text[:20000]):
                for module, folder in go_mods.items():
                    if target.startswith(module + "/"):
                        path = posixpath.join(folder, target[len(module) + 1:]) + "/"
                        found.append(path if any(x.startswith(path) for x in names) else None)
        elif n.endswith(".rs"):
            folder = posixpath.dirname(n)
            top = n.split("src/")[0] + "src" if "src/" in n else folder
            for is_mod, name, path in RUST_IMPORT.findall(text):
                if is_mod:
                    own = folder if posixpath.basename(n) in ("main.rs", "lib.rs", "mod.rs") else n[:-3]
                    found.append(first(posixpath.join(own, name), (".rs", "/mod.rs")))
                else:
                    parts = [p for p in path.split("::") if p]
                    for i in range(len(parts), 0, -1):
                        hit = first(posixpath.join(top, *parts[:i]), (".rs", "/mod.rs"))
                        if hit:
                            found.append(hit)
                            break
        edges.update((n, t) for t in found if t and t != n)
    return [list(e) for e in sorted(edges)]


def children(folder, dirs, files):
    """Cards of a folder. Pure container folders such as packages/ are skipped."""
    result = []
    for d in dirs.get(folder, ()):
        while not files.get(d) and len(dirs.get(d, ())) == 1:
            d = next(iter(dirs[d]))
        if d.rsplit("/", 1)[-1] in CONTAINERS and not files.get(d):
            result += children(d, dirs, files)[0]
        else:
            result.append(d)
    return result, files.get(folder, [])


def html(change, summaries):
    names, edges = change["map"]["files"], change["map"]["edges"]
    changed = {f["path"]: f for f in change["files"]}
    everything = sorted(set(names) | set(changed))
    dirs, files, count, touched = {}, {}, Counter(), Counter()
    for n in everything:
        parts = n.split("/")
        files.setdefault("/".join(parts[:-1]), []).append(n)
        for i in range(len(parts)):
            folder = "/".join(parts[:i])
            count[folder] += 1
            touched[folder] += n in changed
            if i < len(parts) - 1:
                dirs.setdefault(folder, {})["/".join(parts[:i + 1])] = True
    degree = Counter(x for e in edges for x in e)

    # Views are limited, so folders with changes come first.
    parent, queue, views = {}, [""], []
    while queue and len(views) < MAX_VIEWS:
        queue.sort(key=lambda d: (-bool(touched[d]), d.count("/")))
        folder = queue.pop(0)
        views.append(folder)
        for sub in children(folder, dirs, files)[0]:
            parent[sub] = folder
            queue.append(sub)
    number = {d: f"m{i}" for i, d in enumerate(views)}

    def view(folder):
        subs, own = children(folder, dirs, files)
        entries = [(d + "/", d) for d in subs] + [(n, None) for n in own]
        entries.sort(key=lambda e: (-(touched[e[1]] if e[1] is not None else e[0] in changed), e[1] is None,
                                    -degree[e[0]], e[0]))
        rest, entries = entries[MAX_CARDS:], entries[:MAX_CARDS]
        keys = [k for k, _ in entries]

        def owner(path):
            return next((k for k in keys if path == k or (k.endswith("/") and path.startswith(k))), None)

        lines = Counter()
        for a, b in edges:
            pair = owner(a), owner(b)
            if all(pair) and pair[0] != pair[1]:
                lines[pair] += 1
        items = []
        for key, d in entries:
            if d is not None:
                n = touched[d]
                attrs = f'data-go="{number[d]}" tabindex="0" role="button"' if d in number else ""
                short = d[len(folder):].strip("/")
                items.append({"key": key, "title": short, "lines": [f"{count[d]} file{'s' * (count[d] != 1)}"],
                              "badge": f"{n} changed" if n else "", "attrs": attrs, "css": "hot" if n else ""})
            else:
                f = changed.get(key)
                text = diagram.wrap(summaries.get(f["id"], ""), 29, 2) if f else []
                items.append({"key": key, "title": key.rsplit("/", 1)[-1], "lines": text, "badge": f["status"] if f else "",
                              "attrs": f'data-file="{f["id"]}" tabindex="0" role="button"' if f else "",
                              "css": "file hot" if f else "file"})
        trail, at = [], folder
        while at:
            trail.append(at)
            at = parent[at]
        crumbs = [f'<button data-go="m0">{escape(change["repo"])}</button>']
        above = ""
        for d in reversed(trail):
            crumbs.append(f'<button data-go="{number[d]}">{escape(d[len(above):].strip("/"))}</button>')
            above = d
        crumbs[-1] = crumbs[-1].replace("<button", '<button aria-current="page"', 1)
        more = f'<p class="more">{len(rest)} more without changes hidden</p>' if rest else ""
        hide = "" if folder == "" else ' hidden="hidden"'
        return (f'<div class="view" id="{number[folder]}"{hide}><div class="crumbs">{" / ".join(crumbs)}</div>'
                f'<div class="canvas">{diagram.cards(items, list(lines))}</div>{more}</div>')

    return "".join(view(d) for d in views)
