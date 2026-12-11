import os
import select
import signal
import sys
import termios
import tty
from typing import TextIO

ENTER_ALT_SCREEN = "\x1b[?1049h"
CLEAR_SCREEN = "\x1b[2J"
EXIT_ALT_SCREEN = "\x1b[?1049l"
SHOW_CURSOR = "\x1b[?25h"


class Terminal:
    """
    The terminal tim runs in. Inside `with Terminal() as terminal:` it is in raw
    mode (every key press arrives as bytes, nothing is echoed) and shows the
    alternate screen, so the shell's screen comes back untouched afterwards.
    """

    def __init__(self, fd: int | None = None, out: TextIO | None = None):
        self._fd = sys.stdin.fileno() if fd is None else fd
        self._out = sys.stdout if out is None else out
        # set when the terminal is resized; the loop redraws and clears it
        self.resized = False

    def __enter__(self) -> "Terminal":
        self._saved_attributes = termios.tcgetattr(self._fd)
        self._saved_resize_handler = None  # None until our resize handler is installed
        tty.setraw(self._fd)
        try:
            self.write(ENTER_ALT_SCREEN + CLEAR_SCREEN)
            self._saved_resize_handler = signal.signal(signal.SIGWINCH, self._on_resize)
        except BaseException:
            # entering failed part way: undo what was already done, so the
            # shell is never left in raw mode; the failure itself carries on
            self._restore()
            raise
        return self

    def __exit__(self, *_exception) -> None:
        # runs however the with block ends (quit, Ctrl+C, an exception), so the
        # shell is never left in raw mode; the exception itself carries on
        self._restore()

    def _restore(self):
        # Each step runs even if an earlier one fails, so as much of the
        # terminal as possible comes back; a failure is raised after them all.
        try:
            if self._saved_resize_handler is not None:
                signal.signal(signal.SIGWINCH, self._saved_resize_handler)
        finally:
            try:
                termios.tcsetattr(self._fd, termios.TCSADRAIN, self._saved_attributes)
            finally:
                self.write(EXIT_ALT_SCREEN + SHOW_CURSOR)

    def _on_resize(self, _signal, _frame):
        self.resized = True

    def wait_for_key_press(self, timeout: float) -> bool:
        """Wait up to `timeout` seconds for a key press; True as soon as one arrives."""
        ready, _, _ = select.select([self._fd], [], [], timeout)
        return bool(ready)

    def read_bytes(self) -> bytes:
        # one read; a paste can bring several key presses at once
        return os.read(self._fd, 1024)

    def write(self, frame: str):
        self._out.write(frame)
        self._out.flush()

    def size(self) -> tuple[int, int]:
        """(columns, rows) of the terminal right now."""
        size = os.get_terminal_size(self._fd)
        return size.columns, size.lines
