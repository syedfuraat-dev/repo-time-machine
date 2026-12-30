import unittest

from gallery.build import sample


class Gallery(unittest.TestCase):
    def test_cross_boundary_rename(self):
        frames = [
            {
                "changes": [
                    {
                        "kind": "rename",
                        "old": "a",
                        "path": "b",
                        "before": 15,
                        "size": 16,
                    },
                    {
                        "kind": "rename",
                        "old": "c",
                        "path": "d",
                        "before": 30,
                        "size": 31,
                    },
                ]
            },
            {
                "changes": [
                    {"kind": "edit", "path": "b", "before": 16, "size": 21},
                    {"kind": "add", "path": "c", "before": None, "size": 5},
                ]
            },
        ]
        report = sample({"base": {"a": 15, "c": 30}, "commits": frames}, 2)
        self.assertEqual(report["base"], {"c": 30})
        first, second = report["commits"]
        self.assertEqual([e["kind"] for e in first["changes"]], ["add", "delete"])
        self.assertEqual(first["bytes"], 16)
        self.assertEqual(second["bytes"], 26)
