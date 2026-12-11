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

    def test_characters_are_not_checked(self):
        # which characters a Line may hold is a domain rule: see test_characters.py
        self.assertEqual(self.load("a\tb\n日\n".encode()), ["a\tb", "日"])


class TestLoadRefusesPaths(FileCase):
    def test_file_does_not_exist(self):
        with self.assertRaises(RefusedFile) as refused:
            opened_file.load(os.path.join(self.tmp, "missing.txt"))
        self.assertEqual(str(refused.exception), "File doesn't exist")

    def test_directory_instead_of_file(self):
        with self.assertRaises(RefusedFile) as refused:
            opened_file.load(self.tmp)
        self.assertEqual(str(refused.exception), "Not a file")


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
