import ipaddress
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    database: Path = Path("/data/home-remote.sqlite3")
    backend: str = "uinput"
    host: str = "192.168.0.156"
    port: int = 8096
    network: str = "192.168.0.0/24"
    heartbeat_timeout: float = 3.0
    startup_wait: float = 1.0
    session_seconds: int = 30 * 86400
    max_connections: int = 8
    queue_size: int = 64
    usb_ir_enabled: bool = False
    usb_ir_device: str = "/dev/home-remote-ir"

    def __post_init__(self):
        ipaddress.IPv4Address(self.host)
        ipaddress.IPv4Network(self.network)
        if self.backend not in {"uinput", "dry-run"} or not 1024 <= self.port <= 65535:
            raise ValueError("invalid configuration")
        if not self.usb_ir_device.startswith("/dev/") or "\x00" in self.usb_ir_device:
            raise ValueError("invalid USB IR device path")

    @property
    def authority(self):
        return f"{self.host}:{self.port}"

    @property
    def origin(self):
        return f"http://{self.authority}"

    @classmethod
    def from_env(cls):
        usb_ir_enabled = os.getenv("HOME_REMOTE_USB_IR_ENABLED", "0")
        if usb_ir_enabled not in {"0", "1"}:
            raise ValueError("HOME_REMOTE_USB_IR_ENABLED must be 0 or 1")
        return cls(
            database=Path(
                os.getenv("HOME_REMOTE_DATABASE", "/data/home-remote.sqlite3")
            ),
            backend=os.getenv("HOME_REMOTE_BACKEND", "uinput"),
            host=os.getenv("HOME_REMOTE_HOST", "192.168.0.156"),
            port=int(os.getenv("HOME_REMOTE_PORT", "8096")),
            network=os.getenv("HOME_REMOTE_NETWORK", "192.168.0.0/24"),
            usb_ir_enabled=usb_ir_enabled == "1",
            usb_ir_device=os.getenv("HOME_REMOTE_USB_IR_DEVICE", "/dev/home-remote-ir"),
        )
