---
name: changes
description: Shows a Git change as a page in the browser, starting from the user's ideas - intent, idea tree, before/after, structure, history, diff, modules and price. Use when the user types /changes or asks to see, visualize or understand what was changed in a repo, a commit or a branch, especially changes made by AI.
argument-hint: "[haiku | sonnet | opus] [tree | tour | v1] [commit | a..b]"
---

# /changes

The scripts do the work and call Claude separately and cheaply. Do not read the diff or the code yourself, that would make this chat expensive. If the `python` command does not exist, use `python3`. Answer in the user's language.

1. Run this in the user's repo and pass the argument unchanged:

   ```
   python "${CLAUDE_SKILL_DIR}/scripts/changes.py" prepare "$ARGUMENTS" --session "${CLAUDE_SESSION_ID}"
   ```

   If it reports an error, pass it on and stop.

2. State the estimated price. If the output contains `CONFIRM`, ask before going on. Otherwise continue right away.

3. Build the page (usually takes less than a minute, set the timeout to 10 minutes):

   ```
   python "${CLAUDE_SKILL_DIR}/scripts/changes.py" build "<folder>"
   ```

   The page opens by itself. If the call fails, report the error and do not retry without asking, because every attempt costs money.

4. Answer briefly: the intent, ideas marked `missing`, `partial` or `unrequested`, the actual price and the path of the page. Do not change anything in the repo.

If the user only wants the same page in another design, this is enough and free:

```
python "${CLAUDE_SKILL_DIR}/scripts/changes.py" redraw "<folder>" tour
```
