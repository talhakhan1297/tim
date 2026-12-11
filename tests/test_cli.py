import os
import sys
import tempfile
import unittest

from helpers import ALT_SCREEN, MAIN_PATH, SRC_DIR, TIM_PATH, last_cursor, run_in_pty

UP, DOWN, RIGHT, LEFT = b"\x1b[A", b"\x1b[B", b"\x1b[C", b"\x1b[D"
CTRL_C = b"\x03"
ESC = b"\x1b"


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
            keys=[RIGHT, LEFT, DOWN, UP, CTRL_C],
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
        code, output, timed_out = run_in_pty([sys.executable, MAIN_PATH, path], keys=[CTRL_C])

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


EXIT_ALT_SCREEN = "\x1b[?1049l"


class TestKeyReading(TempDir):
    """Keys are read as raw-mode bytes, decoded into keys and handled in order."""

    def run_tim(self, keys, content="hello\nworld\n"):
        path = self.make_file("keys.txt", content)
        return run_in_pty([sys.executable, MAIN_PATH, path], keys=keys)

    def assert_quit_cleanly(self, code, output, timed_out):
        self.assertFalse(timed_out, "editor did not quit")
        self.assertNotIn("Traceback", output)
        self.assertEqual(code, 0)
        self.assertIn(EXIT_ALT_SCREEN, output, "terminal not restored")

    def test_ctrl_c_quits_and_restores_terminal(self):
        self.assert_quit_cleanly(*self.run_tim([CTRL_C]))

    def test_q_no_longer_quits(self):
        code, output, timed_out = self.run_tim([b"q", RIGHT, CTRL_C])

        self.assert_quit_cleanly(code, output, timed_out)
        self.assertEqual(last_cursor(output), (1, 2), "keys after q were not handled")

    def test_several_keys_in_one_write_are_handled_in_order(self):
        pasted = "qé".encode() + RIGHT + RIGHT + RIGHT
        code, output, timed_out = self.run_tim([pasted, CTRL_C])

        self.assert_quit_cleanly(code, output, timed_out)
        self.assertEqual(last_cursor(output), (1, 4))

    def test_ctrl_c_in_the_same_write_as_other_keys_quits(self):
        self.assert_quit_cleanly(*self.run_tim([RIGHT + "é".encode() + CTRL_C + RIGHT]))

    def test_multi_byte_character_split_across_two_writes(self):
        first, second = "é".encode()[:1], "é".encode()[1:]
        code, output, timed_out = self.run_tim([first, second + RIGHT, CTRL_C])

        self.assert_quit_cleanly(code, output, timed_out)
        self.assertEqual(last_cursor(output), (1, 2))

    def test_bare_esc_does_not_wait_for_more_keys(self):
        code, output, timed_out = self.run_tim([ESC, RIGHT, CTRL_C])

        self.assert_quit_cleanly(code, output, timed_out)
        self.assertEqual(last_cursor(output), (1, 2), "the key after Esc was swallowed")

    def test_unsupported_keys_are_ignored(self):
        unsupported = {
            "Delete": b"\x1b[3~",
            "Home": b"\x1b[H",
            "End": b"\x1b[F",
            "Home (vt)": b"\x1b[1~",
            "End (vt)": b"\x1b[4~",
            "Home (ss3)": b"\x1bOH",
            "End (ss3)": b"\x1bOF",
            "F5": b"\x1b[15~",
            "Ctrl+Right": b"\x1b[1;5C",
            "Alt+x": b"\x1bx",
            "Ctrl+A": b"\x01",
        }
        for name, sequence in unsupported.items():
            with self.subTest(name):
                code, output, timed_out = self.run_tim([sequence + RIGHT, CTRL_C])

                self.assert_quit_cleanly(code, output, timed_out)
                self.assertEqual(last_cursor(output), (1, 2))


if __name__ == "__main__":
    unittest.main()
