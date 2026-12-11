import os
import tempfile
import unittest

import helpers  # noqa: F401  (puts src/ on the path)
from data import opened_file
from data.opened_file import RefusedFile


class FileCase(unittest.TestCase):
    """Loads and saves files in a temporary directory."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name
        self.path = os.path.join(self.tmp, "file.txt")

    def tearDown(self):
        self._tmp.cleanup()

    def load(self, content) -> list[str]:
        """Write `content` (bytes, or str as UTF-8) to the file and load it."""
        if isinstance(content, str):
            content = content.encode()
        with open(self.path, "wb") as file:
            file.write(content)
        return opened_file.load(self.path)

    def assert_refused(self, content, message):
        with self.assertRaises(RefusedFile) as refused:
            self.load(content)
        self.assertEqual(str(refused.exception), message)

    def file_on_disk(self) -> bytes:
        with open(self.path, "rb") as file:
            return file.read()


class TestLoadLines(FileCase):
    def test_lines_end_with_newline_and_the_final_one_does_not_start_a_line(self):
        self.assertEqual(self.load(b"hello\nworld\n"), ["hello", "world"])

    def test_last_line_without_a_newline(self):
        self.assertEqual(self.load(b"hello\nworld"), ["hello", "world"])

    def test_crlf_ends_a_line(self):
        self.assertEqual(self.load(b"ab\r\ncd\r\n"), ["ab", "cd"])

    def test_empty_file_has_one_empty_line(self):
        self.assertEqual(self.load(b""), [""])

    def test_empty_lines_are_kept(self):
        self.assertEqual(self.load(b"\n\nx\n"), ["", "", "x"])


class TestLoadRefusesPaths(FileCase):
    def test_file_does_not_exist(self):
        with self.assertRaises(RefusedFile) as refused:
            opened_file.load(os.path.join(self.tmp, "missing.txt"))
        self.assertEqual(str(refused.exception), "File doesn't exist")

    def test_directory_instead_of_file(self):
        with self.assertRaises(RefusedFile) as refused:
            opened_file.load(self.tmp)
        self.assertEqual(str(refused.exception), "Not a file")


class TestControlCharactersRefused(FileCase):
    """Files with control characters other than the line endings are refused."""

    def test_form_feed(self):
        self.assert_refused(b"ok\na\x0cb\n", "Control characters are not supported (line 2)")

    def test_next_line_character(self):
        self.assert_refused("ok\nfine\nx\x85y\n",
                            "Control characters are not supported (line 3)")

    def test_lone_carriage_return_in_the_middle_of_a_line(self):
        self.assert_refused(b"ok\nab\rcd\n", "Control characters are not supported (line 2)")

    def test_tab_keeps_its_own_message(self):
        self.assert_refused(b"ok\na\tb\n", "Tabs are not supported (line 2)")

    def test_zero_width_format_characters(self):
        for char in ("﻿", "​"):  # byte-order mark, zero-width space
            with self.subTest(char=char):
                self.assert_refused(f"ok\na{char}b\n",
                                    "Control characters are not supported (line 2)")

    def test_line_separator(self):
        self.assert_refused("ok\na b\n", "Control characters are not supported (line 2)")


class TestWideCharactersAndTabsRefused(FileCase):
    """Files with wide characters or tabs are refused before the editor opens."""

    def test_cjk_characters(self):
        self.assert_refused("hello\n日本語\n", "Wide characters are not supported (line 2)")

    def test_emoji(self):
        self.assert_refused("ok\nnice 😀\n", "Wide characters are not supported (line 2)")

    def test_fullwidth_letter(self):
        self.assert_refused("Ａ\n", "Wide characters are not supported (line 1)")

    def test_tab_at_start_of_line(self):
        self.assert_refused("ok\n\tindented\n", "Tabs are not supported (line 2)")

    def test_tab_in_middle_of_line(self):
        self.assert_refused("a\tb\n", "Tabs are not supported (line 1)")

    def test_narrow_non_ascii_still_opens(self):
        self.assertEqual(self.load("café naïve\n"), ["café naïve"])

    def test_non_breaking_space_still_opens(self):
        # a space separator, one column wide: not a control character
        self.assertEqual(self.load("a\xa0b\n"), ["a\xa0b"])


class TestSave(FileCase):
    def test_lines_are_joined_without_a_final_newline(self):
        opened_file.save(self.path, ["hello", "world"])

        self.assertEqual(self.file_on_disk(), b"hello\nworld")

    def test_one_empty_line_saves_an_empty_file(self):
        opened_file.save(self.path, [""])

        self.assertEqual(self.file_on_disk(), b"")

    def test_crlf_file_saves_with_newlines(self):
        opened_file.save(self.path, self.load(b"ab\r\ncd\r\n"))

        self.assertEqual(self.file_on_disk(), b"ab\ncd")

    def test_round_trip_of_a_file_without_a_final_newline_is_unchanged(self):
        content = "café\n\nnaïve".encode()
        opened_file.save(self.path, self.load(content))

        self.assertEqual(self.file_on_disk(), content)


if __name__ == "__main__":
    unittest.main()
