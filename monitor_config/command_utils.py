# -*- coding: utf-8 -*-

import os
import re
import subprocess

from .log_utils import log


ANSI_RE = re.compile(r"\x1B\[[0-?]*[ -/]*[@-~]")


def strip_ansi(s: str) -> str:
    return ANSI_RE.sub("", s or "")


# A kscreen-doctor (és a KScreen könyvtár) a sikeres műveletek visszajelzését
# is a hibakimenetre írja. Ezek nem hibák: a naplóba STDERR_INFO-ként
# kerülnek, a csendes terminálba nem (lásd log_utils._NOISY_PREFIXES).
_STDERR_INFO_PATTERNS = (
    re.compile(r"^kscreen\.doctor: Taddaaa! Found mode "),
    re.compile(r"^kscreen\.doctor: Output \d+ set mode "),
    re.compile(r"^kscreen\.doctor: Set output position "),
    re.compile(r"^kscreen\.qscreen: Screen added "),
)


def split_stderr_info(err: str) -> tuple[list[str], list[str]]:
    """A hibakimenet sorait (info, valódi hiba) két listára bontja."""
    info_lines, error_lines = [], []
    for line in err.splitlines():
        if not line.strip():
            continue
        if any(pattern.match(line) for pattern in _STDERR_INFO_PATTERNS):
            info_lines.append(line)
        else:
            error_lines.append(line)
    return info_lines, error_lines


def run_cmd(cmd: str, f=None):
    env = os.environ.copy()
    env.setdefault("TERM", "dumb")

    if f:
        log(f, "$", cmd)

    p = subprocess.run(
        cmd,
        shell=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )

    out = strip_ansi(p.stdout)
    err = strip_ansi(p.stderr)

    if f:
        if (p.stdout or "").strip():
            log(f, "STDOUT_RAW:", out.rstrip())
        if (p.stderr or "").strip():
            info_lines, error_lines = split_stderr_info(err)
            if info_lines:
                log(f, "STDERR_INFO:", "\n".join(info_lines))
            if error_lines:
                log(f, "STDERR_RAW:", "\n".join(error_lines))
        log(f, f"RC={p.returncode}")

    return p.returncode, out, err
