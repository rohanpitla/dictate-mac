"""Build Dictate's small Swift helpers from source on this Mac.

Each person compiles the helper on their own machine from readable source,
so no unsigned binary is ever passed around.
"""

import os
import stat
import subprocess
from pathlib import Path


class HelperBuildError(Exception):
    pass


def _check_not_tampered(path: Path) -> None:
    """Refuse to build or run a helper another account could have replaced."""
    for target in (path, path.parent):
        info = target.stat()
        if info.st_uid != os.getuid():
            raise HelperBuildError(f"{target} is not owned by you — refusing to run it")
        if info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
            raise HelperBuildError(
                f"{target} is writable by other accounts — refusing to run it "
                f"(fix with: chmod go-w '{target}')")


def build_helper(source: Path, binary: Path) -> Path:
    """Compile a helper from source when missing or out of date.

    Each person builds it on their own Mac from readable source, so no
    unsigned binary is ever passed around.
    """
    if not source.exists():
        raise HelperBuildError(f"missing {source}")
    _check_not_tampered(source)
    stale = (not binary.exists()
             or binary.stat().st_mtime < source.stat().st_mtime)
    if stale:
        print(f"[dictate] building helper {binary.name} (one time)…")
        try:
            result = subprocess.run(
                ["/usr/bin/swiftc", "-O", "-swift-version", "5",
                 str(source), "-o", str(binary)],
                capture_output=True, text=True, timeout=300)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise HelperBuildError(
                f"could not build {binary.name}. Install Apple's command "
                f"line tools with: xcode-select --install ({exc})") from exc
        if result.returncode != 0:
            raise HelperBuildError(
                f"could not build {binary.name}. Install Apple's command "
                "line tools with: xcode-select --install\n"
                + result.stderr[-400:])
        binary.chmod(0o700)
    _check_not_tampered(binary)
    return binary
