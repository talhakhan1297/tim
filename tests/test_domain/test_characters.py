import unittest

import helpers  # noqa: F401  (puts src/ on the path)
from domain.characters import first_refusal, supported


class RefusalCase(unittest.TestCase):
    """Checks the Lines of a file the way opening one does."""

    def assert_refused(self, content: str, message: str):
        # split on "\n" only: splitlines() would also split on \x0c, \x85,
        # \r and U+2028, the very characters some tests check
        self.assertEqual(first_refusal(content.split("\n")), message)

    def assert_opens(self, content: str):
        self.assertIsNone(first_refusal(content.split("\n")))


class TestControlCharactersRefused(RefusalCase):
    """Lines with control characters are refused."""

    def test_form_feed(self):
        self.assert_refused("ok\na\x0cb", "Control characters are not supported (line 2)")

    def test_next_line_character(self):
        self.assert_refused("ok\nfine\nx\x85y", "Control characters are not supported (line 3)")

    def test_lone_carriage_return_in_the_middle_of_a_line(self):
        self.assert_refused("ok\nab\rcd", "Control characters are not supported (line 2)")

    def test_tab_keeps_its_own_message(self):
        self.assert_refused("ok\na\tb", "Tabs are not supported (line 2)")

    def test_zero_width_format_characters(self):
        for char in ("﻿", "​"):  # byte-order mark, zero-width space
            with self.subTest(char=char):
                self.assert_refused(f"ok\na{char}b",
                                    "Control characters are not supported (line 2)")

    def test_line_separator(self):
        self.assert_refused("ok\na b", "Control characters are not supported (line 2)")


class TestWideCharactersAndTabsRefused(RefusalCase):
    """Lines with wide characters or tabs are refused."""

    def test_cjk_characters(self):
        self.assert_refused("hello\n日本語", "Wide characters are not supported (line 2)")

    def test_emoji(self):
        self.assert_refused("ok\nnice 😀", "Wide characters are not supported (line 2)")

    def test_fullwidth_letter(self):
        self.assert_refused("Ａ", "Wide characters are not supported (line 1)")

    def test_tab_at_start_of_line(self):
        self.assert_refused("ok\n\tindented", "Tabs are not supported (line 2)")

    def test_tab_in_middle_of_line(self):
        self.assert_refused("a\tb", "Tabs are not supported (line 1)")

    def test_narrow_non_ascii_still_opens(self):
        self.assert_opens("café naïve")

    def test_non_breaking_space_still_opens(self):
        # a space separator, one column wide: not a control character
        self.assert_opens("a\xa0b")


class TestZeroAndUnknownWidthCharactersRefused(RefusalCase):
    """Lines with characters that don't take exactly one column are refused."""

    def test_combining_marks(self):
        # a decomposed accent (Mn) and an enclosing circle (Me) take zero columns
        for char in ("́", "⃝"):
            with self.subTest(char=char):
                self.assert_refused(f"ok\ne{char}",
                                    "Zero-width characters are not supported (line 2)")

    def test_unassigned_and_private_use_characters(self):
        # unassigned (Cn) and private-use (Co): no width tim can count on
        for char in ("͸", ""):
            with self.subTest(char=char):
                self.assert_refused(f"ok\nfine\na{char}",
                                    "Unknown-width characters are not supported (line 3)")


class TestFirstRefusal(RefusalCase):
    def test_the_first_refused_character_gives_the_message(self):
        self.assert_refused("ok\na日\tb\x0c\nc\td", "Wide characters are not supported (line 2)")

    def test_empty_lines_open(self):
        self.assertIsNone(first_refusal([""]))


class TestSupported(unittest.TestCase):
    """A Supported character takes exactly one column on screen."""

    def test_narrow_characters_are_supported(self):
        for char in ("a", " ", ":", "é", "ß", "\xa0"):
            with self.subTest(char=char):
                self.assertTrue(supported(char))

    def test_tabs_wide_and_control_characters_are_not_supported(self):
        for char in ("\t", "日", "😀", "Ａ", "\x1b", "\r", "​", " ",
                     "́", "⃝", "͸", ""):
            with self.subTest(char=char):
                self.assertFalse(supported(char))


if __name__ == "__main__":
    unittest.main()
