import json
import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from changes_view import intent


def at(minute):
    return datetime(2026, 12, 1, 10, minute, tzinfo=UTC).isoformat().replace("+00:00", "Z")


class IntentTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.logs = Path(tmp.name)
        self.root = "E:/work/shop"
        self.change = {"root": self.root, "window": [0, None], "files": [{"path": "src/a.ts"}, {"path": "src/b.ts"}]}

    def log(self, folder, session, *lines):
        d = self.logs / folder
        d.mkdir(exist_ok=True)
        (d / f"{session}.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n{broken\n", encoding="utf-8")

    def user(self, minute, text, cwd="E:\\work\\shop", **kw):
        return {"type": "user", "timestamp": at(minute), "cwd": cwd, "message": {"content": text}, **kw}

    def tool(self, minute, name, cwd="E:\\work\\shop", **args):
        return {"type": "assistant", "timestamp": at(minute), "cwd": cwd,
                "message": {"content": [{"type": "tool_use", "name": name, "input": args}]}}

    def read(self, session=None):
        return intent.read(self.change, session, self.logs)

    def test_prompt_is_linked_to_edited_file(self):
        self.log("E--work-shop", "s1", self.user(1, "Build a cart"),
                 self.tool(2, "Edit", file_path="E:\\work\\shop\\src\\a.ts"),
                 self.user(3, "Now discounts"), self.tool(4, "Write", file_path="e:/work/shop/src/b.ts"))
        p = self.read()
        self.assertEqual([(x["id"], x["text"], x["files"]) for x in p],
                         [("p1", "Build a cart", [["src/a.ts", True]]), ("p2", "Now discounts", [["src/b.ts", True]])])

    def test_shell_write_is_only_probable(self):
        self.log("E--work-shop", "s1", self.user(1, "x"), self.tool(2, "Bash", command="cat > src/a.ts <<EOF"),
                 self.user(3, "y"), self.tool(4, "Bash", command="cat src/b.ts"))
        self.assertEqual([x["files"] for x in self.read()], [[["src/a.ts", False]], []])

    def test_other_projects_are_never_read(self):
        self.log("E--work-private", "s1", self.user(1, "foreign", cwd="E:\\work\\private"))
        self.log("E--work-shop-2", "s2", self.user(1, "neighbour", cwd="E:\\work\\shop-2"))
        self.log("E--work", "s3", self.user(1, "parent", cwd="E:\\work"))
        self.assertEqual(self.read(), [])

    def test_current_session_counts_from_parent_folder(self):
        self.log("E--work", "s3", self.user(1, "I want a shop", cwd="E:\\work"),
                 self.tool(2, "Write", cwd="E:\\work", file_path="E:\\work\\shop\\src\\a.ts"))
        self.assertEqual(self.read(), [])
        self.assertEqual([x["text"] for x in self.read("s3")], ["I want a shop"])

    def test_current_session_about_other_repo_is_ignored(self):
        self.log("E--work", "s3", self.user(1, "something else", cwd="E:\\work"))
        self.assertEqual(self.read("s3"), [])

    def test_noise_is_removed(self):
        self.log("E--work-shop", "s1", self.user(1, "<system-reminder>x</system-reminder>Real"),
                 self.user(2, "[Request interrupted by user]"), self.user(3, "meta", isMeta=True),
                 self.user(4, "side", isSidechain=True), self.user(5, [{"type": "tool_result", "content": "x"}]),
                 self.user(6, "Real"), self.user(7, "<command-name>/changes</command-name>"))
        self.assertEqual([x["text"] for x in self.read()], ["Real"])

    def test_window_keeps_session_start(self):
        base = int(datetime(2026, 12, 1, 10, 5, tzinfo=UTC).timestamp())
        self.change["window"] = [base, base + 120]
        self.log("E--work-shop", "s1", self.user(1, "Start"), self.user(3, "old"), self.user(6, "inside"),
                 self.tool(6, "Edit", file_path="E:\\work\\shop\\src\\a.ts"), self.user(20, "later"))
        self.assertEqual([x["text"] for x in self.read()], ["Start", "inside"])

    def test_secrets_are_masked_and_length_limited(self):
        self.log("E--work-shop", "s1", self.user(1, "use sk-ant-abcdefghijklmnop1234 and password=hello123 passwort: hallo456 " + "x" * 5000))
        text = self.read()[0]["text"]
        self.assertNotIn("abcdefghijklmnop", text)
        self.assertNotIn("hello123", text)
        self.assertNotIn("hallo456", text)
        self.assertLess(len(text), 900)

    def test_many_prompts_are_capped(self):
        self.log("E--work-shop", "s1", *[self.user(i % 60, f"Question {i}") for i in range(90)])
        self.assertLessEqual(len(self.read()), intent.MAX_PROMPTS)


if __name__ == "__main__":
    unittest.main()
