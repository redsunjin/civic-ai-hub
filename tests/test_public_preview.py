"""Static preview boundaries and Git provenance."""
import json
from pathlib import Path
import re
import struct
import tempfile
import unittest

from preview import build


class PublicPreview(unittest.TestCase):
    def test_untrusted_text_is_never_markup(self):
        self.assertEqual(build.prose("[설명](https://example.org) <script>"), "설명 &lt;script&gt;")
        log = "a" * 40 + "\t2026-12-17\t<img onerror=bad()> (#23)"
        graph = build.timeline(log)
        self.assertNotIn("<img", graph)
        self.assertIn("/pull/23", graph)
        self.assertIn("/commit/" + "a" * 40, graph)
        with self.assertRaises(ValueError):
            build.timeline("")

    def test_manifest_uses_project_paths_and_real_icons(self):
        manifest = json.loads((build.HERE / "app.webmanifest").read_bytes())
        for key in ("id", "scope", "start_url"):
            self.assertEqual(manifest[key], "./")
        for icon in manifest["icons"]:
            data = (build.HERE / icon["src"]).read_bytes()
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual("%dx%d" % struct.unpack(">II", data[16:24]), icon["sizes"])

    @unittest.skipUnless((build.ROOT / ".git").exists(), "Full checkout required")
    def test_optional_ai_is_gated_and_separate(self):
        self.assertNotIn('id="openSearch"', build.render())
        page = build.render(with_ai=True)
        self.assertIn('id="openSearch"', page)
        self.assertIn('처음 약 150MB', page)
        self.assertIn("worker-src 'self'", page)
        self.assertIn("connect-src 'self'", page)
        self.assertIn('worker?.terminate()', page)
        self.assertNotIn('/ai/', (build.HERE / 'worker.js').read_text())
        self.assertNotIn("https://", (build.HERE / "ai/inference.mjs").read_text())
        self.assertNotIn("fetch(", (build.HERE / "ai/panel.js").read_text())

    @unittest.skipUnless((build.ROOT / ".git").exists(), "Full checkout required")
    def test_public_output_is_limited_and_tracks_the_document(self):
        with tempfile.TemporaryDirectory() as dest:
            directory = Path(dest)
            build.build(directory)
            self.assertEqual({p.name for p in directory.iterdir()},
                             {"index.html", "app.webmanifest", "icon-192.png", "icon-512.png",
                              "worker.js", "about", "support", "privacy", "project.css", "wordmark.svg"})
            page = (directory / "index.html").read_text()
            worker = (directory / "worker.js").read_text()
            for slug in ("about", "support", "privacy"):
                self.assertIn(f'href="./{slug}/"', page)
                info = (directory / slug / "index.html").read_text()
                self.assertIn('href="../"', info)
                self.assertIn('href="../privacy/"', info)
                if slug in ("support", "privacy"):
                    self.assertIn('href="mailto:redsunjin@gmail.com"', info)
                self.assertNotIn("{{", info)
                if slug == "about":
                    self.assertEqual(re.findall(r"<script[^>]*>", info), ['<script defer src="about.js">'])
                    self.assertNotIn("비공개", info)
                    self.assertIn("맥락으로 정리합니다", info)
                    for name in ("about.js", "about.css", "film/civic-ai.mp4", "film/civic-ai.webm",
                                 "ci/wordmark-light.svg", "ci/wordmark-small-light.svg"):
                        self.assertIn(name, info)
                        self.assertTrue((directory / slug / name).is_file())
                    self.assertTrue(json.loads((directory / slug / "roadmap.json").read_text())["plan"])
                    self.assertTrue((directory / slug / "art/story-web.jpg").is_file())
                else:
                    self.assertNotIn("<script", info)
                self.assertNotIn(slug + "/", worker)
            rev = build.git("log", "--first-parent", "-1", "--format=%H", "--", build.DOCUMENT)
            self.assertIn("/commit/" + rev, page)
            self.assertIn(build.article(build.git("show", "HEAD:" + build.DOCUMENT)), page)
            self.assertIn("합성 자료 · 모의 응답", page)
            self.assertIn('data-saved="no"', page)
            for value in ("/device", "/reference", "localhost", "127.0.0.1", "{{version}}"):
                self.assertNotIn(value, page + worker)
            self.assertIn("if (!assets.includes(key)) return", worker)
            with self.assertRaises(ValueError):
                build.build(directory)
