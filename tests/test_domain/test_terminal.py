import fcntl
import os
import queue
import select
import signal
import struct
import termios
import threading
import time
import unittest
from unittest import mock

import helpers  # noqa: F401  (puts src/ on the path)
from domain.terminal import Terminal

ENTER_ALT_SCREEN = "\x1b[?1049h"
CLEAR = "\x1b[2J"
EXIT_ALT_SCREEN = "\x1b[?1049l"
SHOW_CURSOR = "\x1b[?25h"


class TerminalCase(unittest.TestCase):
    """A Terminal on a pseudo-terminal of 30 columns and 12 rows, created in this process."""

    def setUp(self):
        self.master, self.slave = os.openpty()
        fcntl.ioctl(self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", 12, 30, 0, 0))
        self.out = open(self.slave, "w", closefd=False)
        self.attributes_before = self.attributes()

        # read the other end of the pty all the time, as a terminal window does;
        # restoring the attributes waits until everything written has been read
        self.chunks: queue.Queue[bytes] = queue.Queue()
        self.reading = True
        self.reader = threading.Thread(target=self.read_like_a_terminal_window)
        self.reader.start()

    def tearDown(self):
        self.reading = False
        self.reader.join()
        os.close(self.master)
        self.out.close()
        os.close(self.slave)

    def read_like_a_terminal_window(self):
        while self.reading:
            if select.select([self.master], [], [], 0.01)[0]:
                self.chunks.put(os.read(self.master, 4096))

    def terminal(self) -> Terminal:
        return Terminal(fd=self.slave, out=self.out)

    def assert_written(self, expected: str):
        """
        Assert the other end of the pty reads exactly `expected` next. Waits for
        it to arrive (up to a second), so a slow reader under load is not a failure.
        """
        output = b""
        deadline = time.monotonic() + 1
        while output != expected.encode() and time.monotonic() < deadline:
            try:
                output += self.chunks.get(timeout=0.01)
            except queue.Empty:
                pass
        self.assertEqual(output.decode(), expected)

    def attributes(self) -> list:
        attributes = termios.tcgetattr(self.slave)
        # the kernel sets PENDIN itself when leaving raw mode (to retype pending input)
        attributes[3] &= ~getattr(termios, "PENDIN", 0)
        return attributes

    def in_raw_mode(self) -> bool:
        local_flags = termios.tcgetattr(self.slave)[3]
        return not local_flags & (termios.ICANON | termios.ECHO)


class TestEnteringAndLeaving(TerminalCase):

    def test_entering_switches_to_raw_mode_and_a_clear_alternate_screen(self):
        with self.terminal():
            self.assertTrue(self.in_raw_mode())
            self.assert_written(ENTER_ALT_SCREEN + CLEAR)

    def test_leaving_restores_the_terminal(self):
        with self.terminal():
            self.assert_written(ENTER_ALT_SCREEN + CLEAR)

        self.assertEqual(self.attributes(), self.attributes_before)
        self.assert_written(EXIT_ALT_SCREEN + SHOW_CURSOR)

    def test_leaving_through_an_exception_restores_the_terminal(self):
        with self.assertRaises(ZeroDivisionError):
            with self.terminal():
                self.assert_written(ENTER_ALT_SCREEN + CLEAR)
                1 / 0

        self.assertEqual(self.attributes(), self.attributes_before)
        self.assert_written(EXIT_ALT_SCREEN + SHOW_CURSOR)

    def test_leaving_still_restores_the_screen_when_restoring_the_attributes_fails(self):
        handler_before = signal.getsignal(signal.SIGWINCH)
        with self.assertRaises(termios.error):
            with self.terminal():
                self.assert_written(ENTER_ALT_SCREEN + CLEAR)
                # from here on (until the test ends) restoring the attributes fails
                self.enterContext(mock.patch("domain.terminal.terminal.termios.tcsetattr", side_effect=termios.error))

        self.assertEqual(signal.getsignal(signal.SIGWINCH), handler_before)
        self.assert_written(EXIT_ALT_SCREEN + SHOW_CURSOR)

    def test_a_failure_while_entering_restores_the_terminal(self):
        handler_before = signal.getsignal(signal.SIGWINCH)
        with self.assertRaises(OSError):
            with Terminal(fd=self.slave, out=FailingOut()):
                self.fail("the with block should not run")

        self.assertEqual(self.attributes(), self.attributes_before)
        self.assertEqual(signal.getsignal(signal.SIGWINCH), handler_before)

    def test_a_failure_installing_the_resize_handler_restores_the_terminal(self):
        # e.g. signal handlers can only be installed from the main thread
        with mock.patch("domain.terminal.terminal.signal.signal", side_effect=ValueError):
            with self.assertRaises(ValueError):
                with self.terminal():
                    self.fail("the with block should not run")

        self.assertEqual(self.attributes(), self.attributes_before)
        self.assert_written(ENTER_ALT_SCREEN + CLEAR + EXIT_ALT_SCREEN + SHOW_CURSOR)


class FailingOut:
    """An output stream that can't be written to (e.g. the terminal went away)."""

    def write(self, _text):
        raise OSError("can't write")

    def flush(self):
        pass


class TestWriting(TerminalCase):

    def test_a_written_frame_reaches_the_terminal(self):
        with self.terminal() as terminal:
            self.assert_written(ENTER_ALT_SCREEN + CLEAR)
            terminal.write("\x1b[Hhello")

            self.assert_written("\x1b[Hhello")

    def test_writing_flushes_so_the_frame_shows_at_once(self):
        out = RecordingOut()
        with Terminal(fd=self.slave, out=out) as terminal:
            out.calls.clear()
            terminal.write("\x1b[Hhello")

            self.assertEqual(out.calls, [("write", "\x1b[Hhello"), ("flush",)])


class RecordingOut:
    """An output stream that records each write and flush made on it."""

    def __init__(self):
        self.calls = []

    def write(self, text):
        self.calls.append(("write", text))

    def flush(self):
        self.calls.append(("flush",))


class TestReadingKeyPresses(TerminalCase):

    def test_reading_with_no_key_press_gives_no_bytes_after_a_short_wait(self):
        with self.terminal() as terminal:
            self.assertEqual(terminal.read_bytes(), b"")

    def test_a_key_press_is_read_as_bytes(self):
        with self.terminal() as terminal:
            os.write(self.master, b"a\x1b[A")

            self.assertEqual(terminal.read_bytes(), b"a\x1b[A")


class TestSize(TerminalCase):

    def test_size_is_columns_then_rows(self):
        with self.terminal() as terminal:
            self.assertEqual(terminal.size(), (30, 12))


class TestResized(TerminalCase):

    def test_was_resized_is_true_once_after_a_resize(self):
        with self.terminal() as terminal:
            self.assertFalse(terminal.was_resized())
            signal.raise_signal(signal.SIGWINCH)

            self.assertTrue(terminal.was_resized())
            self.assertFalse(terminal.was_resized())

    def test_leaving_puts_back_the_previous_resize_handler(self):
        handler_before = signal.getsignal(signal.SIGWINCH)
        with self.terminal():
            pass

        self.assertEqual(signal.getsignal(signal.SIGWINCH), handler_before)


if __name__ == "__main__":
    unittest.main()
