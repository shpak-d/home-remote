"""All OS/serial operations are mocked. Never open a real input or IR device."""

import asyncio
import errno
import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from home_remote.app import COOKIE, create_app
from home_remote.config import Config
from home_remote.storage import Store, csrf
from home_remote.usb_ir import COMMANDS, MAX_ACK, IrError, LinuxSerial, UsbIr


class FakePort:
    def __init__(self):
        self.calls, self.closed = [], False
        self.failure = None
        self.entered, self.release = threading.Event(), threading.Event()
        self.block = False

    def check(self):
        if self.failure:
            raise self.failure

    def exchange(self, payload, expected):
        self.calls.append(payload)
        self.entered.set()
        if self.block and not self.release.wait(3):
            raise IrError("ack_timeout", 504)
        if self.failure:
            raise self.failure
        return expected

    def close(self):
        self.closed = True


class TransportTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.port = FakePort()
        self.factory = Mock(return_value=self.port)
        self.ir = UsbIr(Config(usb_ir_enabled=True), factory=self.factory)

    async def asyncTearDown(self):
        self.port.release.set()
        await self.ir.close()

    async def test_allowlist_exact_bytes_and_ack_no_tv_state(self):
        for command, (payload, ack) in COMMANDS.items():
            result = await self.ir.run(command)
            self.assertEqual(self.port.calls[-1], payload)
            self.assertEqual(
                result,
                {
                    "command": command,
                    "ack": ack,
                    "transmitted": True,
                    "tv_state": "unknown",
                },
            )
        self.factory.assert_called_once_with("/dev/home-remote-ir")
        for invalid in ["1\nanything", ["power_on"], True, b"1"]:
            with self.assertRaises(IrError):
                await self.ir.run(invalid)
        self.assertEqual(len(self.port.calls), 5)

    async def test_status_never_transmits_and_detects_removal(self):
        self.assertTrue((await self.ir.status())["available"])
        self.assertFalse(self.port.calls)
        self.port.failure = OSError(errno.ENODEV, "removed")
        state = await self.ir.status()
        self.assertFalse(state["available"])
        self.assertEqual(state["error"], "device_unavailable")
        self.assertTrue(self.port.closed)

    async def test_disabled_is_lazy(self):
        ir = UsbIr(Config(), factory=self.factory)
        try:
            self.assertFalse((await ir.status())["enabled"])
            with self.assertRaises(IrError) as raised:
                await ir.run("power_on")
            self.assertEqual(raised.exception.code, "disabled")
            self.factory.assert_not_called()
        finally:
            await ir.close()

    async def test_missing_permission_and_busy_device_errors(self):
        for number, code in [
            (errno.ENOENT, "device_unavailable"),
            (errno.EACCES, "permission_denied"),
            (errno.EBUSY, "device_busy"),
        ]:
            self.factory.side_effect = OSError(number, "private path")
            state = await self.ir.status()
            self.assertFalse(state["available"])
            self.assertEqual(state["error"], code)
            self.assertNotIn("private", str(state))

    async def test_concurrency_cancellation_and_no_toggle_retry(self):
        self.port.block = True
        task = asyncio.create_task(self.ir.run("power_toggle"))
        self.assertTrue(await asyncio.to_thread(self.port.entered.wait, 1))
        self.assertTrue((await self.ir.status())["busy"])
        with self.assertRaises(IrError) as raised:
            await self.ir.run("volume_up")
        self.assertEqual(raised.exception.status, 409)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        with self.assertRaises(IrError):
            await self.ir.run("power_toggle")
        self.port.release.set()
        await self.ir.close()
        self.assertEqual(self.port.calls, [b"p"])
        self.assertTrue(self.port.closed)

    async def test_ack_timeout_closes_and_does_not_retry(self):
        def timeout(payload, expected):
            self.port.calls.append(payload)
            raise IrError("ack_timeout", 504)

        self.port.exchange = timeout
        with self.assertRaises(IrError) as raised:
            await self.ir.run("power_toggle")
        self.assertEqual(raised.exception.status, 504)
        self.assertEqual(self.port.calls, [b"p"])
        self.assertTrue(self.port.closed)
        self.assertFalse(self.ir.snapshot()["available"])


