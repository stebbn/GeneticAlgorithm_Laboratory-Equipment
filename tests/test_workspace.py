import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from modules.gui.data_tab import parse_requests, request_csv
from modules.gui.results_tab import destination, export_run
from modules.scheduling.models import Lab, Request
from modules.scheduling.scheduler import decode


class WorkspaceTests(unittest.TestCase):
    def test_csv_edit_changes_timetable(self):
        original = Request(7, 1, "Printer", 15, 100, 2, 0.9, 0.1)
        lab = Lab.from_counts({"Printer": 1})
        for duration in (15, 25):
            request = replace(original, duration=duration)
            rows = parse_requests(request_csv([request]))
            self.assertEqual(rows, (request,))
            self.assertEqual(
                decode((7,), rows, lab, buffered=False).reservations[0].end, duration
            )

    def test_invalid_csv(self):
        request = Request(1, 1, "Printer", 15, 100, 2, 0.9, 0.1)
        with self.assertRaisesRegex(ValueError, "Row 3, id"):
            parse_requests(request_csv([request, request]))
        with self.assertRaisesRegex(ValueError, "Row 2, urgency"):
            parse_requests(request_csv([replace(request, urgency=0)]))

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
