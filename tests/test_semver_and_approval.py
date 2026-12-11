import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import m8
import m8_update


HEALTH = {"status": "ok", "engine_version": "1.0.0", "min_client_version": "1.0.0"}


class TestSafeUpdate(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("GIT_CONFIG_COUNT", None)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.remote = self.root / "remote"
        self.source = self.root / "source"
        self.checkout = self.root / "checkout"
        self.run_git(self.root, "init", "--bare", "-b", "main", str(self.remote))
        self.run_git(self.root, "clone", str(self.remote), str(self.source))
        self.run_git(self.source, "config", "user.name", "Test")
        self.run_git(self.source, "config", "user.email", "test@example.invalid")
        self.publish("1.0.0", "1.0.0")
        self.run_git(self.root, "clone", str(self.remote), str(self.checkout))

    def run_git(self, root, *args):
        try:
            return m8_update.git(root, *args)
        except subprocess.CalledProcessError as exc:
            self.fail(exc.stderr)

    def publish(self, version, server, *, skill=False):
        (self.source / "version.json").write_text(json.dumps({"version": version, "min_server_version": server}))
        (self.source / ".gitignore").write_text(".env\n.m8-update-cache.json\n*.part\n")
        tests = self.source / "tests"
        tests.mkdir(exist_ok=True)
        (tests / "test_release.py").write_text('import unittest\nclass ReleaseTest(unittest.TestCase):\n    def test_release(self):\n        pass\n')
        if skill:
            path = self.source / ".agents/skills/example/SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text("New skill")
        self.run_git(self.source, "add", ".")
        self.run_git(self.source, "commit", "-m", version)
        self.run_git(self.source, "push", "origin", "main")

    def check(self, mode, health=HEALTH):
        with (patch.dict(os.environ, {"M8_AUTO_UPDATE": mode}),
              patch.object(m8, "REPO_ROOT", self.checkout),
              patch.object(m8, "ENV_FILE", self.checkout / ".env"),
              patch.object(m8, "_http_json", side_effect=lambda method, route, **kw: health if route == "/health" else {}),
              redirect_stdout(io.StringIO()) as out):
            self.assertEqual(m8.main(["check"]), 0)
        return json.loads(out.getvalue())

    def test_versions_and_forward_release_gate(self):
        self.assertLess(m8_update.semver("1.0.0-rc.3"), m8_update.semver("1.0.0"))
        self.assertLess(m8_update.semver("1.0.9"), m8_update.semver("1.0.10"))
        self.assertEqual(m8_update.semver("1.0.1+metadata"), m8_update.semver("1.0.1"))
        self.publish("1.1.0", "1.1.0")
        head = self.run_git(self.checkout, "rev-parse", "HEAD")
        with (patch.object(m8, "REPO_ROOT", self.checkout), patch.object(m8, "_http_json", return_value=HEALTH),
              redirect_stdout(io.StringIO()) as out):
            self.assertEqual(m8.main(["update"]), 1)
        result = json.loads(out.getvalue())
        self.assertEqual(result["status"], "blocked_server_older")
        self.assertEqual(result["remote_min_server_version"], "1.1.0")
        self.assertEqual(self.run_git(self.checkout, "rev-parse", "HEAD"), head)
        reverse = m8_update.inspect(self.checkout, {"engine_version": "1.1.0", "min_client_version": "1.2.0"})
        self.assertEqual(reverse["status"], "blocked_client_older")
        self.assertFalse(reverse["compatible"])

    def test_notify_cache_auto_update_and_ignored_env(self):
        self.publish("1.0.1", "1.0.0", skill=True)
        (self.checkout / ".env").write_text("M8_AUTO_UPDATE=on\n")
        self.assertFalse((self.checkout / ".m8-update-cache.json").exists())
        self.assertTrue(self.check("off")["compatible"])
        self.assertFalse((self.checkout / ".m8-update-cache.json").exists())
        self.assertEqual(self.check("notify")["status"], "update_available")
        head = self.run_git(self.checkout, "rev-parse", "HEAD")
        with patch.object(m8_update, "git", wraps=m8_update.git) as git:
            self.assertEqual(self.check("notify")["status"], "update_available")
            self.assertFalse(any(call.args[1] == "fetch" for call in git.call_args_list))
        with patch.object(m8_update.time, "time", return_value=m8_update.time.time() + 301):
            with patch.object(m8_update, "git", wraps=m8_update.git) as git:
                self.check("notify")
                self.assertTrue(any(call.args[1] == "fetch" for call in git.call_args_list))
        self.assertEqual(self.run_git(self.checkout, "rev-parse", "HEAD"), head)
        result = self.check("on")
        self.assertEqual(result["status"], "updated")
        self.assertTrue(result["reload_skills"] and result["tests_ok"])
        self.assertEqual(result["client_version"], "1.0.1")
        self.assertEqual((self.checkout / ".env").read_text(), "M8_AUTO_UPDATE=on\n")
        self.assertEqual(self.check("on")["status"], "up_to_date")

    def test_dirty_and_branch_are_never_merged(self):
        self.publish("1.0.1", "1.0.0")
        dirty = self.checkout / "notes.txt"
        dirty.write_text("keep")
        self.assertEqual(self.check("on")["status"], "blocked_dirty")
        self.assertEqual(dirty.read_text(), "keep")
        dirty.unlink()
        self.run_git(self.checkout, "switch", "-c", "feature")
        self.assertEqual(self.check("on")["status"], "blocked_branch")
        self.assertEqual(m8_update.local_version(self.checkout)["version"], "1.0.0")


class TestApprovalCLI(unittest.TestCase):
    def test_approve_uses_reviewed_hash_and_editor_note(self):
        with patch.object(m8, "_http_json", return_value={}) as request, redirect_stdout(io.StringIO()):
            self.assertEqual(m8.main(["approve", "demo", "--hash", "a" * 64, "--note", "Pode renderizar",
                                      "--acknowledge-qa-warnings"]), 0)
        request.assert_called_once_with("POST", "/v1/projects/demo/approve", {
            "composition_hash": "a" * 64, "approval_note": "Pode renderizar", "approved_by": "editor",
            "acknowledge_qa_warnings": True,
        })

    def test_render_approval_conflicts_display_studio(self):
        for code in ("approval_required", "approval_stale"):
            error = m8.EngineHTTPError(409, "/v1/projects/demo/render", json.dumps({
                "detail": {"code": code, "studio_url": "http://localhost:3010/#project/demo"},
            }))
            with patch.object(m8, "_http_json", side_effect=error), redirect_stdout(io.StringIO()) as out:
                self.assertEqual(m8.main(["render", "demo"]), 1)
            self.assertEqual(json.loads(out.getvalue())["code"], code)
            self.assertIn("3010/#project/demo", out.getvalue())
