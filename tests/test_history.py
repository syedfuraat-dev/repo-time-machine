"""Integration tests against real Git trees, with no network or checked-in fixtures."""

import io
import json
import os
import subprocess
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from repo_time_machine.__main__ import main
from repo_time_machine.history import HistoryError, collect, display_path
from repo_time_machine.report import render


class Repository(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "sample"
        self.repo.mkdir()
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_AUTHOR_NAME="Example",
            GIT_COMMITTER_NAME="Example",
            GIT_AUTHOR_EMAIL="author@example.invalid",
            GIT_COMMITTER_EMAIL="author@example.invalid",
        )
        clean = patch.dict(os.environ, env, clear=True)
        clean.start()
        self.addCleanup(clean.stop)
        self.git("init", "-b", "main")

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.repo, check=True, capture_output=True
        ).stdout

    def commit(self, title="snapshot"):
        self.git("add", "-A")
        self.git("commit", "--allow-empty", "-m", title)

    def check_snapshots(self, data):
        """Use an independent whole-tree lookup as an oracle at every step."""
        current = data["base"].copy()
        for frame in data["commits"]:
            for item in frame["changes"]:
                if "old" in item or item["kind"] == "delete":
                    del current[item.get("old", item["path"])]
            for item in frame["changes"]:
                if item["kind"] != "delete":
                    current[item["path"]] = item["size"]
            expected = {}
            for row in self.git("ls-tree", "-r", "-l", "-z", frame["id"]).split(b"\0"):
                if row:
                    meta, name = row.split(b"\t", 1)
                    size = meta.split()[-1]
                    expected[display_path(name)] = int(size) if size != b"-" else 0
            self.assertEqual(expected, current)
            self.assertEqual(len(expected), frame["files"])
            self.assertEqual(sum(expected.values()), frame["bytes"])

    def test_rename_delete_binary_empty_and_same_size_edit(self):
        path = self.repo / "old name"
        path.write_bytes(b"hello")
        (self.repo / "empty").touch()
        self.commit()
        second = self.repo / "second"
        path.rename(second)
        (self.repo / "image").write_bytes(bytes(range(256)))
        self.commit()
        second.write_bytes(b"HELLO")
        self.commit()
        second.unlink()
        self.commit()
        data = collect(self.repo)
        self.check_snapshots(data)
        frames = data["commits"]
        move = next(c for c in frames[1]["changes"] if c["kind"] == "rename")
        self.assertEqual(move["old"], "old name")
        self.assertEqual(frames[2]["changes"][0]["kind"], "edit")
        self.assertEqual(frames[3]["changes"][0]["before"], 5)

    def test_limit_includes_untouched_files_and_correct_first_delta(self):
        (self.repo / "stable").write_bytes(b"1234")
        changing = self.repo / "evolving"
        changing.write_bytes(b"123")
        self.commit()
        changing.write_bytes(b"1")
        self.commit()
        data = collect(self.repo, limit=1)
        self.check_snapshots(data)
        self.assertTrue(data["limited"])
        self.assertEqual(data["base"], {"stable": 4, "evolving": 3})
        self.assertEqual(data["commits"][0]["changes"][0]["before"], 3)

    def test_first_parent_merge_and_branch_selection(self):
        self.commit("root")
        self.git("checkout", "-b", "topic")
        (self.repo / "feature").write_text("new")
        self.commit("topic")
        self.git("checkout", "main")
        (self.repo / "main").write_text("work")
        self.commit("main")
        self.git("merge", "--no-ff", "topic", "-m", "merge")
        data = collect(self.repo)
        self.check_snapshots(data)
        self.assertEqual(
            [f["subject"] for f in data["commits"]], ["root", "main", "merge"]
        )
        self.assertEqual(collect(self.repo, "topic")["commits"][-1]["subject"], "topic")
        self.assertEqual(self.git("branch", "--show-current").strip(), b"main")

    def test_empty_commit_and_untracked_work(self):
        self.commit()
        (self.repo / "notes").write_bytes(b"private")
        self.commit()
        (self.repo / "notes").write_bytes(b"modified")
        (self.repo / "untracked").touch()
        before = self.git("status", "--porcelain")
        data = collect(self.repo)
        self.check_snapshots(data)
        self.assertEqual(data["commits"][0]["files"], 0)
        self.assertEqual(self.git("status", "--porcelain"), before)
        self.assertEqual((self.repo / "notes").read_bytes(), b"modified")

    def test_weird_names_and_subdirectories(self):
        folder = self.repo / "δ"
        folder.mkdir()
        (folder / "file name").touch()
        (self.repo / "constructor").touch()
        (self.repo / "__proto__").touch()
        if os.name != "nt":
            (folder / "tab\tnewline\n").touch()
            (folder / "tab\\u0009newline\\u000a").touch()
            (folder / os.fsdecode(b"bad-\xff")).touch()
        self.commit()
        (self.repo / "outside").touch()
        self.commit()
        data = collect(folder)
        self.assertEqual(data["name"], self.repo.name)
        self.check_snapshots(data)

    def test_path_encoding(self):
        self.assertNotEqual(display_path(b"\xff"), display_path(b"\\xff"))
        self.assertNotEqual(display_path(b"\n"), display_path(b"\\u000a"))

    def test_missing_commit_and_bad_limit(self):
        with self.assertRaises(HistoryError):
            collect(self.repo)
        self.commit()
        for ref in ["not-a-branch", "--help"]:
            with self.assertRaises(HistoryError):
                collect(self.repo, ref)
        with self.assertRaises(HistoryError):
            collect(self.repo, limit=0)

    def test_mode_change_and_gitlink(self):
        (self.repo / "bin").write_text("program")
        self.commit()
        self.git("update-index", "--chmod=+x", "bin")
        sha = self.git("rev-parse", "HEAD").strip().decode()
        self.git("update-index", "--add", "--cacheinfo", f"160000,{sha},vendor")
        self.git("commit", "-m", "link")
        data = collect(self.repo)
        self.check_snapshots(data)
        self.assertEqual(len(data["commits"][-1]["changes"]), 2)

    def test_shallow_history(self):
        (self.repo / "file").write_text("demo")
        self.commit()
        self.commit("no changes")
        shallow = self.repo.parent / "shallow"
        self.git("clone", "--depth=1", self.repo.as_uri(), str(shallow))
        data = collect(shallow)
        self.assertTrue(data["shallow"])
        self.assertEqual(len(data["commits"]), 1)
        self.assertEqual(data["commits"][0]["bytes"], 4)

    def test_subjects_are_data_and_can_be_omitted(self):
        title = "</script><script>window.UNSAFE = true</script>"
        (self.repo / "sample").write_text("never embed this content")
        self.commit(title)
        page = render(collect(self.repo))
        self.assertNotIn(title, page)
        self.assertNotIn("never embed this content", page)
        self.assertNotIn("author@example.invalid", page)
        payload = page.split('id="data">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(payload)["commits"][0]["subject"], title)
        self.assertNotIn("window.UNSAFE", render(collect(self.repo, subjects=False)))

    def test_cli_export_and_overwrite_protection(self):
        self.commit("secret title")
        target = self.repo.parent / "output.json"
        args = [str(self.repo), "--json", "--no-subjects", "-o", str(target)]
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            main(args)
            self.assertEqual(
                json.loads(target.read_text())["commits"][0]["subject"], ""
            )
            target.write_text("keep me")
            with self.assertRaises(SystemExit):
                main(args)
            self.assertEqual(target.read_text(), "keep me")
            main(args + ["--force"])
            self.assertEqual(json.loads(target.read_text())["version"], 1)
