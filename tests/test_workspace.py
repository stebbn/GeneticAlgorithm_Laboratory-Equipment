import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from modules.gui.results_tab import destination, export_run


class WorkspaceTests(unittest.TestCase):
    def test_named_exports(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "snapshot"
            source.mkdir()
            (source / "result.txt").write_text("original")
            target = destination(root, "trial")
            export_run(source, target)
            self.assertEqual((target / "result.txt").read_text(), "original")
            self.assertEqual(destination(root, "trial").name, "trial-2")
            for invalid in ("", "..", "../escape", "x/y", "NUL", "bad."):
                with self.assertRaises(ValueError):
                    destination(root, invalid)
