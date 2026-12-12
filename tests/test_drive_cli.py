import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import m8


class DriveCliTest(unittest.TestCase):
    def test_scan_multiple_and_rescan(self):
        links = ["https://drive.google.com/open?id=a", "https://drive.google.com/uc?id=b"]
        with patch.object(m8, "_http_json", return_value={"scan_id": "one"}) as http, redirect_stdout(io.StringIO()):
            self.assertEqual(m8.main(["drive-scan", "demo", "--link", links[0], "--link", links[1]]), 0)
            http.assert_called_with("POST", "/v1/projects/demo/drive/scan", {"links": links}, timeout=45)
            self.assertEqual(m8.main(["drive-scan", "demo"]), 0)
            http.assert_called_with("POST", "/v1/projects/demo/drive/scan", {}, timeout=45)

    def test_sources_cursor_is_encoded(self):
        with patch.object(m8, "_http_json", return_value={}) as http, redirect_stdout(io.StringIO()):
            self.assertEqual(m8.main(["drive-sources", "projeto espaço", "--scan-id", "scan", "--cursor", "3:20", "--limit", "20"]), 0)
            http.assert_called_with("GET", "/v1/projects/projeto%20espa%C3%A7o/drive/sources?scan_id=scan&cursor=3%3A20&limit=20")

    def test_ingest_selection_and_invalid_json(self):
        selection = {"scan_id": "one", "items": [{"drive_file_id": "media", "role": "inbox", "normalize": "off"}]}
        with tempfile.TemporaryDirectory() as folder, patch.object(m8, "_http_json", return_value={"job_id": "job"}) as http:
            path = Path(folder) / "selection.json"
            path.write_text(json.dumps(selection), encoding="utf-8-sig")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(m8.main(["drive-ingest", "demo", "--selection", str(path)]), 0)
            http.assert_called_once_with("POST", "/v1/projects/demo/drive/ingest", selection)
            http.reset_mock()
            path.write_text("[]", encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(m8.main(["drive-ingest", "demo", "--selection", str(path)]), 1)
            http.assert_not_called()
