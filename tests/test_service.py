import tempfile
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from home_remote.app import COOKIE, create_app
from home_remote.config import Config
from home_remote.guard import Bucket
from home_remote.protocol import COMMAND, Settings, decode
from home_remote.storage import Store, csrf, secret_hash
from home_remote.writer import BoundedDryRun, InputState, InputWriter
from home_remote_poc.codes import KEYS


def command(kind="move", **kwargs):
    base = {"v": 1, "epoch": "a" * 32, "seq": 1, "sent_ms": 0.0, "type": kind}
    base.update(kwargs)
    return base


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.now = 1000
        self.path = Path(self.temp.name) / "test.sqlite3"
        self.store = Store(self.path, clock=lambda: self.now)

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_admin_salted_no_plaintext(self):
        self.store.create_admin("a long test passphrase")
        self.assertTrue(self.store.check_admin("a long test passphrase"))
        self.assertFalse(self.store.check_admin("wrong"))
        with self.assertRaises(ValueError):
            self.store.create_admin("other long passphrase")
        self.assertNotIn(b"a long test passphrase", self.path.read_bytes())

    def test_password_minimum_and_salts(self):
        with self.assertRaises(ValueError):
            self.store.create_admin("short")
        self.assertNotEqual(
            secret_hash("password", bytes(16)), secret_hash("password", b"a" * 16)
        )

    def test_pin_once_expiry_and_replacement(self):
        pin = self.store.new_pin()
        self.assertIsNone(self.store.consume_pin("invalid!", "phone", 30))
        token = self.store.consume_pin(pin, "phone", 30)
        self.assertIsNotNone(token)
        self.assertIsNone(self.store.consume_pin(pin, "again", 30))
        pin = self.store.new_pin()
        self.now += 121
        self.assertIsNone(self.store.consume_pin(pin, "expired", 30))

    def test_session_digest_expiry_logout(self):
        token = self.store.issue("phone", "controller", 30)
        self.assertEqual(self.store.session(token)["name"], "phone")
        self.assertNotEqual(
            self.store.db.execute("SELECT digest FROM sessions").fetchone()[0], token
        )
        self.now += 30
        self.assertIsNone(self.store.session(token))
        token = self.store.issue("phone", "controller", 30)
        self.store.logout(token)
        self.assertIsNone(self.store.session(token))

    def test_revoke_all_device_sessions(self):
        token = self.store.issue("phone", "controller", 30)
        self.store.revoke(self.store.session(token)["id"])
        self.assertIsNone(self.store.session(token))

    def test_settings_isolation_persistence_and_backup(self):
        a = self.store.session(self.store.issue("a", "controller", 30))["id"]
        b = self.store.session(self.store.issue("b", "controller", 30))["id"]
        self.store.settings(a, Settings(sensitivity=2.0), name="new name")
        self.assertEqual(self.store.settings(b)["settings"]["sensitivity"], 1.3)
        backup = Path(self.temp.name) / "backup.sqlite3"
        self.store.backup(backup)
        other = Store(backup)
        self.assertEqual(other.settings(a)["name"], "new name")
        other.close()

    def test_attempt_limits_persist(self):
        for _ in range(5):
            self.assertTrue(self.store.allowed_attempt("192.168.0.4"))
        self.assertFalse(self.store.allowed_attempt("192.168.0.4"))
        self.assertTrue(self.store.allowed_attempt("192.168.0.5"))
        self.store.close()
        self.store = Store(self.path, clock=lambda: self.now)
        self.assertFalse(self.store.allowed_attempt("192.168.0.4"))
        self.now += 301
        self.assertTrue(self.store.allowed_attempt("192.168.0.4"))


