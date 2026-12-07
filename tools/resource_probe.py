"""Measure THIS dry-run test process; not a substitute for Linux cgroup acceptance."""

import ctypes
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient

from home_remote.app import create_app
from home_remote.config import Config
from home_remote.storage import Store


def peak_bytes():
    if sys.platform == "win32":

        class Counters(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong)] + [
                (name, ctypes.c_size_t)
                for name in [
                    "PeakWorkingSetSize",
                    "WorkingSetSize",
                    "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage",
                    "QuotaNonPagedPoolUsage",
                    "PagefileUsage",
                    "PeakPagefileUsage",
                ]
            ]

        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_ulong,
        ]
        if not psapi.GetProcessMemoryInfo(
            kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        return counters.PeakWorkingSetSize
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (
        1 if sys.platform == "darwin" else 1024
    )


def main():
    with tempfile.TemporaryDirectory() as directory:
        config = Config(
            database=Path(directory) / "db.sqlite3",
            host="127.0.0.1",
            backend="dry-run",
            network="127.0.0.0/8",
        )
        store = Store(config.database)
        store.create_admin("resource probe test phrase")
        app = create_app(config, store)
        with TestClient(app, base_url=config.origin, client=("127.0.0.1", 1)) as client:

            def login(_):
                return client.post(
                    "/api/login",
                    json={
                        "name": "load test",
                        "password": "resource probe test phrase",
                    },
                    headers={"Origin": config.origin},
                ).status_code

            with ThreadPoolExecutor(max_workers=3) as executor:
                codes = list(executor.map(login, range(3)))
            assert codes.count(200) == 1 and codes.count(429) == 2, codes
            assert client.get("/health/ready").status_code == 200
            import threading

            result = {
                "platform": sys.platform,
                "python": sys.version.split()[0],
                "peak_process_bytes": peak_bytes(),
                "active_python_threads": threading.active_count(),
                "concurrent_auth_statuses": sorted(codes),
                "cgroup_limit_tested": False,
                "backend": "dry-run",
            }
            assert result["peak_process_bytes"] < 256 * 1024 * 1024
            path = Path("test-artifacts")
            path.mkdir(exist_ok=True)
            (path / "resource-results.json").write_text(
                json.dumps(result, indent=2), encoding="utf-8"
            )
            print(json.dumps(result))


if __name__ == "__main__":
    main()
