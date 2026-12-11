import unittest

import helpers  # noqa: F401  (puts src/ on the path)
from domain.support import Support, UnsupportedFile


class TestIsCharSupported(unittest.TestCase):
    """A supported character takes exactly one column on screen."""

    def assert_unsupported(self, *chars):
        for char in chars:
            with self.subTest(char=char):
                self.assertFalse(Support.is_char_supported(char))

    def test_narrow_characters_are_supported(self):
        for char in ("a", " ", ":", "é", "ß", "\xa0"):  # \xa0: non-breaking space
            with self.subTest(char=char):
                self.assertTrue(Support.is_char_supported(char))

    def test_tab_and_control_characters(self):
        self.assert_unsupported("\t", "\x1b", "\r", "\n", "\x0c", "\x85")

    def test_wide_characters(self):
        self.assert_unsupported("日", "😀", "Ａ")

    def test_invisible_format_characters_and_line_separators(self):
        self.assert_unsupported("﻿", "​", " ", " ")

    def test_zero_width_combining_marks(self):
        self.assert_unsupported("́", "⃝")

    def test_unassigned_and_private_use_characters(self):
        self.assert_unsupported("͸", "")


class TestIsFileSupported(unittest.TestCase):
    def test_lines_of_supported_characters_pass(self):
        Support.is_file_supported(["café naïve", "", "a\xa0b"])

    def test_any_unsupported_character_raises(self):
        with self.assertRaises(UnsupportedFile) as error:
            Support.is_file_supported(["ok", "a\tb"])

        self.assertEqual(str(error.exception), "File has unsupported characters")


if __name__ == "__main__":
    unittest.main()
