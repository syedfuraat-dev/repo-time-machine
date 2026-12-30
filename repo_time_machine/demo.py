"""A deterministic fictional map editor, generated as a real temporary Git repo."""

import os
import subprocess
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from .history import collect

# Each entry describes the new byte lengths. None deletes a path.
MAP = "engine/project.ts"
ROUTE = "engine/route.ts"
TEST = "tests/route.test.ts"
PANEL = "ui/Inspector.tsx"
VIEW = "ui/MapView.tsx"
THEME = "ui/theme.css"
GUIDE = "docs/guide.md"
APP = "ui/App.tsx"
STEPS = [
    ("Start the map editor", {"README.md": 1256, APP: 2412, THEME: 820}),
    ("Project coordinates onto a canvas", {MAP: 4315, VIEW: 2680, APP: 2530}),
    ("Add pan and zoom shortcuts", {VIEW: 5264, THEME: 1683, "ui/Keys.ts": 1500}),
    ("Read GeoJSON features", {"engine/read.ts": 5308, MAP: 4802}),
    ("Sketch routes between two points", {ROUTE: 3210, VIEW: 5882, TEST: 1905}),
    ("Introduce a layer inspector", {PANEL: 4144, THEME: 2618, APP: 3320}),
    ("Document the example dataset", {GUIDE: 3100, "docs/cities.csv": 9360}),
    (
        "Check empty and invalid coordinates",
        {"tests/read.test.ts": 3576, "engine/read.ts": 5682},
    ),
    ("Move example data out of the app", {"docs/cities.csv": None, GUIDE: 3450}),
    ("Route around blocked streets", {ROUTE: 5854, TEST: 3190, MAP: 5120}),
    (
        "Build a searchable layer catalogue",
        {"store/layers.ts": 5144, "store/index.ts": 1681, PANEL: 4690},
    ),
    ("Persist map preferences", {"store/prefs.ts": 2821, APP: 4263}),
    ("Trace one-way streets correctly", {ROUTE: 6602, TEST: 4377}),
    (
        "Cache tiles for offline use",
        {"store/tiles.ts": 4860, "store/index.ts": 2544, VIEW: 6805},
    ),
    ("Support keyboard navigation", {"ui/Shortcuts.ts": 1500, THEME: 3400, APP: 4809}),
    (
        "Explain the routing algorithm",
        {"docs/routing.md": 4236, GUIDE: 5120, "README.md": 1792},
    ),
    (
        "Split distance math into a helper",
        {"engine/geo.ts": 4375, MAP: 3320, ROUTE: 4820},
    ),
    (
        "Test routes across the date line",
        {TEST: 5440, ROUTE: 6046, "tests/geo.test.ts": 3604},
    ),
    ("Draw elevation profiles", {"engine/profile.ts": 5932, VIEW: 8270, PANEL: 5892}),
    ("Trim the tile cache", {"store/tiles.ts": 3045, "store/prefs.ts": 3094}),
    (
        "Add a fixture for steep paths",
        {"tests/hill.json": 8450, "tests/geo.test.ts": 3884},
    ),
    (
        "Replace raw points with generated samples",
        {"tests/hill.json": None, TEST: 5962},
    ),
    (
        "Preview alternate routes in the inspector",
        {PANEL: 7391, VIEW: 9113, THEME: 4748},
    ),
    (
        "Prefer quieter streets when routing",
        {ROUTE: 8436, TEST: 6800, "store/prefs.ts": 3726},
    ),
]


def demo(limit: int = 200, subjects: bool = True) -> dict:
    with TemporaryDirectory() as tmp:
        root = Path(tmp) / "atlas"
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_AUTHOR_NAME="Demo",
            GIT_COMMITTER_NAME="Demo",
            GIT_AUTHOR_EMAIL="demo@example.invalid",
            GIT_COMMITTER_EMAIL="demo@example.invalid",
        )

        def run(*args):
            subprocess.run(
                ["git", "-C", str(root), *args],
                env=env,
                check=True,
                stdout=subprocess.DEVNULL,
            )

        root.mkdir()
        run("init", "-b", "main")
        for i, (title, files) in enumerate(STEPS):
            stamp = (
                date(2025, 3, 3) + timedelta(days=i * 2)
            ).isoformat() + "T12:00:00Z"
            env.update(GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp)
            if "ui/Shortcuts.ts" in files:
                (root / "ui/Keys.ts").rename(root / "ui/Shortcuts.ts")
            for name, length in files.items():
                target = root / name
                target.parent.mkdir(exist_ok=True)
                if length is None:
                    target.unlink()
                elif not target.exists() or target.stat().st_size != length:
                    line = f"// Sample bytes for {name}\n".encode()
                    target.write_bytes((line * (length // len(line) + 1))[:length])
            run("add", "-A")
            run("commit", "-m", title)
        return {**collect(root, limit=limit, subjects=subjects), "demo": True}
