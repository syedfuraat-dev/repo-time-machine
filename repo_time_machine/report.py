"""Build a portable document from local assets. Never template Git data as markup."""

import json
from pathlib import Path

WEB = Path(__file__).parent / "web"


def render(data: dict) -> str:
    def read(name):
        return (WEB / name).read_text(encoding="utf-8")

    payload = json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")
    return (
        read("index.html")
        .replace("/* STYLE */", read("style.css"))
        .replace("/* SCRIPT */", read("app.js"))
        .replace("<!-- DATA -->", payload)
    )
