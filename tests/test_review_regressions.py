"""Deterministic contention/race regressions; no real input or host changes."""

import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from home_remote.app import COOKIE, create_app
from home_remote.config import Config
from home_remote.storage import Store, csrf, secret_hash
from home_remote.writer import BoundedDryRun, InputWriter
from home_remote_poc.codes import EV_KEY, KEYS


class PinConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.now = 1000
        self.path = Path(self.temp.name) / "db.sqlite3"
        self.store = Store(self.path, clock=lambda: self.now)
        self.token = self.store.issue("existing", "controller", 600)
        self.device = self.store.session(self.token)["id"]

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    @contextmanager
    def hashing_pin(self):
        pin = self.store.new_pin()
        with self.store.lock:
            salt = self.store.db.execute("SELECT salt FROM pins").fetchone()[0]
        entered, resume = threading.Event(), threading.Event()

        def gated_hash(value, candidate_salt):
            if candidate_salt == salt:
                entered.set()
                if not resume.wait(5):
                    raise TimeoutError("test hash gate")
            return secret_hash(value, candidate_salt)

        with (
            patch("home_remote.storage.secret_hash", side_effect=gated_hash),
            ThreadPoolExecutor(max_workers=3) as executor,
        ):
            verification = executor.submit(self.store.consume_pin, pin, "paired", 60)
            try:
                self.assertTrue(entered.wait(2))
                yield executor, verification
            finally:
                resume.set()

    def test_session_settings_and_health_do_not_wait_for_pin_scrypt(self):
        with self.hashing_pin() as (executor, verification):

            def read():
                return (
                    self.store.session(self.token)["name"],
                    self.store.settings(self.device)["name"],
                    self.store.healthy(),
                )

            self.assertEqual(
                executor.submit(read).result(0.5), ("existing", "existing", True)
            )
            self.assertFalse(verification.done())
        self.assertIsNotNone(verification.result())

    def test_replacement_while_hashing_invalidates_snapshot(self):
        with self.hashing_pin() as (executor, verification):
            replacement = executor.submit(self.store.new_pin).result(1)
        self.assertIsNone(verification.result())
        self.assertIsNotNone(self.store.consume_pin(replacement, "replacement", 60))

    def test_expiry_during_hashing_does_not_issue_session(self):
        with self.hashing_pin() as (_, verification):
            self.now += 121
        self.assertIsNone(verification.result())
        self.assertEqual(len(self.store.devices()), 1)

    def test_two_store_instances_can_consume_pin_only_once(self):
        pin = self.store.new_pin()
        other = Store(self.path, clock=lambda: self.now)
        barrier = threading.Barrier(2)

        def simultaneous_hash(value, salt):
            barrier.wait(2)  # Both readers have obtained the same PIN snapshot.
            return secret_hash(value, salt)

        try:
            with (
                patch("home_remote.storage.secret_hash", side_effect=simultaneous_hash),
                ThreadPoolExecutor(max_workers=2) as executor,
            ):
                futures = [
                    executor.submit(store.consume_pin, pin, name, 60)
                    for store, name in [(self.store, "a"), (other, "b")]
                ]
                tokens = [future.result(3) for future in futures]
            self.assertEqual(sum(token is not None for token in tokens), 1)
            self.assertEqual(
                len(self.store.devices()), 2
            )  # Existing + exactly one paired.
            self.assertEqual(
                self.store.db.execute("SELECT count(*) FROM sessions").fetchone()[0], 2
            )
            self.assertEqual(
                self.store.db.execute("SELECT count(*) FROM pins").fetchone()[0], 0
            )
        finally:
            other.close()

    def test_session_failure_rolls_back_pin_claim(self):
        pin = self.store.new_pin()
        with (
            patch.object(
                self.store, "_issue_locked", side_effect=ValueError("device limit")
            ),
            self.assertRaises(ValueError),
        ):
            self.store.consume_pin(pin, "failed", 60)
        self.assertIsNotNone(self.store.consume_pin(pin, "retry", 60))
        self.assertIsNone(self.store.consume_pin(pin, "replay", 60))


class GatedBackend(BoundedDryRun):
    def __init__(self, match):
        super().__init__()
        self.match = match
        self.entered, self.resume = threading.Event(), threading.Event()
        self.blocked = False
        self.threads = set()

    def frame(self, device, events):
        self.threads.add(threading.get_ident())
        if not self.blocked and self.match(device, events):
            self.blocked = True
            self.entered.set()
            if not self.resume.wait(5):
                raise TimeoutError("test device gate")
        super().frame(device, events)

    def close(self):
        self.threads.add(threading.get_ident())
        super().close()


def down(key):
    return {"type": "key", "key": key, "action": "down"}


def key_events(backend):
    return [
        event for _, frame in backend.frames for event in frame if event[0] == EV_KEY
    ]


