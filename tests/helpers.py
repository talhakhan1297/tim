import copy
import fcntl
import io
import os
import re
import select
import struct
import subprocess
import sys
import termios
import time
from unittest import mock

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
MAIN_PATH = os.path.join(SRC_DIR, "main.py")
TIM_PATH = os.path.join(REPO_ROOT, "tim")

if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import state as state_module  # noqa: E402

_INITIAL_STATE = copy.deepcopy(state_module.state)


def reset_state(**overrides):
    # render/input_handler hold a reference to this same dict, so mutate it
    state_module.state.clear()
    state_module.state.update(copy.deepcopy(_INITIAL_STATE))
    state_module.state.update(overrides)
    return state_module.state


VISIBLE_ROW_RE = re.compile(r"\x1b\[(\d+);1H\x1b\[2K([^\x1b]*)")
CURSOR_RE = re.compile(r"\x1b\[(-?\d+);(-?\d+)H\x1b\[\?25h$")


class Frame:
    def __init__(self, raw: str, usable_text_rows: int):
        self.raw = raw
        self.rows = {}
        for row, text in VISIBLE_ROW_RE.findall(raw):
            row = int(row)
            if row <= usable_text_rows:
                self.rows[row] = text
        match = CURSOR_RE.search(raw)
        if match is None:
            raise AssertionError(f"no cursor position in output: {raw!r}")
        self.cursor = (int(match.group(1)), int(match.group(2)))

    def row(self, n: int) -> str:
        return self.rows.get(n, "")


def render_frame(cols: int, rows: int) -> Frame:
    """Call render() with a fake terminal of cols x rows and parse what it wrote."""
    import render

    out = io.StringIO()
    with mock.patch.object(render.os, "get_terminal_size",
                           return_value=os.terminal_size((cols, rows))), \
            mock.patch.object(render.sys, "stdout", out):
        render.render()
    return Frame(out.getvalue(), usable_text_rows=rows - 2)


ALT_SCREEN = b"\x1b[?1049h"


def run_in_pty(argv, keys=(), cwd=REPO_ROOT, timeout=5.0, cols=80, rows=24):
    """
    Run argv attached to a pseudo-terminal. Once the editor has entered the
    alternate screen, send each key in `keys` (with a short pause between).
    Returns (returncode, output_text, timed_out). Never hangs past `timeout`.
    """
    master, slave = os.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
    proc = subprocess.Popen(argv, stdin=slave, stdout=slave, stderr=slave,
                            cwd=cwd, close_fds=True)
    os.close(slave)

    output = b""
    pending_keys = list(keys)
    deadline = time.monotonic() + timeout
    next_key_at = None
    timed_out = False

    try:
        while True:
            now = time.monotonic()
            if now > deadline:
                timed_out = True
                break

            if pending_keys and ALT_SCREEN in output:
                if next_key_at is None:
                    next_key_at = now + 0.2
                if now >= next_key_at:
                    os.write(master, pending_keys.pop(0))
                    next_key_at = now + 0.1

            ready, _, _ = select.select([master], [], [], 0.05)
            if ready:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    chunk = b""
                if not chunk:
                    break
                output += chunk
            elif proc.poll() is not None:
                break
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        os.close(master)

    return proc.returncode, output.decode(errors="replace"), timed_out


PLACED_CURSOR_RE = re.compile(r"\x1b\[(\d+);(\d+)H\x1b\[\?25h")


def last_cursor(output: str) -> tuple[int, int]:
    """(row, col) where the last frame in a pty run's output placed the terminal cursor."""
    matches = PLACED_CURSOR_RE.findall(output)
    if not matches:
        raise AssertionError(f"no cursor placement in output: {output!r}")
    row, col = matches[-1]
    return int(row), int(col)
