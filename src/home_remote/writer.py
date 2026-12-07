"""One persistent writer thread and a bounded queue with disconnect barriers."""

import threading
import time
from collections import deque
from concurrent.futures import Future

from home_remote_poc.backends import DryRunBackend, UInputBackend
from home_remote_poc.codes import BUTTONS, KEYS
from home_remote_poc.controller import Controller


class BoundedDryRun(DryRunBackend):
    def __init__(self):
        super().__init__()
        self.frames = deque(maxlen=512)


class InputState:
    def __init__(self, backend):
        self.controller = Controller(backend)
        self.owners = {}

    def release(self, connection):
        for pair, owner in reversed(tuple(self.owners.items())):
            if owner == connection:
                self.controller.up(*pair)
                del self.owners[pair]

    def apply(self, connection, cmd):
        kind = cmd["type"]
        if kind == "release":
            self.release(connection)
            return "ok"
        # Reject immediately at the writer; never wait for another client's hold.
        if any(owner != connection for owner in self.owners.values()):
            return "conflict"
        if kind in {"move", "scroll"}:
            getattr(self.controller, kind)(cmd["x"], cmd["y"])
        elif kind in {"button", "key"}:
            pair = (
                ("mouse", BUTTONS[cmd["button"]])
                if kind == "button"
                else ("keyboard", KEYS[cmd["key"]])
            )
            action = cmd["action"]
            if action == "down":
                if pair not in self.owners:
                    self.owners[pair] = connection
                    self.controller.down(*pair)
            elif action == "up":
                if self.owners.get(pair) == connection:
                    self.controller.up(*pair)
                    del self.owners[pair]
            elif pair in self.owners:
                return "conflict"
            else:
                self.controller.tap(*pair)
        elif kind == "chord":
            codes = [KEYS[k] for k in cmd["keys"]]
            if codes[-1] not in codes[:-1] and ("keyboard", codes[-1]) in self.owners:
                return "conflict"
            # Unlike the PoC chord, layout switching may contain only modifiers.
            with self.controller.holding(codes, []):
                pass
        return "ok"


class InputWriter:
    def __init__(self, config, factory=None, clock=time.monotonic):
        self.config, self.clock = config, clock
        self.factory = factory or (
            BoundedDryRun if config.backend == "dry-run" else UInputBackend
        )
        self.condition = threading.Condition()
        self.queue = deque()
        self.active = set()
        self.cleanup = set()
        self.stopping = False
        self.ready = False
        self.failed = False
        self.started = threading.Event()
        self.state = None
        self.thread = threading.Thread(
            target=self._run, name="input-writer", daemon=True
        )

    def start(self):
        self.thread.start()
        if not self.started.wait(10):
            self.failed = True
        return self.ready

    def register(self, connection):
        with self.condition:
            self.active.add(connection)

    def disconnect(self, connection):
        with self.condition:
            self.active.discard(connection)
            self.cleanup.add(connection)
            self.condition.notify()

    def submit(self, connection, command, age=0):
        future = Future()
        result = None
        with self.condition:
            if not self.ready or connection not in self.active:
                result = "offline"
            elif command["type"] in {"move", "scroll"} and age > 0.1:
                result = "stale"
            elif len(self.queue) >= self.config.queue_size:
                result = "overflow"
            else:
                self.queue.append((connection, command, self.clock(), future))
                self.condition.notify()
        if result is not None:
            future.set_result(result)
        return future

    def _run(self):
        in_flight = None
        try:
            self.state = InputState(self.factory())
            if self.config.backend == "uinput":
                time.sleep(
                    self.config.startup_wait
                )  # Once, during device registration only.
            with self.condition:
                self.ready = not self.stopping and not self.failed
            self.started.set()
            while True:
                with self.condition:
                    self.condition.wait_for(
                        lambda: self.cleanup or self.queue or self.stopping
                    )
                    if self.stopping:
                        break
                    cleanup = tuple(self.cleanup)
                    self.cleanup.clear()
                    if not cleanup:
                        connection, command, queued_at, future = self.queue.popleft()
                        active = connection in self.active
                # Only this thread touches physical state. No device I/O or Future
                # callbacks may run under the queue/connection metadata condition.
                if cleanup:
                    for connection in cleanup:
                        self.state.release(connection)
                    continue
                in_flight = future
                if not future.set_running_or_notify_cancel():
                    in_flight = None
                    continue
                result = "offline"
                if active:
                    if (
                        command["type"] in {"move", "scroll"}
                        and self.clock() - queued_at > 0.1
                    ):
                        result = "stale"
                    else:
                        result = self.state.apply(connection, command)
                with self.condition:
                    invalidated = connection not in self.active or self.stopping
                if invalidated:
                    # Disconnect can race with the ONE already selected command.
                    # Finish that write, then compensate before completing it or
                    # executing another command. Queued commands remain invalid.
                    self.state.release(connection)
                    result = "offline"
                future.set_result(result)
                in_flight = None
        except Exception:  # noqa: BLE001 -- backend boundary must fail closed on any write error.
            self.failed = True
        finally:
            self.ready = False
            self.started.set()
            if self.state:
                try:
                    self.state.controller.close()
                except Exception:  # noqa: BLE001 -- still complete pending requests if release fails.
                    self.failed = True
            with self.condition:
                pending = [item[3] for item in self.queue]
                self.queue.clear()
                self.active.clear()
                self.cleanup.clear()
            if in_flight is not None:
                pending.append(in_flight)
            for future in pending:
                if (
                    future is not in_flight
                    and not future.set_running_or_notify_cancel()
                ):
                    continue
                if not future.done():
                    future.set_result("offline")

    def close(self):
        with self.condition:
            self.ready = False
            self.stopping = True
            self.condition.notify()
        self.thread.join(5)
        if self.thread.is_alive():
            self.failed = True
