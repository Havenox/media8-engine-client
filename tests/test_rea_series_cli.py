from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
import json

import m8


class SeriesAndCancellationTests(TestCase):
    def test_cancel_commands(self):
        with mock.patch.object(m8, "_http_json", return_value={"status": "cancelling"}) as http:
            for command, key, path in (
                ("cancel", "a/b", "/v1/jobs/a%2Fb/cancel"),
                ("cancel-batch", "my batch", "/v1/batches/my%20batch/cancel"),
            ):
                with self.subTest(command=command), redirect_stdout(StringIO()) as output:
                    self.assertEqual(m8.main([command, key]), 0)
                    http.assert_called_with("POST", path)
                    self.assertEqual(json.loads(output.getvalue())["status"], "cancelling")

    def test_episode_progress_and_cancel(self):
        with mock.patch.object(m8, "_http_json", return_value={}) as http, redirect_stdout(StringIO()):
            self.assertEqual(m8.main(["job-episodes", "j/1"]), 0)
            http.assert_called_with("GET", "/v1/jobs/j%2F1/episodes")
            self.assertEqual(m8.main(["cancel", "j/1", "--episode", "ep 1"]), 0)
            http.assert_called_with("POST", "/v1/jobs/j%2F1/episodes/ep%201/cancel")

    def test_ordered_manifest_sample_and_explicit_partial(self):
        with TemporaryDirectory() as temp, mock.patch.object(
            m8, "_http_json", return_value={"job_id": "job", "batch_id": "batch", "rea_coverage": "0/9"},
        ) as http, redirect_stdout(StringIO()) as output:
            path = Path(temp) / "manifest.json"
            ids = ["z", "d", "a", "r", "m", "s", "t", "u", "b"]
            path.write_text(json.dumps([{"episode_id": ep, "sha256": "0" * 64} for ep in ids]))
            with redirect_stderr(StringIO()) as error:
                self.assertEqual(m8.main(["rea-series", "--series-id", "series", "--manifest", str(path)]), 1)
            self.assertIn("mais de 8 episódios", error.getvalue())
            http.assert_not_called()
            self.assertEqual(m8.main([
                "rea-series", "--series-id", "series", "--manifest", str(path), "--sample", "6",
            ]), 0)
            verb, endpoint, payload = http.call_args.args
            self.assertEqual((verb, endpoint), ("POST", "/v1/ref-profiles/series"))
            self.assertEqual([episode["episode_id"] for episode in payload["episodes"]], ids)
            self.assertEqual(payload["selected_episode_ids"], ["z", "a", "r", "s", "t", "b"])
            self.assertNotIn("publish_partial", payload)
            self.assertEqual(json.loads(output.getvalue())["job_id"], "job")
            self.assertEqual(m8.main(["rea-series", "--series-id", "series", "--resume", "--publish-partial"]), 0)
            self.assertEqual(http.call_args.args[2], {"series_id": "series", "publish_partial": True, "resume": True})

    def test_folder_upload_is_naturally_ordered(self):
        with TemporaryDirectory() as temp, mock.patch.object(
            m8, "_http_json", return_value={"job_id": "job"},
        ) as http, redirect_stdout(StringIO()):
            for name in ("ep10.mp4", "ep2.mp4", "ep1.mp4"):
                (Path(temp) / name).touch()
            with mock.patch.object(m8, "_stream_upload_raw", side_effect=lambda _, path, **kw: {
                "rel_path": f"inbox/references/{kw['subdir']}/{path.name}",
            }) as upload:
                self.assertEqual(m8.main(["rea-series", "--series-id", "series", "--folder", temp,
                                          "--project", "project", "--all"]), 0)
                self.assertEqual([call.args[1].name for call in upload.call_args_list],
                                 ["ep1.mp4", "ep2.mp4", "ep10.mp4"])
            manifest = http.call_args.args[2]["episodes"]
            self.assertTrue(manifest[1]["rel_path"].endswith("ep2.mp4"))

    def test_batch_wait_displays_new_states_and_durations(self):
        item = {"job_id": "a", "status": "waiting_resource", "wait_duration_sec": 12, "run_duration_sec": 0}
        results = [
            {"done": False, "waiting_resource": 1, "items": [item]},
            {"done": False, "cancelling": 1, "items": [{**item, "status": "cancelling", "run_duration_sec": 7}]},
            {"done": True, "cancelled": 1},
        ]
        with mock.patch.object(m8, "_http_json", side_effect=results), mock.patch.object(m8.time, "sleep"):
            with redirect_stdout(StringIO()), redirect_stderr(StringIO()) as progress:
                self.assertEqual(m8.main(["batch-wait", "lote"]), 1)
            first, second = map(json.loads, progress.getvalue().splitlines())
            self.assertEqual(first["active_jobs"][0]["wait_duration_sec"], 12)
            self.assertEqual(second["active_jobs"][0]["status"], "cancelling")
