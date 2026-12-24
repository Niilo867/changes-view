# changes-view

**Understand what AI changed in your repo.** A Claude Code plugin that shows a Git change as a page in your browser. It starts from your ideas, not from files: what did you want, what came of it, what is missing, and what did you never ask for?

![Tree design: ideas on the left, details of one idea on the right](docs/images/tree.png)

## Installation

Requires [Claude Code](https://code.claude.com/docs/en/overview) 2.1.275 or newer, Git and Python 3.11 or newer. No other packages needed.

```
/plugin install changes-view --marketplace Niilo867/changes-view
```

Then type `/changes-view:changes` in your repo.

<details><summary>Without the plugin, using the short command <code>/changes</code> (Windows)</summary>

Clone the repo and run this inside it:

```powershell
.\install.ps1
```

</details>

## Usage

Examples with the short name:

| Input | Shows |
|---|---|
| `/changes` | everything uncommitted, otherwise the last commit |
| `/changes <commit>` | that commit |
| `/changes main..feature` | what the branch `feature` changed |
| `/changes sonnet ...` | the same with another model: `haiku` (default), `sonnet` or `opus` |
| `/changes tour ...` | the same, but opens another design |

The interface is in English. The explanations follow the language of your prompts.

## Designs

Every run builds all three from the same answer, at no extra cost. In Tree and Tour you can switch at the top right.

| Design | Idea |
|---|---|
| `tree` (default) | Just the tree of your ideas at first. A click shows exactly one thing next to it, with one picture at most. |
| `tour` | Every idea is a stop on a line, one visible at a time. Use the arrow keys to move on. |
| `v1` | The original: everything on one page, with modules to click through. |

![Tour design: every idea is a stop](docs/images/tour.png)

## Price

You get an estimate first and are asked to confirm above 5 US cents. The actual price is shown at the bottom of the page.
These are API prices; with a subscription the call counts towards your limit. Measured for a change with 6 files: 0.35 cents with Haiku, 4.06 cents with Sonnet. The chat itself adds a little on top.

## Privacy

- **Sent to Claude:** the diff, commit messages and your prompts for this change. The prompts come from the Claude Code logs in `~/.claude/projects/`, only for this repo and the current chat.
- **Not sent:** the contents of files such as `.env`. Recognisable keys in prompts are masked. **A password in the middle of your code is not detected.**
- **The pages** are stored in `~/.claude/changes-view/<repo>/`, load nothing from the internet and contain your code and prompts. You can delete them at any time.

## Limitations

- The explanations are written by Claude and may be wrong. The diff always comes straight from Git.
- Edit and Write link a file to a prompt reliably, shell commands only "probably". Changes made by subagents are missing from the history.
- Claude Code deletes old logs after a while. The page then says "Guess".

## Development

```
python -m unittest                   # tests
ruff check .                         # lint
claude --plugin-dir .                # try the plugin from this folder
claude plugin validate . --strict    # validate the plugin
```

Without a chat, straight from the terminal in any repo:

```
python <path>/skills/changes/scripts/changes.py run
python <path>/skills/changes/scripts/changes.py redraw <folder> tour    # redraw an old page, free
```

See [docs/architecture.md](docs/architecture.md) for how it all fits together.

## License

[MIT](LICENSE)
