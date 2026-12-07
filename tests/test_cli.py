from contextlib import redirect_stdout, redirect_stderr
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from home_remote_poc.cli import main

ROOT = Path(__file__).resolve().parents[1]
BASE = ["--settle-seconds", "0", "--linger-seconds", "0"]


class CliTests(unittest.TestCase):
    def invoke(self, *args):
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(BASE + list(args))
        return code, [json.loads(line) for line in output.getvalue().splitlines()]

    def test_no_command_only_help_and_no_backend(self):
        with patch("home_remote_poc.cli.DryRunBackend") as dry, patch("home_remote_poc.cli.UInputBackend") as real:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([]), 0)
            dry.assert_not_called()
            real.assert_not_called()

    def test_default_is_dry_run_with_balanced_cleanup(self):
        with patch("home_remote_poc.cli.UInputBackend") as real:
            code, records = self.invoke("release-check", "--seconds", "0", "--keys", "KEY_LEFTCTRL", "KEY_LEFTSHIFT",
                                        "--buttons", "left", "right", "middle")
            real.assert_not_called()
        self.assertEqual(code, 0)
        self.assertEqual(sum(r["event"] == "frame" for r in records), 10)
        self.assertEqual(next(r for r in records if r["event"] == "released")["held_count"], 0)
        self.assertFalse(records[0]["virtual_devices_created"])
        self.assertEqual(records[-1]["event"], "closed")

    def test_info_never_imports_or_creates_real_backend(self):
        with patch("home_remote_poc.cli.UInputBackend") as real:
            code, records = self.invoke("--backend", "uinput", "info")
            real.assert_not_called()
        self.assertEqual(code, 0)
        self.assertEqual(records[0]["event"], "info")

    def test_devices_command_does_not_emit_input(self):
        code, records = self.invoke("devices", "--seconds", "0")
        self.assertEqual(code, 0)
        self.assertNotIn("frame", [r["event"] for r in records])

    def test_every_supported_action_dry_run(self):
        actions = [("move", "--dx", "12", "--dy", "-3"), ("click", "left"), ("click", "right"),
                   ("scroll", "--x", "-1", "--y", "2"), ("key", "KEY_A"),
                   ("chord", "KEY_LEFTCTRL", "KEY_A"), ("media", "play-pause")]
        for action in actions:
            with self.subTest(action=action):
                code, records = self.invoke(*action)
                self.assertEqual(code, 0)
                self.assertIn("frame", [r["event"] for r in records])
                self.assertEqual(records[-2]["held_count"], 0)

    def test_validation_precedes_any_backend(self):
        cases = [("--backend", "uinput", "key", "KEY_A"), ("key", "INVALID"),
                 ("move", "--dx", "1001"), ("scroll", "--y", "11"),
                 ("chord", "KEY_A", "KEY_LEFTCTRL"), ("chord", "KEY_LEFTCTRL", "KEY_LEFTCTRL"),
                 ("hold", "--seconds", "nan"), ("hold", "--seconds", "31"),
                 ("hold", "--keys", "--buttons"), ("hold", "--keys", "KEY_A", "KEY_A")]
        for args in cases:
            with self.subTest(args=args), patch("home_remote_poc.cli.UInputBackend") as real, \
                    patch("home_remote_poc.cli.DryRunBackend") as dry, redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exc:
                    main(BASE + list(args))
                self.assertEqual(exc.exception.code, 2)
                real.assert_not_called()
                dry.assert_not_called()

    def test_real_input_has_minimum_hotplug_and_linger_wait(self):
        with patch("home_remote_poc.cli.UInputBackend") as real, redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                main(BASE + ["--backend", "uinput", "--execute", "key", "KEY_A"])
            real.assert_not_called()

    def test_backend_error_produces_nonzero_status(self):
        with patch("home_remote_poc.cli.DryRunBackend", side_effect=OSError("unavailable")):
            code, records = self.invoke("key", "KEY_A")
        self.assertEqual(code, 1)
        self.assertEqual(records[-1]["event"], "error")


class ProcessTests(unittest.TestCase):
    def run_cli(self, *args):
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1")
        return subprocess.run([sys.executable, "-m", "home_remote_poc", *BASE, *args],
                              cwd=ROOT, env=env, text=True, capture_output=True, timeout=10)

    def test_abrupt_exit_skips_release_and_close_in_child_only(self):
        result = self.run_cli("crash-test", "--mode", "exit", "--seconds", "0")
        self.assertEqual(result.returncode, 99, result.stderr)
        records = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(records[-1]["event"], "crash_trigger")
        self.assertFalse(any(r["event"] in ("released", "closed") for r in records))
        self.assertTrue(all(r["events"][0][2] == 1 for r in records if r["event"] == "frame"))

    def test_handled_sigterm_runs_release_and_close(self):
        result = self.run_cli("crash-test", "--mode", "term", "--seconds", "0")
        self.assertEqual(result.returncode, 143, result.stderr)
        records = [json.loads(line) for line in result.stdout.splitlines()]
        released = [r for r in records if r["event"] == "frame" and r["events"][0][2] == 0]
        self.assertEqual(len(released), 2)
        self.assertIn("closed", [r["event"] for r in records])
        self.assertEqual(records[-1], {"event": "interrupted", "signal": 15})

    @unittest.skipUnless(sys.platform == "linux", "actual SIGKILL semantics require Linux")
    def test_sigkill_never_runs_python_cleanup(self):
        result = self.run_cli("crash-test", "--mode", "kill", "--seconds", "0")
        self.assertEqual(result.returncode, -9)
        self.assertNotIn('"event": "closed"', result.stdout)

    def test_real_backend_fails_without_device_or_wrong_platform(self):
        # Deliberately omit --execute: this test can never inject even on a prepared Linux host.
        result = self.run_cli("--backend", "uinput", "key", "KEY_A")
        self.assertEqual(result.returncode, 2)
        self.assertNotIn('"event": "ready"', result.stdout)
