"""Explicit one-shot CLI. Default invocation only prints help."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
from importlib.metadata import PackageNotFoundError
import json
import math
import os
from pathlib import Path
import platform
import signal
import stat
import sys
import time

from .backends import DryRunBackend, UInputBackend
from .codes import BUTTONS, DEVICE_NAMES, KEYS, MEDIA, MODIFIERS
from .controller import Controller, bounded_int


class Interrupted(BaseException):
    def __init__(self, signum: int):
        self.signum = signum


def report(record: dict) -> None:
    print(json.dumps(record, ensure_ascii=True), flush=True)


@contextmanager
def signal_handlers():
    saved = {}

    def interrupt(signum, frame):
        raise Interrupted(signum)

    try:
        for sig in (signal.SIGINT, signal.SIGTERM):
            saved[sig] = signal.signal(sig, interrupt)
        yield
    finally:
        for sig, previous in saved.items():
            signal.signal(sig, previous)


@contextmanager
def cleanup_signals():
    # Do not interrupt a release halfway with a second Ctrl+C/TERM. KILL still works.
    saved = {sig: signal.signal(sig, signal.SIG_IGN) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        yield
    finally:
        for sig, previous in saved.items():
            signal.signal(sig, previous)


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description="Home Remote uinput PoC: explicit local tests only")
    result.add_argument("--backend", choices=("dry-run", "uinput"), default="dry-run")
    result.add_argument("--execute", action="store_true", help="required opt-in for real input/device creation")
    result.add_argument("--settle-seconds", type=float, default=1.0, help="device hotplug wait before action (0..5)")
    result.add_argument("--linger-seconds", type=float, default=0.25, help="wait after release before destroy (0..5)")
    commands = result.add_subparsers(dest="command")
    commands.add_parser("info", help="read-only process and device metadata; no evdev import")
    commands.add_parser("list-keys", help="print the physical key allowlist; no devices")
    move = commands.add_parser("move")
    move.add_argument("--dx", type=int, default=0)
    move.add_argument("--dy", type=int, default=0)
    click = commands.add_parser("click")
    click.add_argument("button", choices=BUTTONS)
    scroll = commands.add_parser("scroll", help="signed wheel detents, not pixels")
    scroll.add_argument("--x", type=int, default=0)
    scroll.add_argument("--y", type=int, default=0)
    key = commands.add_parser("key", help="one physical key, no Unicode text")
    key.add_argument("code", choices=KEYS)
    chord = commands.add_parser("chord", help="modifiers then one main key, 2..4 keys")
    chord.add_argument("codes", nargs="+", choices=KEYS)
    media = commands.add_parser("media")
    media.add_argument("action", choices=MEDIA)
    devices = commands.add_parser("devices", help="keep virtual devices alive without emitting input")
    devices.add_argument("--seconds", type=float, default=10)
    for name in ("hold", "release-check", "crash-test"):
        command = commands.add_parser(name)
        command.add_argument("--keys", nargs="*", choices=KEYS, default=["KEY_LEFTSHIFT"])
        command.add_argument("--buttons", nargs="*", choices=BUTTONS, default=["left"])
        command.add_argument("--seconds", type=float, default=2)
        if name == "crash-test":
            command.add_argument("--mode", choices=("exit", "term", "kill"), required=True,
                                 help="exit=abrupt _exit(99), term=handled SIGTERM, kill=Linux SIGKILL")
    return result


def validate(args, arg_parser) -> None:
    for name in ("settle_seconds", "linger_seconds", "seconds"):
        if hasattr(args, name):
            value = getattr(args, name)
            maximum = 30 if name == "seconds" else 5
            if not math.isfinite(value) or not 0 <= value <= maximum:
                arg_parser.error(f"{name} must be finite and in [0, {maximum}]")
    if args.command == "move":
        try:
            bounded_int(args.dx, 1000)
            bounded_int(args.dy, 1000)
        except ValueError as exc:
            arg_parser.error(str(exc))
    if args.command == "scroll":
        try:
            bounded_int(args.x, 10)
            bounded_int(args.y, 10)
        except ValueError as exc:
            arg_parser.error(str(exc))
    if args.command == "chord":
        codes = [KEYS[name] for name in args.codes]
        if not 2 <= len(codes) <= 4 or len(set(codes)) != len(codes):
            arg_parser.error("chord requires 2..4 distinct keys")
        if any(code not in MODIFIERS for code in codes[:-1]) or codes[-1] in MODIFIERS:
            arg_parser.error("chord is modifiers followed by one non-modifier")
    if args.command in ("hold", "release-check", "crash-test"):
        if not args.keys and not args.buttons:
            arg_parser.error("choose at least one held key/button")
        if len(set(args.keys)) != len(args.keys) or len(set(args.buttons)) != len(args.buttons):
            arg_parser.error("duplicate held keys/buttons")
    if args.command == "crash-test" and args.mode == "kill" and sys.platform != "linux":
        arg_parser.error("SIGKILL test requires Linux; use --mode exit for a portable abrupt-exit simulation")
    if args.backend == "uinput" and args.command not in ("info", "list-keys"):
        if not args.execute:
            arg_parser.error("real input/device creation requires --backend uinput --execute")
        if args.settle_seconds < 0.5 or args.linger_seconds < 0.1:
            arg_parser.error("real input requires settle >= 0.5 s and linger >= 0.1 s")


def info() -> dict:
    node = None
    try:
        data = os.stat("/dev/uinput")
        node = {"character_device": stat.S_ISCHR(data.st_mode), "mode": oct(stat.S_IMODE(data.st_mode)),
                "uid": data.st_uid, "gid": data.st_gid, "dac_readable": os.access("/dev/uinput", os.R_OK),
                "dac_writable": os.access("/dev/uinput", os.W_OK)}
    except FileNotFoundError:
        pass
    process_security = {}
    status = Path("/proc/self/status")
    if status.is_file():
        for line in status.read_text().splitlines():
            if line.startswith(("CapEff:", "CapBnd:", "NoNewPrivs:", "Uid:", "Gid:", "Groups:")):
                key, value = line.split(":", 1)
                process_security[key] = value.strip()
    return {"event": "info", "platform": platform.system(), "python": platform.python_version(),
            "uid": os.getuid() if hasattr(os, "getuid") else None,
            "euid": os.geteuid() if hasattr(os, "geteuid") else None,
            "gid": os.getgid() if hasattr(os, "getgid") else None,
            "groups": os.getgroups() if hasattr(os, "getgroups") else [],
            "uinput": node, "process_security": process_security,
            "display_environment_present": bool(os.environ.get("DISPLAY") or os.environ.get("XAUTHORITY")),
            "physical_event_nodes_visible": bool(list(Path("/dev/input").glob("event*"))),
            "note": "stat/access only; no device opened; DAC does not prove cgroup/LSM permission"}


def perform(control: Controller, args) -> None:
    if args.command == "move":
        control.move(args.dx, args.dy)
    elif args.command == "click":
        control.tap("mouse", BUTTONS[args.button])
    elif args.command == "scroll":
        control.scroll(args.x, args.y)
    elif args.command == "key":
        control.tap("keyboard", KEYS[args.code])
    elif args.command == "chord":
        control.chord([KEYS[name] for name in args.codes])
    elif args.command == "media":
        control.tap("keyboard", MEDIA[args.action])
    elif args.command == "devices":
        time.sleep(args.seconds)
    else:
        with control.holding([KEYS[name] for name in args.keys], [BUTTONS[name] for name in args.buttons]):
            report({"event": "holding", "count": len(control.held), "pid": os.getpid()})
            time.sleep(args.seconds)
            if args.command == "crash-test":
                report({"event": "crash_trigger", "mode": args.mode})
                if args.mode == "exit":
                    os._exit(99)  # Intentionally bypass finally; explicit administrator experiment.
                if args.mode == "kill":
                    os.kill(os.getpid(), signal.SIGKILL)
                else:
                    signal.raise_signal(signal.SIGTERM)
            if args.command == "release-check":
                control.release_all()
                control.release_all()  # Idempotence: no second key/button transitions.
                if control.held:
                    raise RuntimeError("held state is not empty")


def main(argv: list[str] | None = None) -> int:
    arg_parser = parser()
    args = arg_parser.parse_args(argv)
    if args.command is None:
        arg_parser.print_help()
        return 0
    validate(args, arg_parser)  # Everything validated before opening any backend.
    if args.command == "info":
        report(info())
        return 0
    if args.command == "list-keys":
        report({"event": "allowlist", "keys": sorted(KEYS), "media": sorted(MEDIA)})
        return 0
    try:
        with signal_handlers():
            backend = DryRunBackend(report) if args.backend == "dry-run" else UInputBackend(report)
            control = Controller(backend)
            try:
                report({"event": "ready", "backend": args.backend, "devices": list(DEVICE_NAMES.values()),
                        "virtual_devices_created": args.backend == "uinput"})
                time.sleep(args.settle_seconds)
                perform(control, args)
                control.release_all()
                report({"event": "released", "held_count": len(control.held),
                        "note": "process state only; verify desktop behaviour on host"})
            finally:
                with cleanup_signals():
                    try:
                        control.release_all()
                        # Also allow release delivery on SIGTERM/exception, not only success.
                        time.sleep(args.linger_seconds)
                    finally:
                        control.close()
                report({"event": "closed", "backend": args.backend})
        return 0
    except Interrupted as exc:
        report({"event": "interrupted", "signal": exc.signum})
        return 128 + exc.signum
    except (OSError, RuntimeError, ValueError, ImportError, PackageNotFoundError) as exc:
        report({"event": "error", "kind": type(exc).__name__, "message": str(exc)})
        return 1
