"""Read first-parent Git history without checking out a single commit."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


class HistoryError(Exception):
    """A history cannot be reconstructed with the available Git objects."""


def display_path(raw: bytes) -> str:
    """Keep paths distinct even when they aren't UTF-8 or contain controls."""
    result = []
    for char in raw.decode("utf-8", "surrogateescape"):
        if char == "\\":
            result.append("\\\\")
        elif 0xDC80 <= ord(char) <= 0xDCFF:
            result.append(f"\\x{ord(char) - 0xDC00:02x}")
        elif not char.isprintable():
            result.append(f"\\u{ord(char):04x}")
        else:
            result.append(char)
    return "".join(result)


@dataclass(frozen=True)
class Change:
    path: str
    oid: str | None
    old: str | None = None
    link: bool = False


class Git:
    def __init__(self, path: Path):
        self.path = path.resolve()

    def run(self, *args: str, data: bytes | None = None) -> bytes:
        env = {
            **os.environ,
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ALLOW_PROTOCOL": "",
        }
        for key in (
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_INDEX_FILE",
            "GIT_COMMON_DIR",
            "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        ):
            env.pop(key, None)
        try:
            return subprocess.run(
                ["git", "--no-pager", "-C", str(self.path), *args],
                input=data,
                capture_output=True,
                check=True,
                env=env,
            ).stdout
        except FileNotFoundError as exc:
            raise HistoryError("Install Git and put it on PATH.") from exc
        except subprocess.CalledProcessError as exc:
            raise HistoryError(
                exc.stderr.decode(errors="replace").strip()
                or "Git could not read this repository."
            ) from exc

    def commits(self, ref: str, count: int, subjects: bool) -> list[dict]:
        tip = (
            self.run("rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}")
            .strip()
            .decode("ascii")
        )
        fmt = "%H%x00%cs%x00" + ("%s" if subjects else "")
        raw = self.run(
            "log",
            "--first-parent",
            "--no-show-signature",
            "--no-notes",
            "--no-color",
            "--encoding=UTF-8",
            "-z",
            f"--format={fmt}",
            f"--max-count={count}",
            tip,
            "--",
        )
        fields = iter(raw.removesuffix(b"\0").split(b"\0"))
        commits = [
            {
                "id": oid.decode(),
                "date": date.decode(),
                "subject": title.decode(errors="replace"),
            }
            for oid, date, title in zip(fields, fields, fields, strict=True)
        ]
        return commits[::-1]

    def tree(self, oid: str) -> list[Change]:
        entries = []
        for row in self.run("ls-tree", "--full-tree", "-r", "-z", oid).split(b"\0"):
            if row:
                meta, path = row.split(b"\t", 1)
                mode, _, obj = meta.split()
                entries.append(
                    Change(display_path(path), obj.decode(), link=mode == b"160000")
                )
        return entries

    def diff(self, parent: str, tip: str) -> list[Change]:
        raw = self.run(
            "diff-tree",
            "--no-commit-id",
            "--raw",
            "--no-abbrev",
            "-r",
            "-z",
            "--no-ext-diff",
            "--no-textconv",
            "--ignore-submodules=none",
            "--find-renames=50%",
            "-l500",
            parent,
            tip,
            "--",
        )
        fields = iter(raw.removesuffix(b"\0").split(b"\0"))
        changes = []
        for meta in fields:
            if not meta:
                continue
            _, mode, _, obj, status = meta.split()
            path = display_path(next(fields))
            old = None
            if status.startswith(b"R"):
                old, path = path, display_path(next(fields))
            changes.append(
                Change(
                    path,
                    None if status == b"D" else obj.decode(),
                    old,
                    mode == b"160000",
                )
            )
        return changes

    def sizes(self, ids: set[str]) -> dict[str, int]:
        if not ids:
            return {}
        payload = "".join(oid + "\n" for oid in sorted(ids)).encode("ascii")
        rows = self.run(
            "cat-file", "--batch-check=%(objectname) %(objectsize)", data=payload
        )
        sizes = {}
        for row in rows.splitlines():
            oid, size = row.split()
            if not size.isdigit():
                raise HistoryError("Incomplete Git objects. Use a full local clone.")
            sizes[oid.decode()] = int(size)
        return sizes


def collect(
    path: Path, ref: str = "HEAD", limit: int = 200, subjects: bool = True
) -> dict:
    """Emit one baseline plus deltas. Paths and sizes are from committed trees."""
    if limit < 1:
        raise HistoryError("The commit limit must be positive.")
    git = Git(path)
    commits = git.commits(ref, limit + 1, subjects)
    if not commits:
        raise HistoryError("No commits found.")
    baseline = commits.pop(0) if len(commits) > limit else None
    previous = baseline["id"] if baseline else None
    base = git.tree(previous) if previous else []
    deltas = []
    for commit in commits:
        tip = commit["id"]
        deltas.append(git.diff(previous, tip) if previous else git.tree(tip))
        previous = tip

    sizes = git.sizes(
        {c.oid for batch in [base, *deltas] for c in batch if c.oid and not c.link}
    )

    def size(c: Change) -> int:
        return 0 if c.link or c.oid is None else sizes[c.oid]

    initial = {c.path: size(c) for c in base}
    live = initial.copy()
    total = sum(live.values())
    for commit, batch in zip(commits, deltas, strict=True):
        events = []
        # Inspect all sources before applying any destination. A move and a new
        # file at the old path may otherwise erase one another.
        for c in batch:
            before = live.get(c.old or c.path)
            if c.oid is None:
                kind = "delete"
            elif c.old is not None:
                kind = "rename"
            elif before is None:
                kind = "add"
            else:
                kind = "edit"
            event = {"path": c.path, "kind": kind, "size": size(c), "before": before}
            if c.old is not None:
                event["old"] = c.old
            events.append(event)
        for c in batch:
            if c.old is not None or c.oid is None:
                total -= live.pop(c.old or c.path)
        for c in batch:
            if c.oid is not None:
                total += size(c) - live.get(c.path, 0)
                live[c.path] = size(c)
        commit.update(changes=events, files=len(live), bytes=total)

    label = ref
    if ref == "HEAD":
        label = (
            git.run("rev-parse", "--abbrev-ref", "HEAD")
            .decode(errors="replace")
            .strip()
        )
    shallow = git.run("rev-parse", "--is-shallow-repository").strip() == b"true"
    prefix = git.run("rev-parse", "--show-prefix").removesuffix(b"\n")
    root = git.path
    for _ in range(prefix.count(b"/")):
        root = root.parent
    return {
        "version": 1,
        "name": root.name,
        "ref": label,
        "shallow": shallow,
        "base": initial,
        "commits": commits,
        "limited": baseline is not None,
    }
