"""Local Git hygiene, original PoC preservation, and secret-pattern scan."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
files = (
    subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=ROOT,
    )
    .decode("utf-8")
    .split("\0")
)
patterns = [
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{30,}"),
]
bad = []
for name in files:
    if not name:
        continue
    path = ROOT / name
    if (
        name.startswith((".env", "local-data/", "test-artifacts/"))
        and name != ".env.example"
    ):
        bad.append(name)
    if path.is_file() and path.suffix not in {".png"}:
        source = path.read_text(encoding="utf-8", errors="replace")
        if any(p.search(source) for p in patterns):
            bad.append(name)
assert not bad, f"Secret/artifact candidates: {bad}"
for name in [
    "src/home_remote_poc",
    "tests/test_backends.py",
    "tests/test_cli.py",
    "tests/test_controller.py",
]:
    changed = subprocess.check_output(["git", "diff", "88a714a", "--", name], cwd=ROOT)
    assert not changed, f"Original PoC changed: {name}"
print(
    f"Checked {len(files) - 1} Git candidate files; no secret patterns/artifacts; original PoC and 38 tests unchanged."
)
