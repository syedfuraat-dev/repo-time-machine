[![Repo Time Machine](docs/banner.png)](https://repo-time-machine.humanepitch1024.chatgpt.site)

[![Tests](https://github.com/syedfuraat-dev/repo-time-machine/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/syedfuraat-dev/repo-time-machine/actions/workflows/tests.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-4253aa)](pyproject.toml)
[![License MIT](https://img.shields.io/badge/License-MIT-107964)](LICENSE)

# Repo Time Machine

**Replay Git history in one offline HTML file.** Find the commit that made a folder grow, watch files move, or check which tests usually change alongside a module. The Python CLI works on a local clone and leaves your working tree alone.

**[Open the interactive demo](https://repo-time-machine.humanepitch1024.chatgpt.site)** · [Run locally](#try-the-demo) · [Downloads](https://github.com/syedfuraat-dev/repo-time-machine/releases) · [Architecture](docs/architecture.md)

[![A replay of Atlas growing from three files to twenty over 24 commits](docs/replay.gif)](https://repo-time-machine.humanepitch1024.chatgpt.site)

[View the still screenshot](docs/replay.png)

## Explore real projects

Each link opens a sample of the most frequently changed paths in a **30-commit first-parent window** ending at a release tag. Sizes and activity describe those paths only. The CLI includes every tracked path by default.

| Interactive replay | Release tag | Paths in sample |
| --- | --- | ---: |
| [Linux](https://repo-time-machine.humanepitch1024.chatgpt.site/linux.html) | [v6.12](https://github.com/torvalds/linux/tree/v6.12) | 120 |
| [React](https://repo-time-machine.humanepitch1024.chatgpt.site/react.html) | [v19.0.0](https://github.com/facebook/react/tree/v19.0.0) | 120 |
| [CPython](https://repo-time-machine.humanepitch1024.chatgpt.site/cpython.html) | [v3.13.0](https://github.com/python/cpython/tree/v3.13.0) | 95 |
| [VS Code](https://repo-time-machine.humanepitch1024.chatgpt.site/vscode.html) | [1.96.0](https://github.com/microsoft/vscode/tree/1.96.0) | 31 |
| [Django](https://repo-time-machine.humanepitch1024.chatgpt.site/django.html) | [5.1](https://github.com/django/django/tree/5.1) | 120 |

[How samples are selected](gallery/build.py) · [Raw gallery branch](https://github.com/syedfuraat-dev/repo-time-machine/tree/gallery-data)

## Try the demo

You need Python 3.10+ and Git 2.30+ on your PATH. No Python packages, server, account, or API key are required to run from source.

```sh
git clone https://github.com/syedfuraat-dev/repo-time-machine.git
cd repo-time-machine
python3 -m repo_time_machine --demo
```

Open **replay.html** in a browser. The demo builds 24 commits in a temporary Git repository for a fictional map editor called Atlas. The same reader processes your repositories.

* **Investigate a size drop.** Drag to commit 9 and open **Changes**. Select the deleted `docs/cities.csv` to inspect it one step earlier.
* **Find related tests.** Go to commit 24 and click `engine/route.ts`. Its test file changed alongside it in 5 of 6 commits. Click the test to explore the relationship from the other direction.
* **Find small, busy files.** Switch from **Size** to **Activity**. Click a folder heading to zoom in. Use the list view for files too small to label.

Press **Space** to play or pause, **←** and **→** to step, or **/** to search paths in the current folder.

## Analyze a repository

From the cloned project directory, pass a path to an existing **local** Git repository. Outputs are written in the current directory.

```sh
# Replay this project's own history
python3 -m repo_time_machine . -o self.html

# Explore the last 100 first-parent commits on another branch
python3 -m repo_time_machine ../my-project --ref main --limit 100 -o main.html

# Export data for analysis without commit subjects
python3 -m repo_time_machine ../my-project --json --no-subjects -o history.json
```

The default is the latest 200 first-parent commits ending at HEAD. Use a different filename or `--force` to replace an existing output. Run `python3 -m repo_time_machine --help` for all options.

To install the command in an active virtual environment, run `python3 -m pip install .`. You can then run `repo-time-machine /path/to/repo` from any directory.

## What the numbers mean

| Metric | Definition |
| --- | --- |
| Tracked size | Sum of blob sizes at this commit, counting each path, including binaries. This differs from disk use and compressed Git storage. |
| Net change | Difference in tracked bytes from the first parent. The first visible tree in a shallow clone is treated as an initial import. |
| Activity | Commits touching a path from the beginning of the selected window through the current step. |
| Changed together | Shared commits with other currently present paths. Commits touching more than 50 paths are excluded from this count. |

**Limits.** Merges appear as a single step against their first parent. Git detects renames heuristically. Each path has its own history, so a rename starts a new counter. Shared changes are clues for review, not proof of a dependency. Very large histories can be slow to render. Try a smaller `--limit` first.

**Privacy.** Analysis reads committed history without checking out files. The standalone report contains paths (including removed files), repository and ref names, commit IDs, dates, sizes, and commit subjects by default. It omits source contents and author fields. Review reports before sharing, even with `--no-subjects`.

## Run the tests

```sh
python3 -m unittest -v tests.test_history tests.test_gallery
```

The integration suite builds real Git repositories and compares replayed snapshots with independent `git ls-tree` results. For optional browser tests in a virtual environment, run the following on Linux or macOS.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
RTM_BROWSER=1 python3 -m unittest -v
```

See [architecture and data format](docs/architecture.md) for the design decisions, edge cases and a JSON example. Contributions with a small reproduction and a regression test are welcome.

Development, documentation and testing used OpenAI Codex.

[MIT license](LICENSE)