class LinuxSerialTests(unittest.TestCase):
    def port(self):
        port = object.__new__(LinuxSerial)
        port.fd, port.termios = 999999, Mock()
        port.termios.error = type("TermiosError", (Exception,), {})
        return port

    def test_termios_error_is_controlled_and_no_write_occurs(self):
        port = self.port()
        port.termios.tcflush.side_effect = port.termios.error(5, "mock unplug")
        with (
            patch("home_remote.usb_ir.os.write") as write,
            self.assertRaises(IrError) as raised,
        ):
            port.exchange(b"p", "OK: POWER TOGGLE")
        self.assertEqual(raised.exception.code, "device_unavailable")
        write.assert_not_called()

    def test_total_deadline_does_not_restart_for_each_byte(self):
        port = self.port()
        with (
            patch("home_remote.usb_ir.time.monotonic", side_effect=[0, 0.1, 0.6, 1.1]),
            patch(
                "home_remote.usb_ir.select.select",
                return_value=([port.fd], [port.fd], []),
            ),
            patch("home_remote.usb_ir.os.write", return_value=1) as write,
            patch("home_remote.usb_ir.os.read", return_value=b"O") as read,
            self.assertRaises(IrError) as raised,
        ):
            port.exchange(b"p", "OK: POWER TOGGLE")
        self.assertEqual(raised.exception.code, "ack_timeout")
        write.assert_called_once()
        read.assert_called_once()

    def test_status_detects_device_replacement_and_hangup(self):
        port = self.port()
        port.path = "/dev/mock"
        opened = SimpleNamespace(st_dev=1, st_ino=2, st_rdev=3)
        changed = SimpleNamespace(st_dev=1, st_ino=4, st_rdev=5)
        poll = Mock()
        poll.poll.return_value = [(port.fd, 16)]
        with (
            patch("home_remote.usb_ir.os.fstat", return_value=opened),
            patch("home_remote.usb_ir.os.stat", return_value=changed) as path_stat,
            patch("home_remote.usb_ir.select.poll", return_value=poll, create=True),
            patch("home_remote.usb_ir.select.POLLIN", 1, create=True),
            patch("home_remote.usb_ir.select.POLLHUP", 16, create=True),
            patch("home_remote.usb_ir.select.POLLERR", 8, create=True),
            patch("home_remote.usb_ir.select.POLLNVAL", 32, create=True),
        ):
            with self.assertRaises(OSError):
                port.check()
            path_stat.return_value = opened
            with self.assertRaises(OSError):
                port.check()
            poll.poll.return_value = []
            port.check()

    def test_ack_line_fragmentation_crlf_and_stale_flush(self):
        for ending in [b"\n", b"\r\n"]:
            port = self.port()
            sequence = [bytes([byte]) for byte in b"OK: POWER ON" + ending]
            with (
                patch(
                    "home_remote.usb_ir.select.select",
                    return_value=([port.fd], [port.fd], []),
                ),
                patch("home_remote.usb_ir.os.write", return_value=1) as write,
                patch("home_remote.usb_ir.os.read", side_effect=sequence),
            ):
                self.assertEqual(port.exchange(b"1", "OK: POWER ON"), "OK: POWER ON")
                write.assert_called_once_with(port.fd, b"1")
                port.termios.tcflush.assert_called_once_with(
                    port.fd, port.termios.TCIFLUSH
                )

    def test_timeout_eof_wrong_and_oversized_ack(self):
        for data, code in [
            (b"", "device_unavailable"),
            (b"OK: POWER OFF\n", "unexpected_ack"),
            (b"x" * MAX_ACK, "unexpected_ack"),
        ]:
            port = self.port()
            reads = [bytes([byte]) for byte in data] if data else [b""]
            with (
                patch(
                    "home_remote.usb_ir.select.select",
                    return_value=([port.fd], [port.fd], []),
                ),
                patch("home_remote.usb_ir.os.write", return_value=1),
                patch("home_remote.usb_ir.os.read", side_effect=reads),
            ):
                with self.assertRaises((IrError, OSError)) as raised:
                    port.exchange(b"1", "OK: POWER ON")
                if isinstance(raised.exception, IrError):
                    self.assertEqual(raised.exception.code, code)
        for ready in [([], [], []), ([], [999999], [])]:
            with (
                patch(
                    "home_remote.usb_ir.select.select",
                    side_effect=[ready, ([], [], [])],
                ),
                patch("home_remote.usb_ir.os.write", return_value=1) as write,
            ):
                with self.assertRaises(IrError) as raised:
                    self.port().exchange(b"p", "OK: POWER TOGGLE")
                self.assertEqual(raised.exception.code, "ack_timeout")
                self.assertLessEqual(write.call_count, 1)

    def test_nonblocking_exclusive_115200_8n1_and_failure_cleanup(self):
        termios = SimpleNamespace(
            CS8=48,
            CREAD=128,
            CLOCAL=2048,
            B115200=4098,
            VMIN=6,
            VTIME=5,
            TCSANOW=0,
            TIOCEXCL=21516,
            tcgetattr=Mock(return_value=[1, 1, 1, 1, 1, 1, [0] * 32]),
            tcsetattr=Mock(),
            error=type("TermiosError", (Exception,), {}),
        )
        fcntl = SimpleNamespace(LOCK_EX=2, LOCK_NB=4, flock=Mock(), ioctl=Mock())
        with (
            patch.dict("sys.modules", {"termios": termios, "fcntl": fcntl}),
            patch("home_remote.usb_ir.sys.platform", "linux"),
            patch("home_remote.usb_ir.os.O_NOCTTY", 256, create=True),
            patch("home_remote.usb_ir.os.O_NONBLOCK", 2048, create=True),
            patch("home_remote.usb_ir.os.O_CLOEXEC", 524288, create=True),
            patch("home_remote.usb_ir.os.open", return_value=999999) as opened,
            patch(
                "home_remote.usb_ir.os.fstat",
                return_value=SimpleNamespace(st_mode=0o20660),
            ),
            patch("home_remote.usb_ir.os.close") as close,
        ):
            port = LinuxSerial("/dev/mock")
            self.assertTrue(opened.call_args.args[1] & 2048)
            attrs = termios.tcsetattr.call_args.args[2]
            self.assertEqual(attrs[:6], [0, 0, 48 | 128 | 2048, 0, 4098, 4098])
            self.assertEqual((attrs[6][6], attrs[6][5]), (0, 0))
            fcntl.ioctl.assert_called_once_with(999999, termios.TIOCEXCL)
            port.close()
            termios.tcsetattr.side_effect = OSError(errno.EIO, "mock")
            with self.assertRaises(OSError):
                LinuxSerial("/dev/mock")
            self.assertEqual(close.call_count, 2)


class TvApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.config = Config(
            database=Path(self.temp.name) / "test.sqlite3",
            backend="dry-run",
            host="127.0.0.1",
            network="127.0.0.0/8",
            startup_wait=0,
            usb_ir_enabled=True,
        )
        self.store = Store(self.config.database)
        self.port = FakePort()
        self.factory = Mock(return_value=self.port)
        self.ir = UsbIr(self.config, factory=self.factory)
        self.app = create_app(self.config, self.store, usb_ir=self.ir)
        self.client = TestClient(
            self.app, base_url=self.config.origin, client=("127.0.0.1", 1234)
        )
        self.client.__enter__()
        self.token = self.store.issue("phone", "controller", 60)
        self.headers = {"Origin": self.config.origin, "X-CSRF-Token": csrf(self.token)}

    def login(self):
        self.client.cookies.set(COOKIE, self.token, path="/api")

    def tearDown(self):
        self.port.release.set()
        self.client.__exit__(None, None, None)
        self.temp.cleanup()

    def send(self, command="power_on", **kwargs):
        return self.client.post(
            "/api/tv/command",
            json={"command": command},
            headers=kwargs.pop("headers", self.headers),
            **kwargs,
        )

    def test_auth_guards_and_revocation_never_touch_usb(self):
        self.assertEqual(self.client.get("/api/tv/status").status_code, 401)
        self.assertEqual(self.send().status_code, 401)
        self.login()
        for headers in [
            {},
            {"Origin": "http://evil.test"},
            {"Origin": self.config.origin},
            {**self.headers, "Host": "evil.test"},
        ]:
            self.assertEqual(self.send(headers=headers).status_code, 403)
        self.store.logout(self.token)
        self.assertEqual(self.send().status_code, 401)
        self.factory.assert_not_called()

    def test_strict_payload_and_controller_authorized_commands(self):
        self.login()
        for raw in [
            '{"command":"1"}',
            '{"command":true}',
            '{"command":"shell"}',
            '{"command":"power_on","path":"/dev/uinput"}',
            '{"command":"power_on","bytes":"p"}',
            '{"command":"power_on","command":"power_off"}',
            '{"command":NaN}',
        ]:
            response = self.client.post(
                "/api/tv/command",
                content=raw,
                headers={**self.headers, "Content-Type": "application/json"},
            )
            self.assertEqual(response.status_code, 400)
        self.factory.assert_not_called()
        for command in COMMANDS:
            self.assertEqual(self.send(command).status_code, 200)
        self.assertEqual(self.port.calls, [b"1", b"0", b"p", b"+", b"-"])

    def test_missing_ir_keeps_health_input_and_session_working(self):
        self.factory.side_effect = FileNotFoundError(errno.ENOENT, "missing")
        self.login()
        self.assertFalse(self.client.get("/api/tv/status").json()["available"])
        self.assertEqual(self.send().status_code, 503)
        self.assertTrue(self.client.get("/health/ready").json()["ready"])
        self.assertEqual(self.client.get("/api/session").status_code, 200)
        self.assertTrue(self.app.state.writer.ready)

    def test_timeout_result_unknown_and_rate_limit(self):
        self.login()
        self.port.exchange = Mock(side_effect=IrError("ack_timeout", 504))
        result = self.send("power_toggle")
        self.assertEqual(result.status_code, 504)
        self.assertEqual(
            result.json(),
            {"error": "ack_timeout", "transmitted": None, "tv_state": "unknown"},
        )
        self.port.exchange.assert_called_once()
        statuses = [self.client.get("/api/tv/status").status_code for _ in range(35)]
        self.assertIn(429, statuses)

    def test_blocked_ir_does_not_block_ws_health_or_auth(self):
        self.login()
        self.store.create_admin("USB blocked test phrase")
        self.port.block = True
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(self.send, "power_toggle")
            try:
                self.assertTrue(self.port.entered.wait(1))
                self.assertEqual(self.send("volume_up").status_code, 409)
                self.assertTrue(self.client.get("/health/ready").json()["ready"])
                with self.client.websocket_connect(
                    f"ws://{self.config.authority}/api/ws",
                    headers={"Origin": self.config.origin},
                ) as ws:
                    ws.send_json({"type": "hello", "csrf": csrf(self.token), "now": 0})
                    welcome = ws.receive_json()
                    ws.send_json(
                        {
                            "v": 1,
                            "epoch": welcome["epoch"],
                            "seq": 1,
                            "sent_ms": 0.0,
                            "type": "key",
                            "key": "KEY_A",
                            "action": "tap",
                        }
                    )
                    ws.send_json(
                        {
                            "v": 1,
                            "epoch": welcome["epoch"],
                            "seq": 2,
                            "sent_ms": 0.0,
                            "type": "heartbeat",
                        }
                    )
                    self.assertEqual(ws.receive_json()["type"], "heartbeat")
                response = self.client.post(
                    "/api/login",
                    json={"name": "admin", "password": "USB blocked test phrase"},
                    headers={"Origin": self.config.origin},
                )
                self.assertEqual(response.status_code, 200)
            finally:
                self.port.release.set()
            self.assertEqual(future.result(2).status_code, 200)
        self.assertEqual(self.port.calls, [b"p"])
        self.assertTrue(self.app.state.writer.state.controller.backend.frames)


class IrConfigurationTests(unittest.TestCase):
    def test_env_and_path_validation(self):
        with patch.dict(
            os.environ,
            {
                "HOME_REMOTE_USB_IR_ENABLED": "1",
                "HOME_REMOTE_USB_IR_DEVICE": "/dev/mock",
            },
        ):
            config = Config.from_env()
            self.assertTrue(config.usb_ir_enabled)
            self.assertEqual(config.usb_ir_device, "/dev/mock")
        with (
            patch.dict(os.environ, {"HOME_REMOTE_USB_IR_ENABLED": "true"}),
            self.assertRaises(ValueError),
        ):
            Config.from_env()
        with self.assertRaises(ValueError):
            Config(usb_ir_device="/tmp/arbitrary")
