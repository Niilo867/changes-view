"""Finds the prompts behind a change in this repo's Claude Code logs.

Each prompt is linked to the files Claude changed after it.
"""
import json
import os
import re
from datetime import datetime
from pathlib import Path

MAX_PROMPTS = 40
MAX_TEXT = 700
INJECTED = re.compile(r"<(system-reminder|ide_opened_file|ide_selection|command-name|command-message|command-args|"
                      r"local-command-stdout|local-command-stderr|local-command-caveat|task-notification)[^>]*>.*?</\1>", re.S)
INTERRUPT = re.compile(r"^\[Request interrupted by user[^\]]*\]$")
SECRET = re.compile(r"\b(?:sk|pk|rk)[-_][\w-]{12,}|\bgh[pousr]_\w{16,}|\bgithub_pat_\w{16,}|\bAKIA\w{12,}|\bxox\w-[\w-]{10,}"
                    r"|\beyJ[\w-]{10,}\.[\w.-]+")
NAMED_SECRET = re.compile(r"(?i)\b(pass(?:wor[dt])?|kennwort|token|secret|api[-_ ]?key)(\s*(?:[:=]|ist|is)\s*)\S+")
WRITES = re.compile(r">|\bsed\s+-i|\bmv\b|\brm\b|\bcp\b|write_text|Set-Content|Out-File")
EDITORS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def logs_dir():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def norm(path):
    return str(path).replace("\\", "/").rstrip("/").lower()


def inside(path, root):
    return path == root or path.startswith(root + "/")


def prompt_text(content):
    if isinstance(content, list):
        blocks = [b for b in content if isinstance(b, dict)]
        if any(b.get("type") == "tool_result" for b in blocks):
            return ""
        content = "\n".join(b.get("text") or "" for b in blocks if b.get("type") == "text")
    if not isinstance(content, str):
        return ""
    text = INJECTED.sub("", content).strip()
    return "" if INTERRUPT.match(text) else text


def mask(text):
    text = NAMED_SECRET.sub(r"\1\2[hidden]", SECRET.sub("[hidden]", text))
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT] + " …"


def turns(file, root, changed):
    result = []
    with open(file, encoding="utf-8", errors="replace") as lines:
        for line in lines:
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if not isinstance(entry, dict) or entry.get("type") not in ("user", "assistant"):
                continue
            content = (entry.get("message") or {}).get("content")
            cwd = norm(entry.get("cwd") or "")
            if entry["type"] == "user":
                if entry.get("isMeta") or entry.get("isSidechain") or entry.get("isCompactSummary"):
                    continue
                text = prompt_text(content)
                if text and entry.get("timestamp"):
                    at = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).timestamp()
                    result.append({"at": at, "time": entry["timestamp"], "text": text, "files": {},
                                   "here": inside(cwd, root)})
            elif result and isinstance(content, list):
                found = result[-1]["files"]
                for block in content:
                    if not isinstance(block, dict) or block.get("type") != "tool_use":
                        continue
                    args = block.get("input") or {}
                    if block.get("name") in EDITORS:
                        path = norm(args.get("file_path") or args.get("notebook_path") or "")
                        if inside(path, root) and path[len(root) + 1:] in changed:
                            found[changed[path[len(root) + 1:]]] = True
                    elif block.get("name") in ("Bash", "PowerShell"):
                        # A shell command doesn't reliably say what it writes, so the link is only "probable".
                        command = norm(args.get("command") or "")
                        if WRITES.search(command) and (inside(cwd, root) or root.rsplit("/", 1)[-1] in command):
                            for key, path in changed.items():
                                if re.search(r"(?<![\w.-])" + re.escape(key) + r"(?![\w-])", command):
                                    found.setdefault(path, False)
    return result


def read(change, session=None, logs=None):
    logs, root = logs or logs_dir(), norm(change["root"])
    changed = {norm(p): f["path"] for f in change["files"] for p in (f["path"], f.get("old_path")) if p}
    start, end = change["window"]
    folder = re.sub(r"[^a-z0-9]", "-", root)
    files = []
    for d in logs.iterdir() if logs.is_dir() else []:
        if not d.is_dir():
            continue
        name = d.name.lower()
        if name == folder or name.startswith(folder + "-"):
            files += [(f, f.stem == session) for f in d.glob("*.jsonl")]
        elif session and re.fullmatch(r"[\w-]+", session) and (d / f"{session}.jsonl").exists():
            files.append((d / f"{session}.jsonl", True))

    kept = []
    for file, current in files:
        if file.stat().st_mtime < start:
            continue
        rows = turns(file, root, changed)
        # The current chat may have started in another folder, but it must concern this repo.
        if not current:
            rows = [t for t in rows if t["here"]]
        elif not any(t["here"] or t["files"] for t in rows):
            continue
        hits = [t for t in rows if t["at"] >= start and (end is None or t["at"] <= end + 60)]
        if hits and rows[0] is not hits[0]:
            hits.insert(0, rows[0])  # the first prompt usually states the goal
        kept += hits
    kept.sort(key=lambda t: t["at"])
    unique = {}
    for t in kept:
        unique.setdefault(t["text"], t)["files"].update(t["files"])
    kept = list(unique.values())
    if len(kept) > MAX_PROMPTS:
        best = sorted(range(len(kept)), key=lambda i: (i != 0, not kept[i]["files"], -i))[:MAX_PROMPTS]
        kept = [kept[i] for i in sorted(best)]
    return [{"id": f"p{n}", "time": t["time"], "text": mask(t["text"]),
             "files": [[p, sure] for p, sure in t["files"].items()]} for n, t in enumerate(kept, 1)]
