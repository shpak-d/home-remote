"""Refresh pinned hashes from the official PyPI JSON API (development only)."""

import json
import urllib.request
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRODUCTION = [
    "fastapi",
    "uvicorn",
    "websockets",
    "starlette",
    "anyio",
    "idna",
    "pydantic",
    "pydantic_core",
    "annotated-types",
    "annotated-doc",
    "typing_extensions",
    "typing-inspection",
    "opentelemetry-api",
    "click",
    "h11",
]
DEVELOPMENT = [
    "httpx",
    "httpcore",
    "certifi",
    "pillow",
    "PyYAML",
    "playwright",
    "greenlet",
    "ruff",
]


def entry(name, version, marker=""):
    with urllib.request.urlopen(
        f"https://pypi.org/pypi/{name}/{version}/json", timeout=30
    ) as response:
        data = json.load(response)
    hashes = sorted({f["digests"]["sha256"] for f in data["urls"]})
    if not hashes:
        raise ValueError(name)
    return (
        f"{name}=={version}{marker} \\\n"
        + " \\\n".join(f"    --hash=sha256:{value}" for value in hashes)
        + "\n"
    )


if __name__ == "__main__":
    production = (
        "# Python 3.12. Exact versions and official PyPI artifact SHA-256 values.\n"
    )
    production += "".join(entry(name, metadata.version(name)) for name in PRODUCTION)
    production += entry("evdev", "2.0.0", "; sys_platform == 'linux'")
    (ROOT / "requirements.txt").write_text(production, encoding="utf-8")
    development = "-r requirements.txt\n" + "".join(
        entry(name, metadata.version(name)) for name in DEVELOPMENT
    )
    (ROOT / "requirements-dev.txt").write_text(development, encoding="utf-8")
    testing = "-r requirements.txt\n" + "".join(
        entry(name, metadata.version(name))
        for name in ["httpx", "httpcore", "certifi", "PyYAML"]
    )
    (ROOT / "requirements-test.txt").write_text(testing, encoding="utf-8")
    build = "".join(
        entry(name, version)
        for name, version in [("setuptools", "80.9.0"), ("wheel", "0.45.1")]
    )
    (ROOT / "requirements-build.txt").write_text(build, encoding="utf-8")
    print("Pinned production, development and build artifacts.")
