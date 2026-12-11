import unittest

import helpers  # noqa: F401  (puts src/ on the path)
from domain.keys import BACKSPACE, CTRL_C, ENTER, ESC, TAB, ArrowKey, KeyDecoder

UP, DOWN, RIGHT, LEFT = b"\x1b[A", b"\x1b[B", b"\x1b[C", b"\x1b[D"


def decode(*reads: bytes) -> list:
    """Feed each read's bytes to one KeyDecoder, return all the Keys in order."""
    decoder = KeyDecoder()
    keys = []
    for data in reads:
        keys += decoder.feed(data)
    return keys


class TestKeyDecoder(unittest.TestCase):
    """The bytes of each read become Keys: ArrowKeys or one-character strings."""

    def test_arrows(self):
        self.assertEqual(decode(UP + DOWN + RIGHT + LEFT),
                         [ArrowKey.UP, ArrowKey.DOWN, ArrowKey.RIGHT, ArrowKey.LEFT])

    def test_several_keys_in_one_read_come_out_in_order(self):
        self.assertEqual(decode("qé".encode() + b"i" + RIGHT + b"\r\x7f\t\x03"),
                         ["q", "é", "i", ArrowKey.RIGHT, ENTER, BACKSPACE, TAB, CTRL_C])

    def test_esc_at_the_end_of_a_read_is_a_bare_esc(self):
        # the decoder doesn't wait for the next read to see if a sequence follows
        self.assertEqual(decode(b"x\x1b"), ["x", ESC])

    def test_esc_followed_by_another_key_is_esc_then_that_key(self):
        self.assertEqual(decode(b"\x1b:wq\r"), [ESC, ":", "w", "q", ENTER])

    def test_esc_esc_is_two_bare_escs(self):
        self.assertEqual(decode(b"\x1b\x1b"), [ESC, ESC])

    def test_unsupported_keys_are_dropped(self):
        # Delete, Home, End, F5, Ctrl+Right, ESC O H, Ctrl+A, Ctrl+J, ...
        for name, sequence in helpers.UNSUPPORTED_KEYS.items():
            with self.subTest(name):
                self.assertEqual(decode(sequence + RIGHT), [ArrowKey.RIGHT])

    def test_unsupported_keys_between_characters_are_dropped(self):
        self.assertEqual(decode(b"a\x1b[3~b\x1b[Hc\x1b[Fd\x1b[15~ef\x1bOHg\x01h"), list("abcdefgh"))

    def test_every_character_that_is_not_a_control_character_comes_out(self):
        # whether it may go into a Line or the Command field is decided later,
        # by the Supported character rule
        chars = [" ", "́", "​", " ", "", "͸", "日"]
        self.assertEqual(decode("".join(chars).encode()), chars)

    def test_utf8_character_split_across_two_reads_comes_out_whole(self):
        first, second = "é".encode()[:1], "é".encode()[1:]
        decoder = KeyDecoder()

        self.assertEqual(decoder.feed(first), [])
        self.assertEqual(decoder.feed(second + b"x"), ["é", "x"])


if __name__ == "__main__":
    unittest.main()
