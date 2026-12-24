"""Reads a change from Git. The repo is never modified."""
import os
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatch
from pathlib import Path

MAX_FILE_LINES = 2000     # diff lines shown per file
MAX_BYTES = 1_000_000     # larger new files are listed by name only
EXCERPT_FILE = 400        # lines per file sent to Claude
EXCERPT_TOTAL = 3000

SECRET = ("*.env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*.jks", "*.keystore", "*.kdbx",
          "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "*.tfvars", ".npmrc", ".netrc", ".pypirc",
          ".git-credentials", "credentials", "credentials.json", "secrets.*", "service-account*.json")
NOT_SECRET = (".env.example", ".env.sample", ".env.template")
GENERATED = ("*.lock", "*.lockb", "package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "go.sum",
             "*.min.js", "*.min.css", "*.map", "*.pb.go", "*_templ.go", "*.gen.ts", "*.gen.go", "*.pyc")
GENERATED_DIRS = {"node_modules", "dist", "target", "vendor", "coverage", ".next", "__pycache__"}
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "e2e", "testdata", "fixtures"}
AROUND_DIRS = {"docs", "doc", ".github", ".vscode", ".claude", "scripts", "docker"}
AROUND = ("*.md", "*.txt", "*.toml", "*.yml", "*.yaml", "*.lock", "*.ps1", ".*", "dockerfile*", "makefile", "license*",
          "package.json", "package-lock.json", "tsconfig*.json", "*.config.*", "go.mod", "go.sum", "*.mod")
STATUS = {"A": "new", "M": "changed", "D": "deleted", "R": "renamed", "C": "copied",
          "T": "type changed", "U": "conflict"}


class ChangeError(Exception):
    pass


def git(cwd, *args, ok=(0,), stdin=b""):
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    p = subprocess.run(["git", "--literal-pathspecs", *args], cwd=cwd, input=stdin,
                       capture_output=True, env=env)
    if p.returncode not in ok:
        raise ChangeError(p.stderr.decode("utf-8", "replace").strip() or f"git {args[0]} failed")
    return p.stdout.decode("utf-8", "replace")


def hidden_reason(*paths):
    for path in filter(None, paths):
        parts = path.lower().split("/")
        name = parts[-1]
        if any(fnmatch(name, p) for p in SECRET) and name not in NOT_SECRET:
            return "secret"
    for path in filter(None, paths):
        parts = path.lower().split("/")
        if any(fnmatch(parts[-1], p) for p in GENERATED) or GENERATED_DIRS & set(parts[:-1]):
            return "generated"
    return None


def role(path):
    parts = path.lower().split("/")
    name, dirs = parts[-1], set(parts[:-1])
    if dirs & TEST_DIRS or re.search(r"(^test_|[._-](test|tests|spec)\.)", name):
        return "tests"
    if dirs & AROUND_DIRS or any(fnmatch(name, p) for p in AROUND):
        return "support"
    return "feature"


def parse_hunks(patch):
    hunks, old, new = [], 0, 0
    for line in patch.split("\n"):
        m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
        if m:
            old, new = int(m[1]), int(m[2])
            hunks.append({"header": line.rstrip("\r"), "lines": []})
        elif hunks and line[:1] in ("+", "-", " "):
            kind, text = line[0], line[1:].rstrip("\r")
            hunks[-1]["lines"].append([kind, old if kind != "+" else None, new if kind != "-" else None, text])
            old += kind != "+"
            new += kind != "-"
    return hunks


def cut_hunks(entry):
    room, kept = MAX_FILE_LINES, []
    for h in entry["hunks"]:
        lines = h["lines"][:room]
        entry["cut"] += len(h["lines"]) - len(lines)
        room -= len(lines)
        if lines:
            kept.append({**h, "lines": lines})
    entry["hunks"] = kept
    return entry


def new_entry(path, status, old_path=None):
    return {"path": path, "old_path": old_path, "status": status, "role": role(path), "added": 0, "deleted": 0,
            "hidden": hidden_reason(path, old_path), "cut": 0, "hunks": []}


def tracked(root, revs):
    base = ["diff", "--no-ext-diff", "--no-textconv", "--no-color", "-M"]
    fields = git(root, *base, "--name-status", "-z", *revs, "--").split("\0")
    entries, i = {}, 0
    while i < len(fields) - 1:
        code = fields[i][0]
        if code in "RC":
            old, path, i = fields[i + 1], fields[i + 2], i + 3
        else:
            old, path, i = None, fields[i + 1], i + 2
        if path not in entries or code == "U":
            entries[path] = new_entry(path, STATUS.get(code, "changed"), old)

    fields = git(root, *base, "--numstat", "-z", *revs, "--").split("\0")
    i = 0
    while i < len(fields) - 1:
        added, deleted, path = fields[i].split("\t", 2)
        if path:
            i += 1
        else:
            path, i = fields[i + 2], i + 3
        e = entries[path]
        if added == "-":
            e["hidden"] = e["hidden"] or "binary file"
        else:
            e["added"], e["deleted"] = int(added), int(deleted)

    def load(e):
        if not e["hidden"]:
            paths = [p for p in (e["old_path"], e["path"]) if p]
            e["hunks"] = parse_hunks(git(root, *base, *revs, "--", *paths))
            cut_hunks(e)
        return e

    with ThreadPoolExecutor(8) as pool:
        return list(pool.map(load, entries.values()))