class ProtocolTests(unittest.TestCase):
    def test_strict_schema(self):
        self.assertEqual(COMMAND.validate_python(command(x=1, y=0)).x, 1)
        for changes in [
            {"x": True},
            {"x": 1.5},
            {"x": 1001},
            {"extra": "x"},
            {"type": "shell"},
            {"seq": True},
            {"v": True},
        ]:
            data = command(x=1, y=0)
            data.update(changes)
            with self.assertRaises(ValueError):
                COMMAND.validate_python(data)

    def test_keys_and_modifier_layout_chord(self):
        COMMAND.validate_python(command("chord", keys=["KEY_LEFTALT", "KEY_LEFTSHIFT"]))
        for keys in [
            ["KEY_A", "KEY_B"],
            ["KEY_LEFTCTRL", "KEY_LEFTCTRL"],
            ["KEY_LEFTCTRL", "KEY_EXEC"],
        ]:
            with self.assertRaises(ValueError):
                COMMAND.validate_python(command("chord", keys=keys))

    def test_duplicate_and_nonfinite_json(self):
        for text in [
            '{"x":1,"x":2}',
            '{"x":NaN}',
            '{"x":Infinity}',
            "[" * 1500 + "0" + "]" * 1500,
        ]:
            with self.assertRaises(ValueError):
                decode(text)

    def test_bucket_refill(self):
        now = [0]
        bucket = Bucket(2, 2, clock=lambda: now[0])
        self.assertTrue(bucket.allow())
        self.assertTrue(bucket.allow())
        self.assertFalse(bucket.allow())
        now[0] = 0.5
        self.assertTrue(bucket.allow())


class InputTests(unittest.TestCase):
    def setUp(self):
        self.backend = BoundedDryRun()
        self.state = InputState(self.backend)

    def tearDown(self):
        self.state.controller.close()

    def test_idempotence_conflict_and_ownership(self):
        down = {"type": "button", "button": "left", "action": "down"}
        self.state.apply("a", down)
        self.state.apply("a", down)
        self.assertEqual(len(self.backend.frames), 1)
        self.assertEqual(
            self.state.apply("b", {"type": "move", "x": 1, "y": 1}), "conflict"
        )
        self.assertEqual(self.state.apply("b", {**down, "action": "up"}), "conflict")
        self.assertEqual(len(self.state.controller.held), 1)
        self.state.release("b")
        self.assertEqual(len(self.state.controller.held), 1)
        self.state.release("a")
        self.assertFalse(self.state.controller.held)

    def test_layout_chord_preserves_held_modifiers(self):
        self.state.apply("a", {"type": "key", "key": "KEY_LEFTALT", "action": "down"})
        self.state.apply(
            "a", {"type": "chord", "keys": ["KEY_LEFTALT", "KEY_LEFTSHIFT"]}
        )
        self.assertEqual(
            self.state.controller.held, (("keyboard", KEYS["KEY_LEFTALT"]),)
        )

    def test_order_and_native_clicks(self):
        for cmd in [
            {"type": "move", "x": 2, "y": 3},
            {"type": "button", "button": "left", "action": "down"},
            {"type": "move", "x": 4, "y": 5},
            {"type": "button", "button": "left", "action": "up"},
        ]:
            self.state.apply("a", cmd)
        self.assertEqual(
            [frame[1][0][0] for frame in self.backend.frames], [2, 1, 2, 1]
        )

    def test_bounded_dry_run(self):
        for _ in range(700):
            self.state.apply("a", {"type": "move", "x": 1, "y": 0})
        self.assertEqual(len(self.backend.frames), 512)


