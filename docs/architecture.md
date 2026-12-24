# Architecture

```
Git ─────────> collect.py ─┐
Claude logs ─> intent.py ──┼─> change.json ──> explain.py ──> explain.json
Imports ─────> modules.py ─┘        │          (Claude)           │
                                    └─────────> pages/ <──────────┘
                                                  │
                                 index.html, tree.html, tour.html
```

| In `skills/changes/scripts/changes_view` | Purpose |
|---|---|
| `cli.py` | commands `prepare`, `build`, `redraw`, `run` |
| `collect.py` | reads the change from Git |
| `intent.py` | finds the matching prompts in the Claude Code logs |
| `modules.py` | files and imports of the repo, module view |
| `explain.py` | price, Claude call, validation of the answer |
| `diagram.py`, `highlight.py` | SVG diagrams and syntax colours |
| `pages/` | the designs: `original.py` (v1), `tree.py`, `tour.py`, common parts in `shared.py`, the switcher in `nav.py` |
| `assets/` | CSS and JavaScript, embedded into the pages |

## Rules

- The repo is only read. All output goes to `~/.claude/changes-view/`.
- The diff shown always comes from Git, never from Claude. References by Claude to files or lines that don't exist are dropped and counted.
- All text from the repo, logs and Claude is escaped. The pages load nothing from the internet.
- All designs are built from the same answer, so a new design costs no extra call.
- Python standard library only, no packages.

## Adding a design

Create a file in `pages/` with `page(change, x) -> str`, then register it in `PAGES` and `NAMES` (`pages/nav.py`) and in `draw` (`cli.py`).
