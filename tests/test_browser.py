"""Optional end-to-end tests. Set RTM_BROWSER=1 after installing Playwright."""

import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from repo_time_machine.demo import demo
from repo_time_machine.report import render


@unittest.skipUnless(os.getenv("RTM_BROWSER"), "set RTM_BROWSER=1 for browser tests")
class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright

        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.data = demo()
        cls.file = cls.root / "demo.html"
        cls.file.write_text(render(cls.data), encoding="utf-8")
        pw = sync_playwright().start()
        cls.addClassCleanup(pw.stop)
        cls.browser = pw.chromium.launch(executable_path=os.getenv("RTM_CHROMIUM"))
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        self.page = self.browser.new_page(offline=True)
        self.addCleanup(self.page.close)
        self.errors = []
        self.page.on("pageerror", lambda err: self.errors.append(str(err)))
        self.page.set_default_timeout(3500)
        self.page.goto(self.file.as_uri())

    def tearDown(self):
        self.assertEqual(self.errors, [])

    def test_every_frame_matches_payload_backwards_and_forwards(self):
        page = self.page
        for i in [*reversed(range(24)), *range(24)]:
            page.locator("#seek").fill(str(i))
            frame = self.data["commits"][i]
            self.assertEqual(page.inner_text("#files"), str(frame["files"]))
            self.assertEqual(page.inner_text("#title"), frame["subject"])
            self.assertEqual(page.evaluate("live.size"), frame["files"])
            self.assertEqual(
                page.evaluate("Array.from(live.values()).reduce((a,b)=>a+b,0)"),
                frame["bytes"],
            )

    def test_search_navigation_and_activity(self):
        page = self.page
        self.assertIn("5 commits", page.locator(".pair").first.inner_text())
        page.locator(".pair").first.click()
        self.assertIn("tests/route.test.ts", page.inner_text(".file"))
        page.click("#byActivity")
        page.get_by_role("button", name="Open engine").click()
        self.assertEqual(page.locator(".tile").count(), 5)
        page.keyboard.press("/")
        page.keyboard.type("ROUTE")
        self.assertEqual(page.locator(".row").count(), 1)
        self.assertIn("6 touches", page.inner_text(".row"))
        page.click(".row")
        self.assertIn("engine/route.ts", page.inner_text(".file"))
        page.click("#mapButton")
        page.get_by_role("button", name="Repository root").click()
        self.assertEqual(page.locator(".tile").count(), 20)

    def test_deleted_file_and_rename(self):
        page = self.page
        page.locator("#seek").fill("14")
        page.click("#changesTab")
        self.assertIn("ui/Keys.ts → ui/Shortcuts.ts", page.inner_text("#details"))
        page.locator("#seek").fill("8")
        page.locator(".row").filter(has_text="cities.csv").click()
        self.assertIn("cities.csv", page.inner_text(".file"))
        self.assertEqual(page.inner_text("#count"), "Commit 8 of 24")

    def test_play_pause_guide_and_export(self):
        page = self.page
        page.click("#speed")
        page.click("#play")
        page.get_by_text("Commit 2 of 24", exact=True).wait_for()
        page.click("#play")
        self.assertTrue(page.evaluate("timer === null"))
        page.click("#help")
        self.assertTrue(page.is_visible("dialog"))
        page.keyboard.press("Escape")
        with page.expect_download() as event:
            page.click("#export")
        self.assertEqual(json.loads(event.value.path().read_text()), self.data)

    def test_mobile_and_desktop(self):
        page = self.page
        for w in (360, 390, 768, 1024, 1440):
            page.set_viewport_size({"width": w, "height": 840})
            page.evaluate("render()")
            self.assertTrue(page.evaluate("document.body.scrollWidth <= innerWidth"))
            self.assertTrue(page.locator(".chosen").is_visible())

    def test_empty_single_commit_and_unsafe_title(self):
        page = self.page
        title = "</script><script>window.bad = true</script>"
        frame = dict(
            self.data["commits"][0], subject=title, changes=[], files=0, bytes=0
        )
        output = self.root / "empty.html"
        output.write_text(render(dict(self.data, commits=[frame])), encoding="utf-8")
        page.goto(output.as_uri())
        self.assertTrue(page.is_disabled("#play"))
        self.assertIn("No files", page.inner_text("#map"))
        self.assertEqual(page.inner_text("#title"), title)
        self.assertIsNone(page.evaluate("window.bad"))
