"""Optional Linux USB IR transport. No input writer, DB or authentication locks.

One executor owns the persistent tty; one admitted operation, no command backlog.
Nothing opens a device before an authenticated status/command request.
"""

import asyncio
import errno
import os
import select
import stat
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from types import MappingProxyType

COMMANDS = MappingProxyType(
    {
        "power_on": (b"1", "OK: POWER ON"),
        "power_off": (b"0", "OK: POWER OFF"),
        "power_toggle": (b"p", "OK: POWER TOGGLE"),
        "volume_up": (b"+", "OK: VOLUME UP"),
        "volume_down": (b"-", "OK: VOLUME DOWN"),
    }
)
IO_TIMEOUT = 1.0
MAX_ACK = 128


class IrError(Exception):
    def __init__(self, code, status=503):
        super().__init__(code)
        self.code, self.status = code, status


class LinuxSerial:
    """Nonblocking 115200 8N1, no software/hardware flow control or DTR toggles."""

    def __init__(self, path):
        if sys.platform != "linux":
            raise IrError("unsupported_platform")
        import fcntl
        import termios

        self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | os.O_CLOEXEC)
        self.path, self.termios = path, termios
        try:
            if not stat.S_ISCHR(os.fstat(self.fd).st_mode):
                raise IrError("invalid_device")
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.ioctl(self.fd, termios.TIOCEXCL)
            attrs = self.tty_call(termios.tcgetattr)
            attrs[:6] = [
                0,
                0,
                termios.CS8 | termios.CREAD | termios.CLOCAL,
                0,
                termios.B115200,
                termios.B115200,
            ]
            attrs[6][termios.VMIN] = 0
            attrs[6][termios.VTIME] = 0
            self.tty_call(termios.tcsetattr, termios.TCSANOW, attrs)
        except BaseException:
            with suppress(OSError):
                self.close()
            raise

    def tty_call(self, function, *args):
        try:
            return function(self.fd, *args)
        except self.termios.error:
            # termios.error is not an OSError on CPython.
            raise IrError("device_unavailable") from None

    def check(self):
        current, opened = os.stat(self.path), os.fstat(self.fd)
        if (current.st_dev, current.st_ino, current.st_rdev) != (
            opened.st_dev,
            opened.st_ino,
            opened.st_rdev,
        ):
            raise OSError(errno.ENODEV, "device changed")
        poll = select.poll()
        poll.register(self.fd, select.POLLIN)
        if any(
            mask & (select.POLLHUP | select.POLLERR | select.POLLNVAL)
            for _, mask in poll.poll(0)
        ):
            raise OSError(errno.ENODEV, "device disconnected")

    def exchange(self, payload, expected):
        # Discard old input before each write; never retry a command after write.
        self.tty_call(self.termios.tcflush, self.termios.TCIFLUSH)
        deadline = time.monotonic() + IO_TIMEOUT

        def wait(read=False):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise IrError("ack_timeout", 504)
            readable, writable, _ = select.select(
                [self.fd] if read else [], [] if read else [self.fd], [], remaining
            )
            if not (readable if read else writable):
                raise IrError("ack_timeout", 504)

        wait()
        if os.write(self.fd, payload) != 1:
            raise IrError("write_failed")
        received = bytearray()
        while len(received) < MAX_ACK:
            wait(read=True)
            try:
                chunk = os.read(self.fd, 1)
            except BlockingIOError:
                continue
            if not chunk:
                raise OSError(errno.ENODEV, "device disconnected")
            received.extend(chunk)
            if chunk == b"\n":
                if bytes(received) in (
                    expected.encode("ascii") + b"\n",
                    expected.encode("ascii") + b"\r\n",
                ):
                    return expected
                raise IrError("unexpected_ack")
        raise IrError("unexpected_ack")

    def close(self):
        os.close(self.fd)


class UsbIr:
    def __init__(self, config, factory=LinuxSerial):
        self.enabled, self.path = config.usb_ir_enabled, config.usb_ir_device
        self.factory, self.port = factory, None
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="usb-ir")
        self.gate = threading.Lock()
        self.busy, self.closed = False, False
        self.available, self.error = False, None

    def snapshot(self):
        with self.gate:
            return {
                "enabled": self.enabled,
                "available": self.available,
                "busy": self.busy,
                "error": self.error,
                "tv_state": "unknown",
            }

    def drop(self):
        if self.port is not None:
            with suppress(OSError):
                self.port.close()
            self.port = None

    def operate(self, command):
        try:
            if self.port is None:
                self.port = self.factory(self.path)
            self.port.check()
            result = None
            if command is not None:
                payload, expected = COMMANDS[command]
                ack = self.port.exchange(payload, expected)
                result = {
                    "command": command,
                    "transmitted": True,
                    "ack": ack,
                    "tv_state": "unknown",
                }
            with self.gate:
                self.available, self.error = True, None
            return result
        except (OSError, IrError) as exc:
            self.drop()
            if isinstance(exc, IrError):
                error = exc
            else:
                code = {
                    errno.EACCES: "permission_denied",
                    errno.EPERM: "permission_denied",
                    errno.EBUSY: "device_busy",
                    errno.EAGAIN: "device_busy",
                }.get(exc.errno, "device_unavailable")
                error = IrError(code)
            with self.gate:
                self.available, self.error = False, error.code
            raise error from None
        finally:
            with self.gate:
                self.busy = False

    async def run(self, command=None):
        if command is not None and (
            type(command) is not str or command not in COMMANDS
        ):
            raise IrError("invalid_command", 400)
        with self.gate:
            if not self.enabled:
                raise IrError("disabled")
            if self.closed:
                raise IrError("device_unavailable")
            if self.busy:
                raise IrError("busy", 409)
            self.busy = True
            future = self.executor.submit(self.operate, command)
        # Cancellation/disconnect never releases the slot or resends the byte.
        return await asyncio.shield(asyncio.wrap_future(future))

    async def status(self):
        if self.enabled:
            try:
                await self.run()
            except IrError:
                pass
        return self.snapshot()

    async def close(self):
        with self.gate:
            if self.closed:
                return
            self.closed = True
        await asyncio.wrap_future(self.executor.submit(self.drop))
        await asyncio.to_thread(self.executor.shutdown, True)
        with self.gate:
            self.available = False
