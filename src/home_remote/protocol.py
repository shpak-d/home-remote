"""Closed JSON vocabulary; values are physical Linux key names, never text."""

import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, model_validator

from home_remote_poc.codes import KEYS, MODIFIERS


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Settings(Strict):
    sensitivity: float = Field(default=1.3, ge=0.2, le=4)
    scroll_speed: float = Field(default=1.0, ge=0.2, le=4)
    invert_scroll: bool = False
    acceleration: bool = False
    long_press: bool = True
    tap_click: bool = True
    two_finger_tap: bool = True
    frequency: Literal[30, 60] = 60
    layout: Literal["uk", "en"] = "uk"
    layout_chord: Literal["alt-shift", "ctrl-shift", "super-space"] = "alt-shift"


class Name(Strict):
    name: str = Field(min_length=1, max_length=40, pattern=r"^[^\x00-\x1f\x7f]+$")


class Login(Name):
    password: str = Field(min_length=1, max_length=256)


class Pair(Name):
    pin: str = Field(pattern=r"^[0-9]{8}$", max_length=8)


class TvCommand(Strict):
    command: Literal[
        "power_on", "power_off", "power_toggle", "volume_up", "volume_down"
    ]


class Envelope(Strict):
    v: Literal[1]
    epoch: str = Field(min_length=16, max_length=64)
    seq: int = Field(ge=1, le=2**53 - 1)
    sent_ms: float = Field(ge=0, le=1e15, allow_inf_nan=False)

    @model_validator(mode="before")
    @classmethod
    def integer_version(cls, data):
        if not isinstance(data, dict) or type(data.get("v")) is not int:
            raise ValueError("integer version required")
        return data


class Move(Envelope):
    type: Literal["move"]
    x: int = Field(ge=-1000, le=1000)
    y: int = Field(ge=-1000, le=1000)


class Scroll(Envelope):
    type: Literal["scroll"]
    x: int = Field(ge=-10, le=10)
    y: int = Field(ge=-10, le=10)


class Button(Envelope):
    type: Literal["button"]
    action: Literal["down", "up", "tap"]
    button: Literal["left", "middle", "right"]


class Key(Envelope):
    type: Literal["key"]
    action: Literal["down", "up", "tap"]
    key: str = Field(max_length=24)

    @model_validator(mode="after")
    def allowed(self):
        if self.key not in KEYS:
            raise ValueError("key not allowed")
        return self


class Chord(Envelope):
    type: Literal["chord"]
    keys: list[str] = Field(min_length=2, max_length=4)

    @model_validator(mode="after")
    def allowed(self):
        if (
            len(set(self.keys)) != len(self.keys)
            or any(k not in KEYS for k in self.keys)
            or any(KEYS[k] not in MODIFIERS for k in self.keys[:-1])
        ):
            raise ValueError("invalid chord")
        return self


class Control(Envelope):
    type: Literal["heartbeat", "release"]


COMMAND = TypeAdapter(
    Annotated[
        Move | Scroll | Button | Key | Chord | Control, Field(discriminator="type")
    ]
)


def decode(raw: str):
    # Reject duplicate JSON keys and non-standard NaN/Infinity, not just extra fields.
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result

    try:
        value = json.loads(
            raw,
            object_pairs_hook=pairs,
            parse_constant=lambda _: (_ for _ in ()).throw(ValueError("non-finite")),
        )
    except RecursionError:
        raise ValueError("JSON nesting") from None
    pending = [(value, 0)]
    while pending:
        item, depth = pending.pop()
        if depth > 8:
            raise ValueError("JSON nesting")
        if isinstance(item, dict):
            pending.extend((child, depth + 1) for child in item.values())
        elif isinstance(item, list):
            pending.extend((child, depth + 1) for child in item)
    return value
