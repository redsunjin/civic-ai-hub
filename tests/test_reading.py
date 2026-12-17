"""Regression checks for what readers see before opening optional detail."""
from html.parser import HTMLParser
import unittest

from civic.contract import ROOT


class Outline(HTMLParser):
    def __init__(self):
        super().__init__()
        self.sections = []
        self.locations = {}

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "details":
            self.sections.append((values.get("id"), "open" in values))
        if "id" in values:
            self.locations[values["id"]] = tuple(self.sections)

    def handle_endtag(self, tag):
        if tag == "details":
            self.sections.pop()


class ReadingTests(unittest.TestCase):
    def test_decisions_and_warnings_outside_optional_detail(self):
        outline = Outline()
        outline.feed((ROOT / "demo/civic-ai.html").read_text(encoding="utf-8"))
        for key in ("question", "answers", "eTitle", "compare", "verdict",
                    "stage", "latest", "guide", "caution", "reviewTool"):
            with self.subTest(key=key):
                self.assertEqual(outline.locations[key], ())
        self.assertEqual(outline.locations["fields"], (("proof", False),))
        self.assertEqual(outline.locations["raw"], (("proof", False), ("source", False)))
        self.assertEqual(outline.locations["log"], (("past", False),))
