"""Build offline examples from public release tags without checking out upstream code."""

import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from repo_time_machine.demo import demo
from repo_time_machine.history import collect
from repo_time_machine.report import render

PROJECTS = {
    "linux": ("torvalds/linux", "v6.12"),
    "react": ("facebook/react", "v19.0.0"),
    "cpython": ("python/cpython", "v3.13.0"),
    "vscode": ("microsoft/vscode", "1.96.0"),
    "django": ("django/django", "5.1"),
}
COUNT = 30
CAP = 120


def sample(data, cap=CAP):
    """Keep busy paths. Convert moves across the boundary into adds/deletes."""
    counts = Counter()
    for frame in data["commits"]:
        for change in frame["changes"]:
            counts[change["path"]] += 1
            if "old" in change:
                counts[change["old"]] += 1
    chosen = set(sorted(counts, key=lambda p: (-counts[p], p))[:cap])
    base = {p: n for p, n in data["base"].items() if p in chosen}
    live = base.copy()
    frames = []
    for frame in data["commits"]:
        events = []
        for c in frame["changes"]:
            if c["path"] in chosen:
                if "old" in c and c["old"] not in chosen:
                    events.append(
                        {
                            "kind": "add",
                            "path": c["path"],
                            "size": c["size"],
                            "before": None,
                        }
                    )
                else:
                    events.append(c)
            elif c.get("old") in chosen:
                events.append(
                    {
                        "kind": "delete",
                        "path": c["old"],
                        "size": 0,
                        "before": c["before"],
                    }
                )
        for c in events:
            if "old" in c or c["kind"] == "delete":
                del live[c.get("old", c["path"])]
        for c in events:
            if c["kind"] != "delete":
                live[c["path"]] = c["size"]
        frames.append(
            dict(frame, changes=events, bytes=sum(live.values()), files=len(live))
        )
    return dict(data, base=base, commits=frames, sampled=len(chosen))


def page(data):
    html = render(data)
    links = {
        "index": "Atlas demo",
        "linux": "Linux",
        "react": "React",
        "cpython": "CPython",
        "vscode": "VS Code",
        "django": "Django",
    }
    nav = '<nav class="gallery" aria-label="Sample repositories"><b>Explore</b>'
    for slug, title in links.items():
        selected = (
            ' aria-current="page"'
            if data["name"] == slug or (slug == "index" and data.get("demo"))
            else ""
        )
        nav += f'<a href="{slug}.html"{selected}>{title}</a>'
    nav += '<a class="source" href="https://github.com/syedfuraat-dev/repo-time-machine">GitHub ↗</a></nav>'
    if "sampled" in data:
        nav += (
            f'<p class="notice">Sample of {data["sampled"]} most frequently changed paths '
            f"across {len(data['commits'])} first-parent commits ending at {data['ref']}. "
            "All metrics describe this sample only.</p>"
        )
    style = """
    .gallery {display:flex; gap:5px; flex-wrap:wrap; margin:16px 0 0}
    .gallery b {font-size:12px; margin-right:8px; color:var(--muted)}
    .gallery a {text-decoration:none; padding:6px 10px; border-radius:7px;
      font-size:13px; font-weight:600; color:var(--ink)}
    .gallery a:hover {background:#eae5ff}
    .gallery a[aria-current] {color:white; background:var(--violet)}
    .gallery .source {margin-left:auto; color:var(--violet)}
    .notice {font-size:13px; color:#555975; margin:10px 0}
    .time {margin-top:14px}
    @media(max-width:600px){.gallery b {display:none}.gallery a{font-size:12px;padding:5px}}
    """
    return html.replace("</style>", style + "</style>", 1).replace(
        '<main class="wrap">', '<main class="wrap">' + nav, 1
    )


def build(output):
    output.mkdir(exist_ok=True)
    (output / "index.html").write_text(page(demo()), encoding="utf-8")
    for slug, (repo, tag) in PROJECTS.items():
        with TemporaryDirectory() as folder:
            path = Path(folder) / slug
            subprocess.run(
                [
                    "git",
                    "clone",
                    "--quiet",
                    "--no-checkout",
                    "--single-branch",
                    "--depth",
                    str(COUNT + 1),
                    "--branch",
                    tag,
                    f"https://github.com/{repo}.git",
                    str(path),
                ],
                check=True,
            )
            data = sample(collect(path, tag, COUNT))
            assert data["limited"] and data["sampled"] and len(data["commits"]) == COUNT
            print(slug, data["commits"][-1]["id"], data["sampled"], flush=True)
            (output / f"{slug}.html").write_text(page(data), encoding="utf-8")


if __name__ == "__main__":
    build(Path("_site"))
