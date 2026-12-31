"""Hints computed from Git and imports alone: what could break, which code has no test. Does not use Claude."""
import posixpath
import re

from .collect import role

# Rust is left out on purpose: its unit tests usually live in the same file.
CODE = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".svelte", ".vue", ".py", ".go", ".java", ".kt", ".cs", ".php", ".rb", ".swift")
NO_NAME = {"index", "__init__"}     # too common to match a test by file name


def gone(change):
    """Paths that existed before the change and do not any more."""
    return [f["old_path"] or f["path"] for f in change["files"] if f["old_path"] or f["status"] == "deleted"]


def used(change, importer, target):
    """Changed files behind an import. Go packages and workspace packages are imported as a folder."""
    if not target.endswith("/"):
        return [f for f in change["files"] if target in (f["path"], f["old_path"])]
    return [f for f in change["files"] if f["role"] == "feature" and f["path"].startswith(target)
            and (not importer.endswith(".go") or posixpath.dirname(f["path"]) + "/" == target)]


def affected(change):
    """Unchanged files that import something that was changed, deleted or moved."""
    changed, lost, result = {f["path"] for f in change["files"]}, set(gone(change)), {}
    for a, b in change["map"]["edges"]:
        broken = b in lost and b not in change["map"]["files"]
        if a in changed or (role(a) == "tests" and not broken):
            continue
        for f in used(change, a, b):
            if broken or (f["status"] not in ("new", "copied") and f["added"] + f["deleted"]):
                entry = result.setdefault(a, {"path": a, "files": [], "broken": False})
                entry["broken"] |= broken
                if f not in entry["files"]:
                    entry["files"].append(f)
    return sorted(result.values(), key=lambda e: (not e["broken"], e["path"]))


def stem(path):
    name = posixpath.basename(path).split(".")[0]
    return re.sub(r"^test_|[_-](test|tests|spec)$|(?<=[a-z0-9])(Test|Tests|Spec)$", "", name).lower()


def untested(change):
    """Changed code without a changed test, along with the existing tests that seem to belong to it."""
    changed = {f["path"]: f for f in change["files"]}
    tests = [n for n in sorted(set(change["map"]["files"]) | set(changed)) if n.endswith(CODE) and role(n) == "tests"
             and changed.get(n, {}).get("status") != "deleted"]
    importing = {}
    for a, b in change["map"]["edges"]:
        if role(a) == "tests":
            for f in used(change, a, b):
                importing.setdefault(f["path"], set()).add(a)
    result = []
    for f in change["files"]:
        if (f["role"] != "feature" or not f["path"].endswith(CODE) or f["hidden"] or f["status"] == "deleted"
                or not f["added"] + f["deleted"]):
            continue
        name = stem(f["path"])
        mine = [t for t in tests if t in importing.get(f["path"], ()) or (name not in NO_NAME and stem(t) == name)]
        if not any(t in changed for t in mine):
            result.append({"file": f, "tests": mine})
    return result, bool(tests)