class WriterTests(unittest.TestCase):
    def setUp(self):
        self.config = Config(backend="dry-run", startup_wait=0, queue_size=2)
        self.writer = InputWriter(self.config)
        self.writer.start()
        self.writer.register("a")

    def tearDown(self):
        self.writer.close()

    def test_disconnect_reconnect_and_shutdown(self):
        self.assertEqual(
            self.writer.submit(
                "a", {"type": "key", "key": "KEY_A", "action": "down"}
            ).result(1),
            "ok",
        )
        self.writer.disconnect("a")
        self.assertEqual(
            self.writer.submit("a", {"type": "move", "x": 1, "y": 0}).result(1),
            "offline",
        )
        self.writer.register("b")
        self.assertEqual(
            self.writer.submit("b", {"type": "move", "x": 1, "y": 0}).result(1), "ok"
        )
        self.assertFalse(self.writer.state.controller.held)
        self.writer.close()
        self.assertFalse(self.writer.thread.is_alive())
        self.assertTrue(self.writer.state.controller.backend.closed)

    def test_stale_and_overflow(self):
        self.assertEqual(
            self.writer.submit("a", {"type": "move", "x": 1, "y": 0}, age=1).result(1),
            "stale",
        )
        with self.writer.condition:
            first = self.writer.submit("a", {"type": "move", "x": 1, "y": 0})
            second = self.writer.submit("a", {"type": "move", "x": 1, "y": 0})
            self.assertEqual(
                self.writer.submit("a", {"type": "move", "x": 1, "y": 0}).result(1),
                "overflow",
            )
        self.assertEqual(first.result(1), "ok")
        self.assertEqual(second.result(1), "ok")

    def test_failed_backend_readiness(self):
        def fail():
            raise OSError("test")

        writer = InputWriter(self.config, factory=fail)
        self.assertFalse(writer.start())
        self.assertTrue(writer.failed)
        writer.close()

    def test_disconnect_discards_queued_down_before_reconnect(self):
        with self.writer.condition:
            queued = self.writer.submit(
                "a", {"type": "key", "key": "KEY_A", "action": "down"}
            )
            self.writer.disconnect("a")
        self.assertEqual(queued.result(1), "offline")
        self.writer.register("fresh")
        self.assertEqual(
            self.writer.submit("fresh", {"type": "move", "x": 1, "y": 0}).result(1),
            "ok",
        )
        self.assertFalse(self.writer.state.controller.held)

    def test_shutdown_releases_held_key(self):
        self.writer.submit(
            "a", {"type": "key", "key": "KEY_LEFTSHIFT", "action": "down"}
        ).result(1)
        self.writer.close()
        self.assertFalse(self.writer.state.controller.held)
        self.assertTrue(self.writer.state.controller.backend.closed)

    def test_failed_write_completes_in_flight_request(self):
        class FailedBackend(BoundedDryRun):
            def frame(self, device, events):
                raise OSError("simulated write failure")

        writer = InputWriter(self.config, factory=FailedBackend)
        self.assertTrue(writer.start())
        writer.register("fault")
        self.assertEqual(
            writer.submit("fault", {"type": "move", "x": 1, "y": 0}).result(1),
            "offline",
        )
        self.assertFalse(writer.ready)
        self.assertTrue(writer.failed)
        writer.close()


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.config = Config(
            database=Path(self.temp.name) / "db.sqlite3",
            backend="dry-run",
            host="127.0.0.1",
            port=8096,
            network="127.0.0.0/8",
            heartbeat_timeout=0.3,
        )
        self.store = Store(self.config.database)
        self.store.create_admin("test administrator phrase")
        self.app = create_app(self.config, self.store)
        self.client = TestClient(
            self.app, base_url=self.config.origin, client=("127.0.0.1", 50000)
        )
        self.client.__enter__()
        self.headers = {"Origin": self.config.origin}

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.temp.cleanup()

    def login(self):
        response = self.client.post(
            "/api/login",
            json={"name": "test", "password": "test administrator phrase"},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 200)
        data = self.client.get("/api/session").json()
        self.headers["X-CSRF-Token"] = data["csrf"]
        return data

    def open_ws(self):
        return self.client.websocket_connect(
            f"ws://{self.config.authority}/api/ws",
            headers={"Origin": self.config.origin},
        )

    def hello(self, ws):
        ws.send_json({"type": "hello", "csrf": self.headers["X-CSRF-Token"], "now": 0})
        return ws.receive_json()["epoch"]

    def test_health_and_static_headers(self):
        self.assertEqual(self.client.get("/health/live").status_code, 200)
        self.assertTrue(self.client.get("/health/ready").json()["ready"])
        response = self.client.get("/")
        self.assertIn("script-src 'self'", response.headers["content-security-policy"])
        self.assertEqual(response.headers["x-frame-options"], "DENY")

    def test_host_origin_network_and_body(self):
        self.assertEqual(
            self.client.get("/", headers={"Host": "evil.test"}).status_code, 403
        )
        self.assertEqual(self.client.post("/api/login", json={}).status_code, 403)
        self.assertEqual(
            self.client.post(
                "/api/login", json={}, headers={"Origin": "http://evil.test"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/login",
                content="x" * 9000,
                headers={**self.headers, "Content-Type": "application/json"},
            ).status_code,
            413,
        )
        old = self.client._transport.client
        self.client._transport.client = ("10.1.1.2", 1)
        try:
            self.assertEqual(self.client.get("/").status_code, 403)
        finally:
            self.client._transport.client = old

    def test_auth_csrf_pair_logout(self):
        self.assertEqual(self.client.get("/api/session").status_code, 401)
        self.login()
        cookie = self.client.cookies.get(COOKIE)
        self.assertTrue(cookie)
        response = self.client.post(
            "/api/pins", json={}, headers={"Origin": self.config.origin}
        )
        self.assertEqual(response.status_code, 403)
        pin = self.client.post("/api/pins", json={}, headers=self.headers).json()["pin"]
        self.assertEqual(
            self.client.post(
                "/api/pair", json={"name": "phone", "pin": pin}, headers=self.headers
            ).status_code,
            200,
        )
        data = self.client.get("/api/session").json()
        self.headers["X-CSRF-Token"] = data["csrf"]
        self.assertEqual(
            self.client.post("/api/pins", json={}, headers=self.headers).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/api/logout", json={}, headers=self.headers).status_code,
            200,
        )
        self.assertEqual(self.client.get("/api/session").status_code, 401)

    def test_auth_attempt_limit(self):
        for _ in range(5):
            self.assertEqual(
                self.client.post(
                    "/api/login",
                    json={"name": "x", "password": "bad"},
                    headers=self.headers,
                ).status_code,
                401,
            )
        self.assertEqual(
            self.client.post(
                "/api/login",
                json={"name": "x", "password": "bad"},
                headers=self.headers,
            ).status_code,
            429,
        )

    def test_ws_unauthorized_origin_and_csrf(self):
        with self.assertRaises(WebSocketDisconnect), self.open_ws():
            pass
        self.login()
        with (
            self.assertRaises(WebSocketDisconnect),
            self.client.websocket_connect(
                "/api/ws", headers={"Origin": "http://evil.test"}
            ),
        ):
            pass
        with self.open_ws() as ws:
            ws.send_json({"type": "hello", "csrf": "bad", "now": 0})
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()

    def test_heartbeat_cleanup_and_new_epoch(self):
        self.login()
        with self.open_ws() as ws:
            epoch = self.hello(ws)
            ws.send_json(command("key", epoch=epoch, key="KEY_A", action="down"))
            time.sleep(0.05)
            self.assertTrue(self.app.state.writer.state.controller.held)
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()
        time.sleep(0.03)
        self.assertFalse(self.app.state.writer.state.controller.held)
        with self.open_ws() as ws:
            self.assertNotEqual(epoch, self.hello(ws))
            self.assertFalse(self.app.state.writer.state.controller.held)

    def test_ws_revocation_immediate_cleanup(self):
        data = self.login()
        with self.open_ws() as ws:
            epoch = self.hello(ws)
            ws.send_json(command("button", epoch=epoch, button="left", action="down"))
            time.sleep(0.03)
            self.assertEqual(
                self.client.request(
                    "DELETE",
                    "/api/devices/" + data["device"],
                    json={},
                    headers=self.headers,
                ).status_code,
                200,
            )
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()
        time.sleep(0.03)
        self.assertFalse(self.app.state.writer.state.controller.held)

    def test_ws_sequence_and_stale(self):
        self.login()
        with self.open_ws() as ws:
            epoch = self.hello(ws)
            ws.send_json(command(epoch=epoch, x=1, y=0, sent_ms=0.0))
            time.sleep(0.12)
            ws.send_json(command(epoch=epoch, x=1, y=0, seq=2))
            self.assertEqual(ws.receive_json()["reason"], "stale")
            ws.send_json(command(epoch=epoch, x=1, y=0, seq=2))
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()

    def test_three_devices_immediate_conflict_and_cleanup(self):
        self.login()
        tokens = [self.client.cookies.get(COOKIE)] + [
            self.store.issue(n, "controller", 60) for n in ["b", "c"]
        ]
        with ExitStack() as stack:
            sockets = []
            for token in tokens:
                ws = stack.enter_context(
                    self.client.websocket_connect(
                        f"ws://{self.config.authority}/api/ws",
                        headers={
                            "Origin": self.config.origin,
                            "Cookie": f"{COOKIE}={token}",
                        },
                    )
                )
                ws.send_json({"type": "hello", "csrf": csrf(token), "now": 0})
                sockets.append((ws, ws.receive_json()["epoch"]))
            self.assertEqual(len(self.app.state.connections), 3)
            first, epoch = sockets[0]
            first.send_json(
                command("key", epoch=epoch, key="KEY_LEFTSHIFT", action="down")
            )
            time.sleep(0.02)
            second, other = sockets[1]
            second.send_json(command(epoch=other, x=2, y=0))
            self.assertEqual(second.receive_json()["reason"], "conflict")
            second.send_json(command("release", epoch=other, seq=2))
            time.sleep(0.01)
            self.assertTrue(self.app.state.writer.state.controller.held)
            first.send_json(command("release", epoch=epoch, seq=2))

    def test_ws_session_expiry(self):
        self.login()
        with self.open_ws() as ws:
            epoch = self.hello(ws)
            with self.store.lock, self.store.db:
                self.store.db.execute("UPDATE sessions SET expires=0")
            ws.send_json(command("heartbeat", epoch=epoch))
            # No command following the next session check is accepted.
            try:
                ws.receive_json()
            except WebSocketDisconnect:
                return
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()

    def test_ws_rate_size_and_connection_limits(self):
        self.login()
        with self.open_ws() as a, self.open_ws() as b:
            self.hello(a)
            self.hello(b)
            with self.assertRaises(WebSocketDisconnect), self.open_ws():
                pass
        with self.open_ws() as ws:
            self.hello(ws)
            ws.send_text("x" * 4097)
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()

    def test_ws_invalid_schema_and_unicode_csrf(self):
        self.login()
        with self.open_ws() as ws:
            ws.send_json({"type": "hello", "csrf": "ї" * 64, "now": 0})
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()
        with self.open_ws() as ws:
            epoch = self.hello(ws)
            ws.send_json(command("key", epoch=epoch, key="KEY_SHELL", action="tap"))
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()

    def test_ready_false_never_authorizes_websocket(self):
        self.login()
        self.app.state.writer.ready = False
        self.assertEqual(self.client.get("/health/ready").status_code, 503)
        with self.assertRaises(WebSocketDisconnect), self.open_ws():
            pass

    def test_http_rate_limit(self):
        self.login()
        statuses = [self.client.get("/api/session").status_code for _ in range(35)]
        self.assertIn(429, statuses)

    def test_websocket_rate_limit_closes_connection(self):
        self.login()
        with (
            patch("home_remote.app.Bucket", return_value=Bucket(rate=0, burst=1)),
            self.open_ws() as ws,
        ):
            epoch = self.hello(ws)
            ws.send_json(command("heartbeat", epoch=epoch))
            self.assertEqual(ws.receive_json()["type"], "heartbeat")
            ws.send_json(command("heartbeat", epoch=epoch, seq=2))
            with self.assertRaises(WebSocketDisconnect):
                ws.receive_json()


if __name__ == "__main__":
    unittest.main()