class WriterConcurrencyTests(unittest.TestCase):
    @contextmanager
    def running_writer(self, match):
        backend = GatedBackend(match)
        writer = InputWriter(
            Config(backend="dry-run", startup_wait=0, queue_size=8),
            factory=lambda: backend,
        )
        self.assertTrue(writer.start())
        writer.register("a")
        try:
            yield writer, backend
        finally:
            backend.resume.set()
            writer.close()
        self.assertEqual(backend.threads, {writer.thread.ident})
        self.assertFalse(writer.thread.is_alive())

    def test_blocked_down_keeps_metadata_responsive_and_releases_before_next_client(
        self,
    ):
        with self.running_writer(
            lambda _, events: events == [(EV_KEY, KEYS["KEY_A"], 1)]
        ) as (writer, backend):
            in_flight = writer.submit("a", down("KEY_A"))
            self.assertTrue(backend.entered.wait(1))

            def metadata():
                queued = writer.submit("a", down("KEY_C"))
                writer.disconnect("a")
                writer.register("b")
                return queued, writer.submit("b", down("KEY_B"))

            with ThreadPoolExecutor(max_workers=1) as executor:
                try:
                    queued, next_client = executor.submit(metadata).result(0.5)
                    self.assertFalse(in_flight.done())
                finally:
                    backend.resume.set()
            self.assertEqual(in_flight.result(1), "offline")
            self.assertEqual(queued.result(1), "offline")
            self.assertEqual(next_client.result(1), "ok")
            self.assertEqual(
                key_events(backend),
                [
                    (EV_KEY, KEYS["KEY_A"], 1),
                    (EV_KEY, KEYS["KEY_A"], 0),
                    (EV_KEY, KEYS["KEY_B"], 1),
                ],
            )

    def test_blocked_cleanup_does_not_hold_queue_condition(self):
        with self.running_writer(
            lambda _, events: events == [(EV_KEY, KEYS["KEY_A"], 0)]
        ) as (writer, backend):
            self.assertEqual(writer.submit("a", down("KEY_A")).result(1), "ok")
            writer.disconnect("a")
            self.assertTrue(backend.entered.wait(1))
            with ThreadPoolExecutor(max_workers=1) as executor:

                def submit_next():
                    writer.register("b")
                    return writer.submit("b", down("KEY_B"))

                try:
                    next_client = executor.submit(submit_next).result(0.5)
                finally:
                    backend.resume.set()
            self.assertEqual(next_client.result(1), "ok")
            self.assertEqual(
                key_events(backend)[:3],
                [
                    (EV_KEY, KEYS["KEY_A"], 1),
                    (EV_KEY, KEYS["KEY_A"], 0),
                    (EV_KEY, KEYS["KEY_B"], 1),
                ],
            )

    def test_disconnect_between_dequeue_and_apply_is_compensated(self):
        with self.running_writer(lambda *_: False) as (writer, backend):
            entered, resume = threading.Event(), threading.Event()
            original = writer.state.apply

            def gated_apply(*args):
                entered.set()
                if not resume.wait(5):
                    raise TimeoutError("test apply gate")
                return original(*args)

            with (
                patch.object(writer.state, "apply", side_effect=gated_apply),
                ThreadPoolExecutor(max_workers=1) as executor,
            ):
                in_flight = writer.submit("a", down("KEY_A"))
                try:
                    self.assertTrue(entered.wait(1))
                    executor.submit(writer.disconnect, "a").result(0.5)
                finally:
                    resume.set()
                self.assertEqual(in_flight.result(1), "offline")
            self.assertFalse(writer.state.controller.held)
            self.assertEqual(
                key_events(backend),
                [(EV_KEY, KEYS["KEY_A"], 1), (EV_KEY, KEYS["KEY_A"], 0)],
            )

    def test_shutdown_during_write_releases_in_flight_down(self):
        with self.running_writer(
            lambda _, events: events == [(EV_KEY, KEYS["KEY_A"], 1)]
        ) as (writer, backend):
            in_flight = writer.submit("a", down("KEY_A"))
            self.assertTrue(backend.entered.wait(1))
            with ThreadPoolExecutor(max_workers=2) as executor:
                closing = executor.submit(writer.close)

                def observe_shutdown():
                    with writer.condition:
                        return writer.condition.wait_for(
                            lambda: writer.stopping, timeout=0.5
                        )

                try:
                    self.assertTrue(executor.submit(observe_shutdown).result(0.75))
                finally:
                    backend.resume.set()
                closing.result(1)
            self.assertEqual(in_flight.result(1), "offline")
            self.assertFalse(writer.state.controller.held)
            self.assertTrue(backend.closed)


class EventLoopRegressionTests(unittest.TestCase):
    def test_health_and_heartbeat_timeout_progress_during_blocked_input(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Config(
                database=Path(directory) / "db.sqlite3",
                backend="dry-run",
                host="127.0.0.1",
                network="127.0.0.0/8",
                heartbeat_timeout=0.2,
            )
            store = Store(config.database)
            token = store.issue("phone", "controller", 60)
            backend = GatedBackend(
                lambda _, events: events == [(EV_KEY, KEYS["KEY_A"], 1)]
            )
            writer = InputWriter(config, factory=lambda: backend)
            app = create_app(config, store, writer)
            with (
                TestClient(
                    app, base_url=config.origin, client=("127.0.0.1", 1)
                ) as client,
                client.websocket_connect(
                    f"ws://{config.authority}/api/ws",
                    headers={"Origin": config.origin, "Cookie": f"{COOKIE}={token}"},
                ) as ws,
            ):
                ws.send_json({"type": "hello", "csrf": csrf(token), "now": 0})
                epoch = ws.receive_json()["epoch"]
                ws.send_json(
                    {
                        "v": 1,
                        "epoch": epoch,
                        "seq": 1,
                        "sent_ms": 0.0,
                        **down("KEY_A"),
                    }
                )
                with ThreadPoolExecutor(max_workers=2) as executor:
                    try:
                        self.assertTrue(backend.entered.wait(1))
                        self.assertEqual(
                            executor.submit(client.get, "/health/ready")
                            .result(0.5)
                            .status_code,
                            200,
                        )
                        with self.assertRaises(WebSocketDisconnect):
                            executor.submit(ws.receive_json).result(0.75)
                        with writer.condition:
                            self.assertFalse(writer.active)
                            self.assertTrue(writer.cleanup)
                    finally:
                        backend.resume.set()
            self.assertFalse(writer.state.controller.held)
            self.assertTrue(backend.closed)


if __name__ == "__main__":
    unittest.main()
