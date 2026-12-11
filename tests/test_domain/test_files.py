import os
import tempfile
import unittest

from helpers import make_read_only  # also puts src/ on the path
from domain.files import Files, RefusedFile, SaveFailed


class FileCase(unittest.TestCase):
    """Loads and saves files in a temporary directory."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        # a cleanup, not tearDown, so it runs after any cleanup a test adds
        self.addCleanup(self._tmp.cleanup)
        self.tmp = self._tmp.name
        self.path = os.path.join(self.tmp, "file.txt")

    def load(self, content) -> list[str]:
        """Write `content` (bytes, or str as UTF-8) to the file and load it."""
        if isinstance(content, str):
            content = content.encode()
        with open(self.path, "wb") as file:
            file.write(content)
        return Files.load(self.path)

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

    def test_narrow_non_ascii_characters_are_kept(self):
        self.assertEqual(self.load("café\nnaïve\n"), ["café", "naïve"])


class TestLoadRefusesPaths(FileCase):
    def test_file_does_not_exist(self):
        with self.assertRaises(RefusedFile) as refused:
            Files.load(os.path.join(self.tmp, "missing.txt"))
        self.assertEqual(str(refused.exception), "File doesn't exist")

    def test_directory_instead_of_file(self):
        with self.assertRaises(RefusedFile) as refused:
            Files.load(self.tmp)
        self.assertEqual(str(refused.exception), "Not a file")

    def test_file_that_is_not_utf8_text(self):
        # 0xff never appears in UTF-8
        self.assert_refused(b"ok\n\xff\n", "File is not UTF-8 text")

    def test_file_with_unsupported_characters(self):
        # which characters are unsupported is tested in test_support.py
        self.assert_refused("ok\na\tb\n", "File has unsupported characters")


class TestSave(FileCase):
    def test_lines_are_joined_without_a_final_newline(self):
        Files.save(self.path, ["hello", "world"])

        self.assertEqual(self.file_on_disk(), b"hello\nworld")

    def test_one_empty_line_saves_an_empty_file(self):
        Files.save(self.path, [""])

        self.assertEqual(self.file_on_disk(), b"")

    def test_crlf_file_saves_with_newlines(self):
        Files.save(self.path, self.load(b"ab\r\ncd\r\n"))

        self.assertEqual(self.file_on_disk(), b"ab\ncd")

    def test_round_trip_of_a_file_without_a_final_newline_is_unchanged(self):
        content = "café\n\nnaïve".encode()
        Files.save(self.path, self.load(content))

        self.assertEqual(self.file_on_disk(), content)

    @unittest.skipIf(os.geteuid() == 0, "root can write to a read-only file")
    def test_saving_into_a_read_only_file_raises_save_failed(self):
        self.load(b"hello\n")
        make_read_only(self, self.path)

        with self.assertRaises(SaveFailed) as failed:
            Files.save(self.path, ["changed"])

        self.assertEqual(str(failed.exception), "Permission denied")
        self.assertEqual(self.file_on_disk(), b"hello\n")


if __name__ == "__main__":
    unittest.main()
