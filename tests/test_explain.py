import json
import subprocess
import unittest
from unittest import mock

from changes_view import explain

CHANGE = {"repo": "demo", "root": "x", "label": "l", "commits": [], "files": [
    {"id": "f1", "path": "a.ts", "old_path": None, "status": "new", "added": 1, "deleted": 0, "hidden": None, "cut": 0,
     "role": "feature", "hunks": [{"header": "@@ -0,0 +1 @@", "lines": [["+", None, 1, "x"]]}]},
    {"id": "f2", "path": "b.ts", "old_path": None, "status": "new", "added": 1, "deleted": 0, "hidden": None, "cut": 0,
     "role": "feature", "hunks": []}]}
PROMPTS = [{"id": "p1", "time": "2026-12-01T10:00:00Z", "text": "Build X", "files": [["a.ts", True]]}]
RAW = {"title": "T", "intent": "Wants X", "quotes": ["p1", "p9"], "ideas": [
    {"title": "I", "wanted": "X", "result": "X exists", "status": "built", "prompts": ["p1"],
     "files": [{"id": "f1", "summary": "S", "notes": [{"line": 1, "text": "ok"}, {"line": 77, "text": "wrong"}]},
               {"id": "f9", "summary": "invented", "notes": []}, {"id": "f1", "summary": "duplicate", "notes": []}],
     "before": [], "after": [{"label": "Start", "kind": "new"}]},
    {"title": "Missing", "wanted": "Y", "result": "", "status": "missing", "prompts": ["p1"], "files": [], "before": [], "after": []}],
    "concepts": [{"name": str(i), "text": "t", "question": "q"} for i in range(9)]}


class CleanTest(unittest.TestCase):
    def test_invented_references_are_dropped_and_counted(self):
        x = explain.clean(CHANGE, PROMPTS, RAW)
        self.assertEqual(x["quotes"], ["p1"])
        self.assertEqual([f["id"] for f in x["ideas"][0]["files"]], ["f1"])
        self.assertEqual([n["text"] for n in x["ideas"][0]["files"][0]["notes"]], ["ok"])
        self.assertEqual(x["dropped"], 4)
        self.assertEqual(len(x["concepts"]), 5)
        self.assertEqual(x["ideas"][1]["status"], "missing")

    def test_missing_idea_has_no_flow(self):
        raw = {**RAW, "ideas": [{**RAW["ideas"][1], "after": [{"label": "x", "kind": "new"}]}]}
        self.assertEqual(explain.clean(CHANGE, PROMPTS, raw)["ideas"][0]["after"], [])

    def test_without_prompts_nothing_can_be_missing_or_unasked(self):
        x = explain.clean(CHANGE, [], RAW)
        self.assertEqual(x["quotes"], [])
        self.assertEqual([(i["title"], i["status"]) for i in x["ideas"]], [("I", "built")])

    def test_commit_message_counts_as_evidence(self):
        change = {**CHANGE, "commits": [{"id": "c1", "subject": "X", "body": ""}]}
        self.assertEqual(explain.clean(change, [], {**RAW, "quotes": ["c1"]})["quotes"], ["c1"])


class CallTest(unittest.TestCase):
    def run_with(self, stdout, code=0):
        done = subprocess.CompletedProcess([], code, stdout.encode(), b"boom")
        with mock.patch.object(explain.shutil, "which", return_value="claude"), \
                mock.patch.object(explain.subprocess, "run", return_value=done) as run:
            result = explain.ask(CHANGE, PROMPTS, "haiku")
        self.args = run.call_args
        return result

    def test_price_and_tokens_come_from_the_answer(self):
        x = self.run_with(json.dumps({"is_error": False, "structured_output": RAW, "total_cost_usd": 0.0123, "duration_ms": 5000,
                                      "usage": {"input_tokens": 2, "cache_creation_input_tokens": 1000, "cache_read_input_tokens": 5, "output_tokens": 300}}))
        self.assertEqual(x["cost"], {"model": "haiku", "usd": 0.0123, "input": 1007, "output": 300, "seconds": 5})

    def test_call_has_no_tools_and_a_budget(self):
        self.run_with(json.dumps({"structured_output": RAW, "total_cost_usd": 0, "usage": {}}))
        cmd = self.args.args[0]
        self.assertEqual(cmd[cmd.index("--tools") + 1], "")
        for flag in ("--safe-mode", "--strict-mcp-config", "--max-budget-usd", "--no-session-persistence"):
            self.assertIn(flag, cmd)
        self.assertNotIn("CLAUDECODE", self.args.kwargs["env"])

    def test_failures_are_reported(self):
        for out, code in (("not json", 1), (json.dumps({"is_error": True, "result": "Limit reached"}), 1),
                          (json.dumps({"subtype": "error_max_budget_usd"}), 0)):
            with self.assertRaises(explain.ExplainError):
                self.run_with(out, code)

    def test_estimate_is_a_range_and_grows_with_model(self):
        low, high = explain.estimate(CHANGE, PROMPTS, "haiku")
        self.assertLess(0, low)
        self.assertLess(low, high)
        self.assertLess(high, explain.estimate(CHANGE, PROMPTS, "sonnet")[0])

    def test_estimate_knows_expensive_long_haiku_requests(self):
        lines = [["+", None, n, "x" * 390] for n in range(1, 351)]
        big = {**CHANGE, "files": [{**CHANGE["files"][0], "id": f"f{i}", "hunks": [{"header": "@@", "lines": lines}]} for i in range(4)]}
        self.assertGreater(explain.estimate(big, [], "haiku")[0], 5 * 0.2 * 0.1)


if __name__ == "__main__":
    unittest.main()
