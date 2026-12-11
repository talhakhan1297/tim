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

import helpers  # noqa: F401  (puts src/ on the path)
from data.terminal import Terminal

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

    def written(self) -> str:
        """Everything written to the terminal so far, as the other end of the pty reads it."""
        time.sleep(0.05)  # let the reader catch up
        output = b""
        while not self.chunks.empty():
            output += self.chunks.get()
        return output.decode()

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
            self.assertEqual(self.written(), ENTER_ALT_SCREEN + CLEAR)

    def test_leaving_restores_the_terminal(self):
        with self.terminal():
            self.written()

        self.assertEqual(self.attributes(), self.attributes_before)
        self.assertEqual(self.written(), EXIT_ALT_SCREEN + SHOW_CURSOR)

    def test_leaving_through_an_exception_restores_the_terminal(self):
        with self.assertRaises(ZeroDivisionError):
            with self.terminal():
                self.written()
                1 / 0

        self.assertEqual(self.attributes(), self.attributes_before)
        self.assertEqual(self.written(), EXIT_ALT_SCREEN + SHOW_CURSOR)


class TestWriting(TerminalCase):

    def test_a_written_frame_reaches_the_terminal(self):
        with self.terminal() as terminal:
            self.written()
            terminal.write("\x1b[Hhello")

            self.assertEqual(self.written(), "\x1b[Hhello")


class TestReadingKeyPresses(TerminalCase):

    def test_waiting_with_no_key_press_times_out(self):
        with self.terminal() as terminal:
            self.assertFalse(terminal.wait_for_input(0.01))

    def test_a_key_press_is_waited_for_and_read_as_bytes(self):
        with self.terminal() as terminal:
            os.write(self.master, b"a\x1b[A")

            self.assertTrue(terminal.wait_for_input(1))
            self.assertEqual(terminal.read_bytes(), b"a\x1b[A")


class TestSize(TerminalCase):

    def test_size_is_columns_then_rows(self):
        with self.terminal() as terminal:
            self.assertEqual(terminal.size(), (30, 12))


class TestResized(TerminalCase):

    def test_resized_is_set_when_the_terminal_is_resized(self):
        with self.terminal() as terminal:
            self.assertFalse(terminal.resized)
            signal.raise_signal(signal.SIGWINCH)

            self.assertTrue(terminal.resized)

    def test_leaving_puts_back_the_previous_resize_handler(self):
        handler_before = signal.getsignal(signal.SIGWINCH)
        with self.terminal():
            pass

        self.assertEqual(signal.getsignal(signal.SIGWINCH), handler_before)


if __name__ == "__main__":
    unittest.main()
