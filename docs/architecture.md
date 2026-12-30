# How the replay works

The central invariant is that replaying the deltas through step *i* must produce the same path-to-byte-size map as listing the tree at commit *i*. The test suite checks this independently at every step of several real Git histories.

```mermaid
flowchart TD
    A[Resolve a local ref] --> B[Read first-parent history]
    B --> C[Read starting tree]
    B --> D[Diff consecutive trees]
    C --> E[Collect unique blob IDs]
    D --> E
    E --> F[Batch query object sizes]
    F --> G[Build baseline and path events]
    G --> H[JSON export]
    G --> I[Standalone HTML]
    I --> J[Replay into a live path map]
    J --> K[Treemap and file list]
    J --> L[File history and shared changes]
```

## Reader

1. Resolve the requested ref to a commit ID. The reader passes arguments directly to Git. It uses NUL-delimited records so spaces, tabs and newlines do not split filenames.
2. Request **N + 1** commits along the first-parent chain. The extra commit, when present, supplies a baseline. This preserves untouched files and makes the first displayed delta meaningful even when the window starts mid-project.
3. If there is no extra parent, start empty and import the oldest available tree as additions. For each subsequent step, compare parent and child explicitly with `git diff-tree`. Side-branch commits appear through the merge's combined effect.
4. Query unique blob sizes with one `git cat-file --batch-check` invocation. The reader uses one initial tree listing and a separate diff process per subsequent step. It does not materialize historical worktrees.
5. Record old sizes first, remove deleted and moved source paths, then apply all destinations. This prevents update order from changing the result.

Changes to executable bits count even when size stays constant. A symlink contributes the byte length of its stored target. A submodule contributes one path and zero bytes. Git LFS pointers contribute the size of the pointer. No submodule or LFS checkout is needed. Use a full local clone with the required objects.

## JSON format, version 1

This abridged example shows a window with a baseline and a rename. Real reports use full commit IDs.

```json
{
  "version": 1, "name": "atlas", "ref": "main",
  "limited": true, "shallow": false,
  "base": {"ui/Keys.ts": 1500},
  "commits": [{
    "id": "a9a0858f", "date": "2025-03-31", "subject": "Support keyboard navigation",
    "files": 1, "bytes": 1500,
    "changes": [
      {"kind": "rename", "old": "ui/Keys.ts", "path": "ui/Shortcuts.ts", "before": 1500, "size": 1500}
    ]
  }]
}
```

* Commits run oldest to newest by ancestry, even when timestamps disagree. Dates are Git committer dates. Subjects are empty strings with `--no-subjects`. Demo output also sets `demo` to true.
* `kind` is `add`, `edit`, `rename`, or `delete`. Only a rename has `old`. Additions have `before: null`. Deletions have `size: 0`. Use the event kind to distinguish a deletion from a zero-byte file.
* Paths are display strings. Backslashes are doubled, invalid UTF-8 bytes use hex escapes, and control characters are escaped. Treat paths as labels rather than filesystem instructions.

## Viewer

The browser stores one live tree and a sparse event list for each touched path. Forward playback applies only new events. Reverse seeks reconstruct from the baseline. The file panel counts shared commits on demand for the selected path, skipping broad changes to reduce noise. It only considers events up to the selected step.

The treemap groups paths by the next folder component and recursively divides the longer side near half the total weight. Subpixel rectangles may disappear. The file list keeps every path available. Zero weights get a one-unit floor. Padding and headings mean that area is approximate.

For *F* baseline files and *D* changed paths across the selected window, the report holds **O(F + D + commits)** records. Rendering sorts the visible paths per frame. In large repositories, drawing the DOM and launching one Git process per diff are potential bottlenecks.

## Report boundaries

Report data lives in an inert JSON script element with literal less-than characters escaped. The viewer inserts labels with text nodes and embeds all CSS and JavaScript locally. No analytics, external resources or CDN calls are required. A browser test opens the report offline and verifies that HTML-like commit subjects remain text.
