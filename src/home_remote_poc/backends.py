"""Recording backend and lazy-loaded evdev writer. No event-device reads."""

from __future__ import annotations

from importlib import metadata
import os
import stat
import sys
from typing import Callable, Protocol

from .codes import CAPABILITIES, DEVICE_NAMES, EV_SYN, SYN_REPORT

Event = tuple[int, int, int]
Reporter = Callable[[dict], None]


class Backend(Protocol):
    def frame(self, device: str, events: list[Event]) -> None: ...
    def close(self) -> None: ...


class DryRunBackend:
    def __init__(self, report: Reporter | None = None):
        self.frames: list[tuple[str, tuple[Event, ...]]] = []
        self.closed = False
        self.report = report or (lambda record: None)

    def frame(self, device: str, events: list[Event]) -> None:
        if self.closed:
            raise RuntimeError("backend is closed")
        if device not in DEVICE_NAMES:
            raise ValueError("unknown virtual device")
        complete = tuple(events) + ((EV_SYN, SYN_REPORT, 0),)
        self.frames.append((device, complete))
        self.report({"event": "frame", "device": DEVICE_NAMES[device], "events": complete})

    def close(self) -> None:
        self.closed = True


def _write_only_class(base):
    # evdev 2.0.0 calls this optional discovery hook from UInput.__init__.
    # Override instead of probing /dev/input or copying upstream implementation.
    class WriteOnlyUInput(base):
        def _find_device(self, fd):
            return None

    return WriteOnlyUInput


class UInputBackend:
    def __init__(self, report: Reporter | None = None):
        if sys.platform != "linux":
            raise RuntimeError("uinput requires Linux; use --backend dry-run")
        if os.getuid() != 10001 or os.geteuid() != 10001:
            raise RuntimeError("real input requires UID 10001; use the documented Compose setup")
        node = os.stat("/dev/uinput")
        if not stat.S_ISCHR(node.st_mode):
            raise RuntimeError("/dev/uinput is not a character device")
        if metadata.version("evdev") != "2.0.0":
            raise RuntimeError("this write-only adapter requires evdev==2.0.0")
        from evdev import UInput, ecodes

        # Catch accidental ABI-table changes before creating either device.
        from .codes import KEYS, BUTTONS, REL_X, REL_Y, REL_WHEEL, REL_HWHEEL
        for name, value in KEYS.items():
            if getattr(ecodes, name) != value:
                raise RuntimeError("keycode ABI mismatch")
        if tuple(BUTTONS.values()) != (ecodes.BTN_LEFT, ecodes.BTN_RIGHT, ecodes.BTN_MIDDLE):
            raise RuntimeError("button ABI mismatch")
        if (REL_X, REL_Y, REL_WHEEL, REL_HWHEEL) != (
            ecodes.REL_X, ecodes.REL_Y, ecodes.REL_WHEEL, ecodes.REL_HWHEEL
        ):
            raise RuntimeError("relative-axis ABI mismatch")
        self.report = report or (lambda record: None)
        self.devices = {}
        factory = _write_only_class(UInput)
        try:
            for device, name in DEVICE_NAMES.items():
                self.devices[device] = factory(
                    events=CAPABILITIES[device], name=name, devnode="/dev/uinput",
                    phys=f"home-remote-poc/{device}", max_effects=0,
                )
        except BaseException:
            self.close()
            raise

    def frame(self, device: str, events: list[Event]) -> None:
        ui = self.devices[device]
        for event in events:
            ui.write(*event)
        ui.syn()

    def close(self) -> None:
        errors = []
        for device in list(self.devices):
            ui = self.devices.pop(device)
            try:
                ui.close()
            except Exception as exc:
                errors.append(exc)
        if errors:
            raise RuntimeError("could not close all uinput devices") from errors[0]
