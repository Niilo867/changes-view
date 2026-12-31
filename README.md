# changes-view

**Understand what AI changed in your repo.** A Claude Code plugin that shows a Git change as a page in your browser. It starts from your ideas, not from files: what did you want, what came of it, what is missing, and what did you never ask for?

![One lane per idea: what you wanted, what changed and what it could break](docs/images/overview.png)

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

The interface is in English. The explanations follow the language of your prompts.

## The page

Every idea is one lane, read from left to right: what you wanted, what changed, what it could break.

- **Warnings are marked everywhere they matter**, on the idea, the changed file and the affected file:
  - `could break`: a file that was not changed but uses something that was. `missing import` if that file was deleted or moved.
  - `no new test`: code was changed, but no test that belongs to it.
  - `partial`, `missing`, `not requested`: how an idea compares with what you asked for.
- **Colours have a fixed meaning.** Cool colours tell the ideas apart, warm colours mean "look here", green means there is nothing to check.
- **The tiles at the top filter**, a click on an idea or file opens its details and diff next to it, `Esc` closes them.
- **Light and dark** follow your system. The ◐ button switches.

`could break` and `no new test` are computed locally from imports and file names. They cost no tokens and can miss links.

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
python <path>/skills/changes/scripts/changes.py redraw <folder>    # redraw an old page, free
```

See [docs/architecture.md](docs/architecture.md) for how it all fits together.

## License

[MIT](LICENSE)