def untracked(root):
    result = []
    for path in filter(None, git(root, "ls-files", "--others", "--exclude-standard", "-z").split("\0")):
        e, full = new_entry(path, "new"), root / path
        result.append(e)
        if e["hidden"]:
            continue
        if full.is_symlink() or not full.is_file():
            e["hidden"] = "link or nested repo"
        elif full.stat().st_size > MAX_BYTES:
            e["hidden"] = "very large file"
        else:
            data = full.read_bytes()
            if b"\0" in data[:8000]:
                e["hidden"] = "binary file"
            elif data:
                lines = data.decode("utf-8", "replace").removesuffix("\n").split("\n")
                e["added"] = len(lines)
                e["hunks"] = [{"header": f"@@ -0,0 +1,{len(lines)} @@",
                               "lines": [["+", None, n, t.rstrip("\r")] for n, t in enumerate(lines, 1)]}]
                cut_hunks(e)
    return result


def commits(root, *args):
    raw = git(root, "log", "--no-color", "--max-count=50", "--date=short",
              "--format=%h%x1f%ad%x1f%s%x1f%b%x00", *args, "--")
    rows = [r.strip("\n").split("\x1f") for r in raw.split("\0") if r.strip()]
    return [dict(zip(("hash", "date", "subject", "body"), r)) for r in rows]


def collect(cwd, spec=None):
    p = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True)
    if p.returncode:
        err = p.stderr.decode("utf-8", "replace").strip()
        raise ChangeError(f"Not a Git repo: {cwd}" if "not a git repository" in err else err)
    root = Path(p.stdout.decode("utf-8", "replace").strip())

    def resolve(name):
        try:
            return git(root, "rev-parse", "--verify", "--quiet", "--end-of-options", name + "^{commit}").strip()
        except ChangeError:
            raise ChangeError(f"Commit or branch not found: {name}") from None

    empty = git(root, "hash-object", "-t", "tree", "--stdin").strip()

    def when(sha):
        return int(git(root, "show", "-s", "--format=%ct", sha)) if sha else 0

    def single(name):
        sha = resolve(name)
        parents = git(root, "rev-list", "--parents", "-n", "1", sha).split()[1:]
        parent = parents[0] if parents else None
        return (tracked(root, [parent or empty, sha]), commits(root, "-n", "1", sha), sha,
                [when(parent), when(sha)])

    if spec and ".." in spec:
        a, b = re.split(r"\.{2,3}", spec, maxsplit=1)
        a, b = resolve(a or "HEAD"), resolve(b or "HEAD")
        base = git(root, "merge-base", a, b, ok=(0, 1)).split()
        start = base[0] if base else a
        files, log, label, rev = tracked(root, [start, b]), commits(root, f"{a}..{b}"), spec, b
        window = [when(start), when(b)]
    elif spec:
        files, log, rev, window = single(spec)
        label = f"Commit {log[0]['hash']}"
    else:
        try:
            head = resolve("HEAD")
        except ChangeError:
            head = None
        files, log, label = tracked(root, [head or empty]) + untracked(root), [], "Uncommitted changes"
        rev, window = None, [when(head), None]
        if not files and head:
            files, log, rev, window = single("HEAD")
            label = f"Last commit {log[0]['hash']}"
    if not files:
        raise ChangeError("No change found: these versions are identical.")
    files.sort(key=lambda e: e["path"].lower())
    for n, e in enumerate(files, 1):
        e["id"] = f"f{n}"
    for n, k in enumerate(log, 1):
        k["id"] = f"c{n}"
    return {"repo": root.name, "root": str(root), "label": label, "commits": log, "files": files,
            "rev": rev, "window": window}


def excerpt(change):
    """Compact version for Claude, with line numbers of the new file."""
    out = [f"Repo: {change['repo']}", f"Scope: {change['label']}"]
    for k in change["commits"]:
        out.append(f"{k['id']} Commit {k['hash']} ({k['date']}): {k['subject']}")
        out += ["    " + x for x in k["body"].strip().splitlines()[:30]]
    texts = []
    for e in change["files"]:
        lines = []
        for h in e["hunks"]:
            lines.append(h["header"])
            lines += [f"{kind} {new if new else '':>5} {text[:400]}" for kind, _, new, text in h["lines"]]
        texts.append(lines)
    # Small files in full, large ones share the rest; otherwise the last files would be missing entirely.
    room, share = EXCERPT_TOTAL, {}
    for left, i in zip(range(len(texts), 0, -1), sorted(range(len(texts)), key=lambda i: len(texts[i]))):
        share[i] = min(len(texts[i]), EXCERPT_FILE, room // left)
        room -= share[i]
    for i, (e, lines) in enumerate(zip(change["files"], texts)):
        origin = f" (was {e['old_path']})" if e["old_path"] else ""
        out.append(f"\n=== {e['id']} {e['path']}{origin} [{e['status']}, +{e['added']} -{e['deleted']}]")
        if e["hidden"]:
            out.append(f"    CONTENT HIDDEN: {e['hidden']}")
            continue
        out += lines[:share[i]]
        rest = len(lines) - share[i] + e["cut"]
        if rest:
            out.append(f"    NOT IN EXCERPT: {rest} more lines")
    return "\n".join(out) + "\n"
