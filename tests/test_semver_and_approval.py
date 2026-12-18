import io
import json
import os
import shutil
import sys
import threading
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import m8
import m8_update


HEALTH = {"status": "ok", "engine_version": "1.0.0", "min_client_version": "1.0.0"}


class TestStorageVersion(unittest.TestCase):
    def test_tier_checks_minimum_before_sending_transition(self):
        args = m8.build_parser().parse_args(["tier", "project", "--to", "WARM"])
        with patch.object(m8, "_http_json", return_value={**HEALTH, "engine_version": "1.3.0"}) as request:
            with self.assertRaisesRegex(RuntimeError, r"1\.12\.0"):
                m8.cmd_tier(args)
            request.assert_called_once_with("GET", "/health", timeout=4)

        with patch.object(m8, "_http_json", side_effect=[{**HEALTH, "engine_version": "1.12.0"}, {}]) as request:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(m8.cmd_tier(args), 0)
            request.assert_called_with(
                "POST", "/v1/projects/project/storage/transition",
                {"target_tier": "WARM", "keep_renders_in_cold": True},
            )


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

    def publish(self, version, server, *, skill=False, files=None):
        (self.source / "version.json").write_text(json.dumps({"version": version, "min_server_version": server}))
        (self.source / ".gitignore").write_text(".env\n.m8-update-cache.json\n*.part\n")
        tests = self.source / "tests"
        tests.mkdir(exist_ok=True)
        (tests / "test_release.py").write_text('import unittest\nclass ReleaseTest(unittest.TestCase):\n    def test_release(self):\n        pass\n')
        if skill:
            path = self.source / ".agents/skills/example/SKILL.md"
            path.parent.mkdir(parents=True)
            path.write_text("New skill")
        for filename, content in (files or {}).items():
            path = self.source / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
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

    def test_unavailable_fetch_reports_reason_for_check_and_update(self):
        missing = self.root / "missing-remote"
        self.run_git(self.checkout, "remote", "set-url", "origin", str(missing))

        with redirect_stderr(io.StringIO()) as err:
            payload = self.check("on")
        self.assertEqual(payload["status"], "update_check_unavailable")
        self.assertIn("does not appear to be a git repository", payload["update_error"])
        self.assertNotIn(str(missing), payload["update_error"])
        self.assertEqual(err.getvalue().splitlines(), [
            f"update_check_unavailable: {payload['update_error']}",
        ])

        with (patch.object(m8, "REPO_ROOT", self.checkout),
              patch.object(m8, "_http_json", return_value=HEALTH),
              redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err):
            self.assertEqual(m8.main(["update"]), 1)
        self.assertEqual(json.loads(out.getvalue())["update_error"], payload["update_error"])
        self.assertEqual(len(err.getvalue().splitlines()), 1)

    def test_unavailable_fetch_redacts_credentials_and_limits_diagnostic(self):
        git = m8_update.git
        detail = (
            "\n fatal: unable to access 'https://private-user:plain-secret@example.invalid/private"
            "/repo?access_token=query-secret': Authentication failed; "
            "ghp_example_fake github_pat_example_fake Bearer bearer-example "
            "'C:\\Users\\Private Name\\vault' arbitrary-value " + "x" * 200 +
            "\nSecond line"
        )

        def fail_fetch(root, *args, **kwargs):
            if args[0] == "fetch":
                raise subprocess.CalledProcessError(128, args, stderr=detail)
            return git(root, *args, **kwargs)

        with (patch.object(m8_update, "git", side_effect=fail_fetch),
              patch.dict(os.environ, {"M8_API_KEY": "arbitrary-value"}),
              redirect_stderr(io.StringIO()) as err):
            payload = self.check("notify")
        self.assertEqual(payload["status"], "update_check_unavailable")
        message = payload["update_error"]
        self.assertIn("https://***@example.invalid/***", message)
        self.assertIn("Authentication failed", message)
        self.assertEqual(len(message), 200)
        emitted = json.dumps(payload) + err.getvalue()
        for secret in ("plain-secret", "private-user", "/private", "query-secret", "ghp_",
                       "github_pat_", "bearer-example", "Private Name", "arbitrary-value", "Second line"):
            self.assertNotIn(secret, emitted)

    def test_successful_update_checks_have_no_diagnostic(self):
        payload = self.check("notify")
        self.assertEqual(payload["status"], "up_to_date")
        self.assertIsNone(payload.get("update_error"))

    def test_release_updates_141_and_reloads_both_instruction_files(self):
        health = {**HEALTH, "engine_version": "1.12.0"}
        self.publish("1.4.1", "1.7.0")
        self.run_git(self.checkout, "pull", "--ff-only")
        instructions = ["AGENTS.md", ".agents/skills/editar-video-m8/SKILL.md"]
        version = m8_update.local_version(m8.REPO_ROOT)
        self.assertEqual(version, {"version": "1.7.0", "min_server_version": "1.12.0"})
        self.publish(version["version"], version["min_server_version"],
                     files={name: (m8.REPO_ROOT / name).read_text(encoding="utf-8")
                            for name in [*instructions, ".gitignore", "m8.py", "m8_update.py", "voice_cli.py", "library_cli.py"]})

        with redirect_stderr(io.StringIO()) as err:
            payload = self.check("on", health)
        self.assertEqual(payload["status"], "updated")
        self.assertEqual(payload["previous_client_version"], "1.4.1")
        self.assertEqual(payload["client_version"], "1.7.0")
        self.assertTrue(payload["compatible"] and payload["tests_ok"])
        self.assertTrue(payload["reload_required"] and payload["reload_skills"] and payload["cli_changed"])
        self.assertEqual(payload["reload_files"], sorted(instructions))
        self.assertEqual(payload["action_required"], m8_update.RELOAD_ACTION)
        self.assertIn("STOP", err.getvalue())
        self.assertIsNone(payload.get("update_error"))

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

    def test_command_update_matches_check_contract_and_stdout(self):
        files = {
            ".agents/skills/editar-video-m8/references/spec-schema.md": "Nova referência",
            ".agents/skills/editar-video-m8/SKILL.md": "Nova skill",
            "AGENTS.md": "Nova regra",
            "m8.py": "# CLI changed",
            "README.md": "Not an instruction file in the update contract",
        }
        self.publish("1.0.1", "1.0.0", files=files)
        with (patch.object(m8, "REPO_ROOT", self.checkout),
              patch.object(m8, "_http_json", return_value=HEALTH),
              redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err):
            self.assertEqual(m8.main(["update"]), 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(list(payload)[:3], ["reload_required", "action_required", "reload_files"])
        self.assertTrue(payload["reload_skills"] and payload["reload_required"] and payload["cli_changed"])
        self.assertEqual(payload["reload_files"], sorted(set(files) - {"m8.py", "README.md"}))
        self.assertEqual(payload["reload_reason"], "updated 1.0.0 -> 1.0.1; 3 instruction file(s) changed")
        self.assertEqual(payload["action_required"], m8_update.RELOAD_ACTION)
        self.assertEqual(len(err.getvalue().splitlines()), 2)

    def test_python_only_update_does_not_require_reload(self):
        self.publish("1.0.1", "1.0.0", files={"m8.py": "# CLI changed", "m8_update.py": "# Internal change"})
        payload = self.check("on")
        self.assertTrue(payload["updated"] and payload["cli_changed"])
        self.assertFalse(payload["reload_required"] or payload["reload_skills"])
        self.assertEqual(payload["reload_files"], [])
        self.assertIsNone(payload["action_required"])

    def test_below_minimum_even_in_off_mode_or_with_dirty_checkout(self):
        health = {**HEALTH, "min_client_version": "1.0.1"}
        payload = self.check("off", health)
        self.assertTrue(payload["client_below_minimum"])
        self.assertIn("python m8.py update", payload["action_required"])
        self.assertFalse(payload["reload_required"])
        (self.checkout / "version.json").write_text(
            json.dumps({"version": "1.0.0", "min_server_version": "1.0.0", "local_edit": True}),
            encoding="utf-8",
        )
        with (patch.object(m8, "REPO_ROOT", self.checkout), patch.object(m8, "_http_json", return_value=health),
              redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO())):
            self.assertEqual(m8.main(["update"]), 1)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["status"], "blocked_dirty")
        self.assertIn("version.json", payload["update_error"])
        self.assertTrue(payload["client_below_minimum"])
        self.assertIn("python m8.py update", payload["action_required"])

    def real_check(self):
        for name in ("m8.py", "m8_update.py", "download_batch.py", "voice_cli.py", "library_cli.py"):
            shutil.copyfile(m8.REPO_ROOT / name, self.source / name)
        self.publish("1.1.1", "1.1.0")

        # Let the disposable checkout launch a genuine Python CLI with the current updater.
        self.run_git(self.checkout, "pull", "--ff-only")
        files = {
            "AGENTS.md": "Regra atualizada",
            ".agents/skills/editar-video-m8/SKILL.md": "Skill atualizada",
            ".agents/skills/editar-video-m8/references/spec-schema.md": "Referência atualizada",
        }
        self.publish("1.1.2", "1.1.0", files=files)

        class EngineStub(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/health":
                    response = {"status": "ok", "engine_version": "1.1.0", "min_client_version": "1.0.0"}
                elif self.path == "/v1/satellites":
                    response = {"rea_video": {"reachable": True}}
                else:
                    response = {}
                body = json.dumps(response).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        with ThreadingHTTPServer(("127.0.0.1", 0), EngineStub) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                result = subprocess.run(
                    [sys.executable, str(self.checkout / "m8.py"), "check"], cwd=self.checkout,
                    env={**os.environ, "M8_AUTO_UPDATE": "on", "M8_ENGINE_URL": f"http://127.0.0.1:{server.server_port}",
                         "M8_API_KEY": "", "PYTHONDONTWRITEBYTECODE": "1"},
                    capture_output=True, text=True, encoding="utf-8", check=True, timeout=60,
                )
            finally:
                server.shutdown()
                thread.join()
        payload = json.loads(result.stdout)
        self.assertEqual(list(payload)[:3], ["reload_required", "action_required", "reload_files"])
        self.assertEqual(payload["reload_files"], sorted(files))
        self.assertTrue(payload["ok"] and payload["updated"] and payload["tests_ok"])
        self.assertTrue(payload["reload_skills"] and payload["reload_required"])
        self.assertFalse(payload["cli_changed"])
        self.assertEqual(payload["action_required"], m8_update.RELOAD_ACTION)
        self.assertEqual(len(result.stderr.splitlines()), 2)
        for filename, content in files.items():
            self.assertEqual((self.checkout / filename).read_text(encoding="utf-8"), content)
        self.assertEqual(self.run_git(self.checkout, "rev-parse", "HEAD"),
                         self.run_git(self.source, "rev-parse", "HEAD"))
        return result.stdout

    def test_auto_update_subprocess_with_disposable_remote(self):
        self.real_check()

    def test_dirty_and_branch_are_never_merged(self):
        self.publish("1.0.1", "1.0.0", files={"tracked.txt": "v1"})
        (self.checkout / "projetos" / "popcine").mkdir(parents=True)
        (self.checkout / "projetos" / "popcine" / "voz.py").write_text("print('local')", encoding="utf-8")
        (self.checkout / ".production").mkdir(parents=True)
        (self.checkout / ".production" / "state.json").write_text('{"ok": true}', encoding="utf-8")
        notes = self.checkout / "notes.txt"
        notes.write_text("keep", encoding="utf-8")

        updated = self.check("on")
        self.assertEqual(updated["status"], "updated")
        self.assertEqual(updated["client_version"], "1.0.1")
        self.assertEqual(notes.read_text(encoding="utf-8"), "keep")
        self.assertEqual(
            (self.checkout / "projetos" / "popcine" / "voz.py").read_text(encoding="utf-8"),
            "print('local')",
        )
        self.assertEqual(
            (self.checkout / ".production" / "state.json").read_text(encoding="utf-8"),
            '{"ok": true}',
        )

        self.publish("1.0.2", "1.0.0", files={"tracked.txt": "v2"})
        tracked = self.checkout / "tracked.txt"
        tracked.write_text("local edit", encoding="utf-8")
        with redirect_stderr(io.StringIO()):
            blocked_tracked = self.check("on")
        self.assertEqual(blocked_tracked["status"], "blocked_dirty")
        self.assertIn("tracked.txt", blocked_tracked["update_error"])
        self.assertEqual(tracked.read_text(encoding="utf-8"), "local edit")
        self.run_git(self.checkout, "checkout", "--", "tracked.txt")

        self.assertEqual(self.check("on")["status"], "updated")

        self.publish("1.0.3", "1.0.0", files={"collision.py": "remote"})
        collision = self.checkout / "collision.py"
        collision.write_text("local collision", encoding="utf-8")
        with redirect_stderr(io.StringIO()):
            blocked_collision = self.check("on")
        self.assertEqual(blocked_collision["status"], "blocked_dirty")
        self.assertIn("collision.py", blocked_collision["update_error"])
        self.assertEqual(collision.read_text(encoding="utf-8"), "local collision")
        collision.unlink()

        self.run_git(self.checkout, "switch", "-c", "feature")
        with redirect_stderr(io.StringIO()):
            blocked_branch = self.check("on")
        self.assertEqual(blocked_branch["status"], "blocked_branch")
        self.assertTrue(blocked_branch["update_error"])
        self.assertEqual(m8_update.local_version(self.checkout)["version"], "1.0.2")

    def test_fetch_failure_falls_back_to_already_fetched_origin_main(self):
        self.publish("1.0.1", "1.0.0")
        self.run_git(self.checkout, "fetch", "origin", "main")
        real_git = m8_update.git

        def timeout_fetch(root, *args, **kwargs):
            if args[0] == "fetch":
                raise subprocess.TimeoutExpired(["git", "fetch"], 15)
            return real_git(root, *args, **kwargs)

        with patch.object(m8_update, "git", side_effect=timeout_fetch):
            payload = self.check("on")
        self.assertEqual(payload["status"], "updated")
        self.assertEqual(payload["client_version"], "1.0.1")
        self.assertIn("Tempo limite excedido", payload["fetch_warning"])

    def test_default_auto_update_mode_is_on(self):
        self.publish("1.0.1", "1.0.0")
        with (patch.dict(os.environ, {}, clear=False),
              patch.object(m8, "REPO_ROOT", self.checkout),
              patch.object(m8, "ENV_FILE", self.checkout / ".env"),
              patch.object(m8, "_http_json", side_effect=lambda method, route, **kw: HEALTH if route == "/health" else {}),
              redirect_stdout(io.StringIO()) as out):
            os.environ.pop("M8_AUTO_UPDATE", None)
            self.assertEqual(m8.main(["check"]), 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["status"], "updated")
        self.assertEqual(payload["client_version"], "1.0.1")

    def test_health_connection_error_exposes_health_error_and_network_hint(self):
        with (patch.dict(os.environ, {"M8_AUTO_UPDATE": "on"}),
              patch.object(m8, "REPO_ROOT", self.checkout),
              patch.object(m8, "ENV_FILE", self.checkout / ".env"),
              patch.object(m8, "_http_json", side_effect=OSError("WinError 10060: timed out")),
              redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err):
            self.assertEqual(m8.main(["check"]), 1)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["status"], "server_version_unavailable")
        self.assertIn("WinError", payload["health_error"])
        self.assertIn("timed out", payload["health_error"])
        self.assertIn("sandbox", payload["network_hint"])
        self.assertIn("server_unreachable:", err.getvalue())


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
