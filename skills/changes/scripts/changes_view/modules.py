"""Files of the repo and the imports between them. Does not use Claude."""
import json
import posixpath
import re

from .collect import ChangeError, git, hidden_reason

SOURCE = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".svelte", ".vue", ".py", ".go", ".rs", "package.json", "go.mod")
JS_EXT = ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".svelte", ".vue", "/index.ts", "/index.tsx", "/index.js", "/index.jsx")
MAX_FILES, MAX_BYTES = 4000, 400_000
JS_IMPORT = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)["']([^"'\n]+)["']""")
PY_IMPORT = re.compile(r"^\s*(?:from\s+([.\w]+)\s+import\s+(\([^)]*\)|[\w, ]+|\*)|import\s+([\w., ]+))", re.M)
RUST_IMPORT = re.compile(r"^\s*(?:pub(?:\([^)]*\))?\s+)?(?:(mod)\s+(\w+)\s*;|use\s+crate::([\w:]+))", re.M)


def repo_map(root, rev, gone=()):
    """All repo files at rev (None: working tree) and the imports between them, including imports of files that are gone."""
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
    return {"files": names, "edges": imports(texts, gone)}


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


def imports(texts, gone=()):
    names, edges = set(texts), set()
    gone = set(gone) - names
    packages, go_mods, endings = {}, {}, {}
    for n, text in texts.items():
        folder = posixpath.dirname(n)
        if posixpath.basename(n) == "package.json":
            try:
                name = json.loads(text or "{}").get("name")
            except (ValueError, AttributeError):
                name = None
            if name:
                packages[name] = folder
        elif n.endswith(".py"):
            parts = n.split("/")
            for i in range(1, len(parts)):
                endings.setdefault("/".join(parts[i:]), []).append(n)
        elif posixpath.basename(n) == "go.mod":
            m = re.search(r"^module\s+(\S+)", text, re.M)
            if m:
                go_mods[m[1]] = folder

    def first(base, suffixes):
        base = posixpath.normpath(base)
        return next((base + s for known in (names, gone) for s in suffixes if base + s in known), None)

    def javascript(n, target):
        if target.startswith("."):
            base = posixpath.join(posixpath.dirname(n), target)
            return first(base, JS_EXT) or first(re.sub(r"\.[mc]?jsx?$", "", base), JS_EXT)
        if target[:2] in ("@/", "~/"):
            parts = n.split("/")
            for middle in (["src"], []):
                for i in range(len(parts) - 1, -1, -1):
                    hit = first("/".join([*parts[:i], *middle, target[2:]]), JS_EXT)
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
            return first(posixpath.join(folder, path), (".py", "/__init__.py")) if path else first(folder, ("/__init__.py",))
        while True:
            hit = (first(posixpath.join(folder, path), (".py", "/__init__.py"))
                   or first(posixpath.join(folder, "src", path), (".py", "/__init__.py")))
            if hit or not folder:
                break
            folder = posixpath.dirname(folder)
        if not hit and "/" in path:
            # The import root may be any folder, for example when tests extend sys.path. Only a unique match counts.
            found = endings.get(path + ".py", []) + endings.get(path + "/__init__.py", [])
            hit = found[0] if len(found) == 1 else None
        return hit

    for n, text in texts.items():
        found = []
        if n.endswith((".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".svelte", ".vue")):
            found = [javascript(n, t) for t in JS_IMPORT.findall(text)]
        elif n.endswith(".py"):
            for source, what, plain in PY_IMPORT.findall(text):
                what = re.sub(r"#[^\n]*", "", what).strip("()")
                for part in (what if source else plain).split(","):
                    part = part.split(" as ")[0].strip()
                    if source and part:
                        joined = source + part if source.endswith(".") else f"{source}.{part}"
                        found.append(python(n, joined) or python(n, source))
                    elif part:
                        found.append(python(n, part))
        elif n.endswith(".go"):
            for target in re.findall(r'"([^"\s]+)"', text[:20000]):
                for module, folder in go_mods.items():
                    if target.startswith(module + "/"):
                        path = posixpath.join(folder, target[len(module) + 1:]) + "/"
                        found.append(path if any(x.startswith(path) for x in names | gone) else None)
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
