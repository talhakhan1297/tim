import os
import sys
import tempfile
import unittest

from helpers import ALT_SCREEN, MAIN_PATH, SRC_DIR, TIM_PATH, run_in_pty

UP, DOWN, RIGHT, LEFT = b"\x1b[A", b"\x1b[B", b"\x1b[C", b"\x1b[D"


class TempDir(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def make_file(self, name: str, content: str = "hello\n") -> str:
        path = os.path.join(self.tmp, name)
        with open(path, "w") as file:
            file.write(content)
        return path


class TestIssue4EmptyFile(TempDir):
    """Arrow keys in an empty file must not crash the editor."""

    def test_arrow_keys_in_empty_file(self):
        path = self.make_file("empty.txt", "")
        code, output, timed_out = run_in_pty(
            [sys.executable, MAIN_PATH, path],
            keys=[RIGHT, LEFT, DOWN, UP, b"q"],
        )

        self.assertFalse(timed_out, "editor did not quit")
        self.assertNotIn("Traceback", output)
        self.assertEqual(code, 0)


class TestWideCharactersAndTabsRefused(TempDir):
    """Files with wide characters or tabs are refused before the editor opens."""

    def assert_refused(self, content):
        path = self.make_file("wide.txt", content)
        code, output, timed_out = run_in_pty([sys.executable, MAIN_PATH, path])

        self.assertFalse(timed_out)
        self.assertIn("[ERROR]", output)
        self.assertNotIn("Traceback", output)
        self.assertNotIn(ALT_SCREEN.decode(), output)
        self.assertNotEqual(code, 0)

    def test_cjk_characters(self):
        self.assert_refused("hello\n日本語\n")

    def test_emoji(self):
        self.assert_refused("ok\nnice 😀\n")

    def test_fullwidth_letter(self):
        self.assert_refused("Ａ\n")  # fullwidth A

    def test_tab_at_start_of_line(self):
        self.assert_refused("ok\n\tindented\n")

    def test_tab_in_middle_of_line(self):
        self.assert_refused("a\tb\n")

    def test_narrow_non_ascii_still_opens(self):
        path = self.make_file("cafe.txt", "café naïve\n")
        code, output, timed_out = run_in_pty([sys.executable, MAIN_PATH, path], keys=[b"q"])

        self.assertIn(ALT_SCREEN.decode(), output, "editor never opened")
        self.assertFalse(timed_out, "editor did not quit")
        self.assertEqual(code, 0)


class TestIssue9BadArguments(TempDir):
    """Bad arguments give an error message, not a traceback, and never open the editor."""

    def assert_rejected(self, argv, message):
        code, output, timed_out = run_in_pty(argv)

        self.assertFalse(timed_out)
        self.assertIn(message, output)
        self.assertNotIn("Traceback", output)
        self.assertNotIn(ALT_SCREEN.decode(), output)
        self.assertNotEqual(code, 0)

    def test_no_filename(self):
        self.assert_rejected([sys.executable, MAIN_PATH], "Usage")

    def test_no_filename_through_launcher(self):
        self.assert_rejected(["bash", TIM_PATH], "Usage")

    def test_file_does_not_exist(self):
        missing = os.path.join(self.tmp, "missing.txt")
        self.assert_rejected([sys.executable, MAIN_PATH, missing], "[ERROR] File doesn't exist")

    def test_directory_instead_of_file(self):
        self.assert_rejected([sys.executable, MAIN_PATH, SRC_DIR], "[ERROR] Not a file")


if __name__ == "__main__":
    unittest.main()
