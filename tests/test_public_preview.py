"""Static preview boundaries and Git provenance."""
import json
from pathlib import Path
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
    def test_public_output_is_limited_and_tracks_the_document(self):
        with tempfile.TemporaryDirectory() as dest:
            directory = Path(dest)
            build.build(directory)
            self.assertEqual({p.name for p in directory.iterdir()},
                             {"index.html", "app.webmanifest", "icon-192.png", "icon-512.png", "worker.js"})
            page = (directory / "index.html").read_text()
            worker = (directory / "worker.js").read_text()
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
