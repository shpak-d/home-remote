"""One-process held-state tracking with best-effort release and fail-closed exit."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from .backends import Backend
from .codes import CAPABILITIES, EV_KEY, EV_REL, MODIFIERS, REL_X, REL_Y, REL_WHEEL, REL_HWHEEL


def bounded_int(value: int, limit: int) -> int:
    if type(value) is not int or not -limit <= value <= limit:
        raise ValueError(f"expected integer in [-{limit}, {limit}]")
    return value


class Controller:
    def __init__(self, backend: Backend):
        self.backend = backend
        self._held: dict[tuple[str, int], None] = {}
        self._closed = False

    @property
    def held(self) -> tuple[tuple[str, int], ...]:
        return tuple(self._held)

    def _check_key(self, device: str, code: int) -> None:
        if self._closed:
            raise RuntimeError("controller is closed")
        if type(code) is not int or code not in CAPABILITIES.get(device, {}).get(EV_KEY, ()):
            raise ValueError("key/button is outside the allowlist")

    def down(self, device: str, code: int) -> None:
        self._check_key(device, code)
        key = (device, code)
        if key in self._held:
            return
        # Record before write: a backend may fail after partially applying a frame.
        self._held[key] = None
        self.backend.frame(device, [(EV_KEY, code, 1)])

    def up(self, device: str, code: int) -> None:
        self._check_key(device, code)
        key = (device, code)
        if key not in self._held:
            return
        self.backend.frame(device, [(EV_KEY, code, 0)])
        del self._held[key]

    def tap(self, device: str, code: int) -> None:
        self._check_key(device, code)
        if (device, code) in self._held:
            raise ValueError("cannot tap an already held key/button")
        try:
            self.down(device, code)
        finally:
            self.up(device, code)

    def move(self, dx: int, dy: int) -> None:
        if self._closed:
            raise RuntimeError("controller is closed")
        bounded_int(dx, 1000)
        bounded_int(dy, 1000)
        self.backend.frame("mouse", [(EV_REL, REL_X, dx), (EV_REL, REL_Y, dy)])

    def scroll(self, x: int, y: int) -> None:
        if self._closed:
            raise RuntimeError("controller is closed")
        bounded_int(x, 10)
        bounded_int(y, 10)
        self.backend.frame("mouse", [(EV_REL, REL_HWHEEL, x), (EV_REL, REL_WHEEL, y)])

    def chord(self, codes: list[int]) -> None:
        if not 2 <= len(codes) <= 4 or len(set(codes)) != len(codes):
            raise ValueError("chord requires 2..4 distinct keys")
        for code in codes:
            self._check_key("keyboard", code)
        if any(code not in MODIFIERS for code in codes[:-1]) or codes[-1] in MODIFIERS:
            raise ValueError("chord is modifiers followed by one non-modifier")
        if ("keyboard", codes[-1]) in self._held:
            raise ValueError("chord main key is already held")
        added = []
        try:
            for code in codes:
                if ("keyboard", code) not in self._held:
                    added.append(code)
                    self.down("keyboard", code)
        finally:
            errors = []
            for code in reversed(added):
                try:
                    self.up("keyboard", code)
                except Exception as exc:
                    errors.append(exc)
            if errors:
                raise RuntimeError("chord release failed") from errors[0]

    def release_all(self) -> None:
        errors = []
        for device, code in reversed(self.held):
            try:
                self.up(device, code)
            except Exception as exc:
                errors.append(exc)
        if errors:
            raise RuntimeError("release failed; closing devices is required") from errors[0]

    def close(self) -> None:
        if self._closed:
            return
        try:
            self.release_all()
        finally:
            self._closed = True
            self.backend.close()

    def __enter__(self) -> Controller:
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()

    @contextmanager
    def holding(self, keys: list[int], buttons: list[int]) -> Iterator[None]:
        pairs = [("keyboard", code) for code in keys] + [("mouse", code) for code in buttons]
        for device, code in pairs:
            self._check_key(device, code)
        if len(set(pairs)) != len(pairs):
            raise ValueError("duplicate held keys/buttons")
        before = set(self.held)
        try:
            for device, code in pairs:
                self.down(device, code)
            yield
        finally:
            errors = []
            for device, code in reversed(self.held):
                if (device, code) not in before:
                    try:
                        self.up(device, code)
                    except Exception as exc:
                        errors.append(exc)
            if errors:
                raise RuntimeError("hold release failed") from errors[0]
