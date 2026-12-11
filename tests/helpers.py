import fcntl
import os
import re
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
MAIN_PATH = os.path.join(SRC_DIR, "main.py")
TIM_PATH = os.path.join(REPO_ROOT, "tim")

if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from dataclasses import dataclass  # noqa: E402

from domain.text import Position  # noqa: E402
from presentation.editor import EditorCubit, EditorState, Mode, frame  # noqa: E402


@dataclass
class Draft:
    """A mutable stand-in for an EditorState, so screen tests can move the Cursor between frames."""
    lines: list
    cy: int = 0
    cx: int = 0
    mode: Mode = Mode.COMMAND
    command: str = ""
    command_cursor: int = 0


def make_editor(lines=None, cy=0, cx=0, mode=Mode.COMMAND, command_field=None) -> Draft:
    """A Draft of `lines` with the Cursor at (cy, cx), in `mode`, holding `command_field` (text, cursor)."""
    command, command_cursor = command_field or ("", 0)
    return Draft([""] if lines is None else lines, cy, cx, mode, command, command_cursor)


def make_command_field(text, cursor=None) -> tuple[str, int]:
    """A Command field holding `text`, with the Command cursor at `cursor` (default: the end)."""
    return text, len(text) if cursor is None else cursor


class Screen:
    """Draws Drafts as the cubit and view do, keeping the Scroll between frames."""

    def __init__(self, scroll=0):
        self.scroll = scroll

    def frame(self, editor: Draft, total_cols: int, total_rows: int) -> str:
        state = EditorState("", list(editor.lines), Position(editor.cy, editor.cx), editor.mode,
                            editor.command, editor.command_cursor, self.scroll, (total_cols, total_rows))
        cubit = EditorCubit(state, inputs=None, files=None, on_change=lambda state: None)
        cubit.emit(state)  # the cubit keeps the Cursor in view on every change
        self.scroll = cubit.state.scroll
        return frame(cubit.state)


ROW_RE = re.compile(r"\x1b\[(\d+);1H\x1b\[2K([^\x1b]*)")
CURSOR_RE = re.compile(r"\x1b\[(-?\d+);(-?\d+)H\x1b\[\?25h$")


class Frame:
    def __init__(self, raw: str, usable_text_rows: int):
        self.raw = raw
        self.rows = {}
        for row, text in ROW_RE.findall(raw):
            row = int(row)
            if row <= usable_text_rows:
                self.rows[row] = text
        match = CURSOR_RE.search(raw)
        if match is None:
            raise AssertionError(f"no cursor position in output: {raw!r}")
        self.cursor = (int(match.group(1)), int(match.group(2)))

    def row(self, n: int) -> str:
        return self.rows.get(n, "")


def render_frame(screen: Screen, editor: Draft, cols: int, rows: int) -> Frame:
    """Draw `editor` on `screen` for a terminal of cols x rows and parse the frame."""
    return Frame(screen.frame(editor, cols, rows), usable_text_rows=rows - 2)


ALT_SCREEN = b"\x1b[?1049h"
EXIT_ALT_SCREEN = "\x1b[?1049l"

FRAME_START = "\x1b[?25l\x1b[H"  # every frame begins by hiding the cursor and going home

PTY_ROWS = 24  # run_in_pty's default terminal height; the Command field is the last Row


def run_in_pty(argv, keys=(), cwd=REPO_ROOT, timeout=5.0, cols=80, rows=PTY_ROWS):
    """
    Run argv attached to a pseudo-terminal. Once the editor has entered the
    alternate screen, send each key in `keys` (with a short pause between).
    A key may also be a `resize_to(cols, rows)` step.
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
                    send(master, proc, pending_keys.pop(0))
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


def send(master, proc, key):
    """Write key bytes to the pty, or run a `resize_to(...)` step."""
    if callable(key):
        key(master, proc)
    else:
        os.write(master, key)


def resize_to(cols, rows):
    """A step for run_in_pty's keys that resizes the pty, as dragging a terminal window does."""
    def resize(master, proc):
        fcntl.ioctl(master, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        # tim's pty isn't its controlling terminal, so the kernel won't send this itself
        proc.send_signal(signal.SIGWINCH)
    return resize


PLACED_CURSOR_RE = re.compile(r"\x1b\[(\d+);(\d+)H\x1b\[\?25h")


def last_cursor(output: str) -> tuple[int, int]:
    """(row, col) where the last frame in a pty run's output placed the terminal cursor."""
    matches = PLACED_CURSOR_RE.findall(output)
    if not matches:
        raise AssertionError(f"no cursor placement in output: {output!r}")
    row, col = matches[-1]
    return int(row), int(col)


COMMAND_FIELD_RE = re.compile(rf"\x1b\[{PTY_ROWS};1H\x1b\[2K([^\x1b]*)")


def last_command_field(output: str) -> str:
    """What the last frame in a pty run's output wrote into the Command field."""
    matches = COMMAND_FIELD_RE.findall(output)
    if not matches:
        raise AssertionError(f"no Command field in output: {output!r}")
    return matches[-1]


# keys tim ignores, as the raw-mode bytes a terminal sends for them
UNSUPPORTED_KEYS = {
    "Delete": b"\x1b[3~",
    "Home": b"\x1b[H",
    "End": b"\x1b[F",
    "Home (vt)": b"\x1b[1~",
    "End (vt)": b"\x1b[4~",
    "Home (ss3)": b"\x1bOH",
    "End (ss3)": b"\x1bOF",
    "F5": b"\x1b[15~",
    "Ctrl+Right": b"\x1b[1;5C",
    "Ctrl+A": b"\x01",
    "Ctrl+J": b"\n",
}


def make_read_only(test: unittest.TestCase, path: str):
    """Make the file at `path` read-only until `test` ends."""
    mode = os.stat(path).st_mode
    os.chmod(path, 0o444)
    test.addCleanup(os.chmod, path, mode)


class TimCase(unittest.TestCase):
    """Runs tim in a pseudo-terminal on files in a temporary directory."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        # a cleanup, not tearDown, so it runs after any cleanup a test adds
        self.addCleanup(self._tmp.cleanup)
        self.tmp = self._tmp.name

    def make_file(self, name: str, content=b"hello\n") -> str:
        """Write `content` (bytes, or str as UTF-8) to a new file and return its path."""
        if isinstance(content, str):
            content = content.encode()
        path = os.path.join(self.tmp, name)
        with open(path, "wb") as file:
            file.write(content)
        return path

    def run_tim(self, keys, content=b"hello\nworld\n") -> str:
        """Run tim on a file holding `content` and send `keys`; it must quit cleanly."""
        self.path = self.make_file("file.txt", content)
        code, output, timed_out = run_in_pty([sys.executable, MAIN_PATH, self.path], keys=keys)
        self.assert_quit_cleanly(code, output, timed_out)
        return output

    def assert_quit_cleanly(self, code, output, timed_out):
        self.assertFalse(timed_out, "editor did not quit")
        self.assertNotIn("Traceback", output)
        self.assertEqual(code, 0)
        self.assertIn(EXIT_ALT_SCREEN, output, "terminal not restored")

    def file_on_disk(self) -> bytes:
        with open(self.path, "rb") as file:
            return file.read()
