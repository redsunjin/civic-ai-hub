from pathlib import Path
import shutil
import subprocess
import unittest


class Collaboration(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node.js required for preview tests")
    def test_mock_roles(self):
        subprocess.run(["node", "tests/pair.cjs"], check=True, timeout=15,
                       cwd=Path(__file__).resolve().parents[1])
