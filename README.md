# Repo Time Machine

**Turn a Git repository into one interactive HTML file.** Scrub through commits to see when a directory grew, find frequently edited files, and check which tests tend to change alongside a feature.

[Try the demo](#try-the-demo) · [Analyze a repository](#analyze-a-repository) · [How it works](docs/architecture.md) · [Tests](#run-the-tests)

![Repo Time Machine showing the Atlas project at commit 24. The selected routing module changed with its tests five times.](docs/replay.png)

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
python3 -m unittest -v tests.test_history
```

The integration suite builds real Git repositories and compares replayed snapshots with independent `git ls-tree` results. For optional browser tests in a virtual environment, run the following on Linux or macOS.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
RTM_BROWSER=1 python3 -m unittest -v
```

See [architecture and data format](docs/architecture.md) for the design decisions, edge cases and a JSON example. Contributions with a small reproduction and a regression test are welcome.

[MIT license](LICENSE)
