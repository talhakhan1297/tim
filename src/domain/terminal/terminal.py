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

# select() doesn't return early on a resize, so reads wake up this often to let it be noticed
READ_TIMEOUT = 0.05


class Terminal:
    def __init__(self, fd: int | None = None, out: TextIO | None = None):
        self._fd = sys.stdin.fileno() if fd is None else fd
        self._out = sys.stdout if out is None else out
        self._resized = False

    def __enter__(self) -> "Terminal":
        self._saved_attributes = termios.tcgetattr(self._fd)
        self._saved_resize_handler = None
        tty.setraw(self._fd)
        try:
            self.write(ENTER_ALT_SCREEN + CLEAR_SCREEN)
            self._saved_resize_handler = signal.signal(signal.SIGWINCH, self._on_resize)
        except BaseException:
            # setup failed halfway and __exit__ won't run: undo what was done
            self._restore()
            raise
        return self

    def __exit__(self, *_exception) -> None:
        self._restore()

    def read_bytes(self) -> bytes:
        ready, _, _ = select.select([self._fd], [], [], READ_TIMEOUT)
        return os.read(self._fd, 1024) if ready else b""

    def was_resized(self) -> bool:
        resized, self._resized = self._resized, False
        return resized

    def size(self) -> tuple[int, int]:
        size = os.get_terminal_size(self._fd)
        return size.columns, size.lines

    def write(self, frame: str) -> None:
        self._out.write(frame)
        self._out.flush()

    def _restore(self):
        # each step runs even if an earlier one fails, so as much as possible comes back
        try:
            if self._saved_resize_handler is not None:
                signal.signal(signal.SIGWINCH, self._saved_resize_handler)
        finally:
            try:
                termios.tcsetattr(self._fd, termios.TCSADRAIN, self._saved_attributes)
            finally:
                self.write(EXIT_ALT_SCREEN + SHOW_CURSOR)

    def _on_resize(self, _signal, _frame):
        self._resized = True
