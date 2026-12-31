# Architecture

```
Git ─────────> collect.py ─┐
Claude logs ─> intent.py ──┼─> change.json ──> explain.py ──> explain.json
Imports ─────> modules.py ─┘        │          (Claude)           │
                                    └────────> page.py <──────────┘
                                                  │
                                              index.html
```

| In `skills/changes/scripts/changes_view` | Purpose |
|---|---|
| `cli.py` | commands `prepare`, `build`, `redraw`, `run` |
| `collect.py` | reads the change from Git |
| `intent.py` | finds the matching prompts in the Claude Code logs |
| `modules.py` | files and imports of the repo |
| `checks.py` | what could break, code without a changed test (no Claude) |
| `explain.py` | price, Claude call, validation of the answer |
| `page.py` | the page: lanes, tiles, details |
| `parts.py` | its building blocks: diff, before/after, neighbours, history, frame and script policy |
| `highlight.py` | syntax colours |
| `assets/` | CSS and JavaScript, embedded into the page |

## Rules

- The repo is only read. All output goes to `~/.claude/changes-view/`.
- The diff shown always comes from Git, never from Claude. References by Claude to files or lines that don't exist are dropped and counted.
- All text from the repo, logs and Claude is escaped. The page loads nothing from the internet.
- What Git and imports can answer never goes to Claude.
- Python standard library only, no packages.
