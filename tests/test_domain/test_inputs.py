import unittest
from itertools import islice

import helpers  # noqa: F401  (puts src/ on the path)
from domain.inputs import BACKSPACE, CTRL_C, ENTER, ESC, TAB, ArrowKey, Inputs, Resized
from domain.inputs.inputs import _keys as keys

UP, DOWN, RIGHT, LEFT = b"\x1b[A", b"\x1b[B", b"\x1b[C", b"\x1b[D"


class FakeTerminal:
    """Gives one read per entry in `reads`; a Resized entry is a resize to that size before an empty read."""

    def __init__(self, *reads):
        self._reads = list(reads)
        self._size = (80, 24)
        self._resized = False

    def read_bytes(self) -> bytes:
        read = self._reads.pop(0)
        if isinstance(read, Resized):
            self._size, self._resized = (read.cols, read.rows), True
            return b""
        return read

    def was_resized(self) -> bool:
        resized, self._resized = self._resized, False
        return resized

    def size(self) -> tuple[int, int]:
        return self._size


def take(count: int, *reads) -> list:
    """The first `count` things Inputs.stream() yields for `reads`."""
    return list(islice(Inputs(FakeTerminal(*reads)).stream(), count))


class TestKeys(unittest.TestCase):
    """The text of each read becomes Keys: arrows, special keys and supported characters."""

    def test_arrows(self):
        self.assertEqual(keys((UP + DOWN + RIGHT + LEFT).decode()),
                         [ArrowKey.UP, ArrowKey.DOWN, ArrowKey.RIGHT, ArrowKey.LEFT])

    def test_several_keys_in_one_read_come_out_in_order(self):
        self.assertEqual(keys("qéi\x1b[C\r\x7f\t\x03"),
                         ["q", "é", "i", ArrowKey.RIGHT, ENTER, BACKSPACE, TAB, CTRL_C])

    def test_esc_at_the_end_of_a_read_is_a_bare_esc(self):
        self.assertEqual(keys("x\x1b"), ["x", ESC])

    def test_esc_followed_by_another_key_is_esc_then_that_key(self):
        self.assertEqual(keys("\x1b:wq\r"), [ESC, ":", "w", "q", ENTER])

    def test_esc_esc_is_two_bare_escs(self):
        self.assertEqual(keys("\x1b\x1b"), [ESC, ESC])

    def test_other_keys_are_dropped(self):
        # Delete, Home, End, F5, Ctrl+Right, ESC O H, Ctrl+A, Ctrl+J, ...
        for name, sequence in helpers.UNSUPPORTED_KEYS.items():
            with self.subTest(name):
                self.assertEqual(keys((sequence + RIGHT).decode()), [ArrowKey.RIGHT])

    def test_other_keys_between_characters_are_dropped(self):
        self.assertEqual(keys("a\x1b[3~b\x1b[Hc\x1b[Fd\x1b[15~ef\x1bOHg\x01h"), list("abcdefgh"))

    def test_unsupported_characters_are_dropped(self):
        self.assertEqual(keys("a日😀́​͸b"), ["a", "b"])


class TestStream(unittest.TestCase):
    def test_yields_the_keys_of_each_read_in_order(self):
        self.assertEqual(take(4, b"ab", RIGHT, b"", b"\r"), ["a", "b", ArrowKey.RIGHT, ENTER])

    def test_a_resize_comes_with_the_new_size(self):
        self.assertEqual(take(3, b"a", Resized(40, 10), b"b"), ["a", Resized(40, 10), "b"])

    def test_utf8_character_split_across_two_reads_comes_out_whole(self):
        first, second = "é".encode()[:1], "é".encode()[1:]
        self.assertEqual(take(2, first, second + b"x"), ["é", "x"])


if __name__ == "__main__":
    unittest.main()
