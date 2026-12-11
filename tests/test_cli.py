import os
import re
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
            keys=[b"i", RIGHT, LEFT, DOWN, UP, CTRL_C],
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
        code, output, timed_out = self.run_tim([b"q", b"i", RIGHT, CTRL_C])

        self.assert_quit_cleanly(code, output, timed_out)
        self.assertEqual(last_cursor(output), (1, 2), "keys after q were not handled")

    def test_several_keys_in_one_write_are_handled_in_order(self):
        pasted = "qé".encode() + b"i" + RIGHT + RIGHT + RIGHT
        code, output, timed_out = self.run_tim([pasted, CTRL_C])

        self.assert_quit_cleanly(code, output, timed_out)
        self.assertEqual(last_cursor(output), (1, 4))

    def test_ctrl_c_in_the_same_write_as_other_keys_quits(self):
        self.assert_quit_cleanly(*self.run_tim([b"i" + RIGHT + "é".encode() + CTRL_C + RIGHT]))

    def test_multi_byte_character_split_across_two_writes(self):
        first, second = "é".encode()[:1], "é".encode()[1:]
        code, output, timed_out = self.run_tim([first, second + b"i" + RIGHT, CTRL_C])

        self.assert_quit_cleanly(code, output, timed_out)
        self.assertEqual(last_cursor(output), (1, 2))

    def test_bare_esc_does_not_wait_for_more_keys(self):
        code, output, timed_out = self.run_tim([ESC, b"i", RIGHT, CTRL_C])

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
                code, output, timed_out = self.run_tim([b"i", sequence + RIGHT, CTRL_C])

                self.assert_quit_cleanly(code, output, timed_out)
                self.assertEqual(last_cursor(output), (1, 2))


ROWS = 24  # run_in_pty's default terminal height; the Command field is the last Row
COMMAND_FIELD_RE = re.compile(rf"\x1b\[{ROWS};1H\x1b\[2K([^\x1b]*)")


def last_command_field(output: str) -> str:
    """What the last frame in a pty run's output wrote into the Command field."""
    matches = COMMAND_FIELD_RE.findall(output)
    if not matches:
        raise AssertionError(f"no Command field in output: {output!r}")
    return matches[-1]


class TestModesAndActions(TempDir):
    """tim starts in COMMAND mode; `i` and `Esc` are Actions that switch modes."""

    def run_tim(self, keys, content="hello\nworld\n"):
        path = self.make_file("modes.txt", content)
        code, output, timed_out = run_in_pty([sys.executable, MAIN_PATH, path], keys=keys)
        self.assertFalse(timed_out, "editor did not quit")
        self.assertNotIn("Traceback", output)
        self.assertEqual(code, 0)
        return output

    def test_starts_in_command_mode_with_cursor_in_command_field(self):
        output = self.run_tim([CTRL_C])

        self.assertEqual(last_cursor(output), (ROWS, 1))
        self.assertEqual(last_command_field(output), "")

    def test_i_switches_to_insert_mode_with_cursor_on_the_cursor(self):
        output = self.run_tim([b"i", CTRL_C])

        self.assertEqual(last_cursor(output), (1, 1))

    def test_arrow_keys_move_the_cursor_in_insert_mode(self):
        output = self.run_tim([b"i", RIGHT, DOWN, RIGHT, CTRL_C])

        self.assertEqual(last_cursor(output), (2, 3))

    def test_arrow_keys_in_command_mode_do_not_move_the_cursor(self):
        output = self.run_tim([RIGHT, DOWN, RIGHT, LEFT, UP, DOWN, b"i", CTRL_C])

        self.assertEqual(last_cursor(output), (1, 1))

    def test_esc_in_insert_mode_switches_to_command_mode(self):
        # Esc and Ctrl+C go in separate writes: Esc must act without waiting
        output = self.run_tim([b"i", RIGHT, ESC, CTRL_C])

        self.assertEqual(last_cursor(output), (ROWS, 1))

    def test_command_field_is_empty_after_esc(self):
        output = self.run_tim([b"i", RIGHT, ESC, CTRL_C])

        self.assertEqual(last_command_field(output), "")

    def test_esc_in_command_mode_does_nothing(self):
        output = self.run_tim([ESC, ESC, CTRL_C])

        self.assertEqual(last_cursor(output), (ROWS, 1))
        self.assertEqual(last_command_field(output), "")

    def test_esc_pressed_twice_stays_in_command_mode(self):
        output = self.run_tim([b"i", ESC, ESC, RIGHT, b"i", CTRL_C])

        self.assertEqual(last_cursor(output), (1, 1), "Right moved the Cursor in COMMAND mode")

    def test_back_in_insert_mode_the_cursor_is_where_it_was(self):
        output = self.run_tim([b"i", DOWN, RIGHT, RIGHT, ESC, b"i", CTRL_C])

        self.assertEqual(last_cursor(output), (2, 3))


ENTER = b"\r"
BACKSPACE = b"\x7f"


class CommandModeCase(TempDir):
    def run_tim(self, keys, content=b"hello\nworld\n"):
        """Run tim on a file holding `content` (bytes); it must quit cleanly."""
        self.path = os.path.join(self.tmp, "command.txt")
        with open(self.path, "wb") as file:
            file.write(content)
        code, output, timed_out = run_in_pty([sys.executable, MAIN_PATH, self.path], keys=keys)
        self.assertFalse(timed_out, "editor did not quit")
        self.assertNotIn("Traceback", output)
        self.assertEqual(code, 0)
        self.assertIn(EXIT_ALT_SCREEN, output, "terminal not restored")
        return output

    def file_on_disk(self) -> bytes:
        with open(self.path, "rb") as file:
            return file.read()


class TestCommandField(CommandModeCase):
    """In COMMAND mode, typing edits the Command field at the Command cursor."""

    def test_typed_characters_appear_in_the_command_field(self):
        output = self.run_tim([b":", b"w", b"x", CTRL_C])

        self.assertEqual(last_command_field(output), ":wx")
        self.assertEqual(last_cursor(output), (ROWS, 4))

    def test_backspace_deletes_the_character_before_the_command_cursor(self):
        output = self.run_tim([b":wx", BACKSPACE, CTRL_C])

        self.assertEqual(last_command_field(output), ":w")
        self.assertEqual(last_cursor(output), (ROWS, 3))

    def test_backspace_at_the_start_of_the_command_field_does_nothing(self):
        output = self.run_tim([BACKSPACE, b":w", CTRL_C])

        self.assertEqual(last_command_field(output), ":w")
        self.assertEqual(last_cursor(output), (ROWS, 3))


    def test_left_and_right_move_the_command_cursor_to_fix_a_typo(self):
        output = self.run_tim([b":wxq", LEFT, BACKSPACE, LEFT, RIGHT, CTRL_C])

        self.assertEqual(last_command_field(output), ":wq")
        self.assertEqual(last_cursor(output), (ROWS, 3))

    def test_typing_inserts_at_the_command_cursor(self):
        output = self.run_tim([b":q", LEFT, b"w", CTRL_C])

        self.assertEqual(last_command_field(output), ":wq")
        self.assertEqual(last_cursor(output), (ROWS, 3))

    def test_left_stops_at_the_start_of_the_command_field(self):
        output = self.run_tim([b"ab", LEFT, LEFT, LEFT, LEFT, b"x", CTRL_C])

        self.assertEqual(last_command_field(output), "xab")
        self.assertEqual(last_cursor(output), (ROWS, 2))

    def test_right_stops_at_the_end_of_the_command_field(self):
        output = self.run_tim([b"ab", LEFT, RIGHT, RIGHT, RIGHT, b"y", CTRL_C])

        self.assertEqual(last_command_field(output), "aby")
        self.assertEqual(last_cursor(output), (ROWS, 4))

    def test_up_and_down_do_nothing_in_the_command_field(self):
        output = self.run_tim([b":wq", LEFT, UP, DOWN, CTRL_C])

        self.assertEqual(last_command_field(output), ":wq")
        self.assertEqual(last_cursor(output), (ROWS, 3))


    def test_i_clears_a_half_typed_command(self):
        output = self.run_tim([b":w", b"i", ESC, b"x", CTRL_C])

        self.assertEqual(last_command_field(output), "x")
        self.assertEqual(last_cursor(output), (ROWS, 2))


    def test_narrow_non_ascii_characters_can_be_typed(self):
        output = self.run_tim(["é".encode(), b"x", CTRL_C])

        self.assertEqual(last_command_field(output), "éx")
        self.assertEqual(last_cursor(output), (ROWS, 3))

    def test_wide_characters_and_tab_are_ignored(self):
        output = self.run_tim([b":", "日".encode(), "😀".encode(), b"\t", b"w", CTRL_C])

        self.assertEqual(last_command_field(output), ":w")
        self.assertEqual(last_cursor(output), (ROWS, 3))


class TestCommands(CommandModeCase):
    """`Enter` runs the Command in the Command field: `:w`, `:q` or `:wq`."""

    def test_w_saves_the_lines_without_a_final_newline(self):
        self.run_tim([b":w", ENTER, CTRL_C], content=b"hello\nworld\n")

        self.assertEqual(self.file_on_disk(), b"hello\nworld")

    def test_w_stays_in_command_mode_with_an_empty_command_field(self):
        output = self.run_tim([b":w", ENTER, b"x", CTRL_C])

        self.assertEqual(last_command_field(output), "x")
        self.assertEqual(last_cursor(output), (ROWS, 2))


    def test_q_quits_without_saving(self):
        self.run_tim([b":q", ENTER], content=b"hello\nworld\n")

        self.assertEqual(self.file_on_disk(), b"hello\nworld\n")

    def test_wq_in_a_single_write_saves_and_quits(self):
        self.run_tim([b":wq\r"], content=b"hello\nworld\n")

        self.assertEqual(self.file_on_disk(), b"hello\nworld")


    def test_other_text_just_clears_the_command_field(self):
        for text in (b"abc", b":ww", b"w", b":W", b": w", b":qw"):
            with self.subTest(text):
                output = self.run_tim([text, ENTER, b"x", CTRL_C], content=b"hello\nworld\n")

                self.assertEqual(last_command_field(output), "x")
                self.assertEqual(last_cursor(output), (ROWS, 2))
                self.assertEqual(self.file_on_disk(), b"hello\nworld\n", "file was saved")

    def test_enter_with_an_empty_command_field_does_nothing(self):
        output = self.run_tim([ENTER, b"x", CTRL_C], content=b"hello\nworld\n")

        self.assertEqual(last_command_field(output), "x")
        self.assertEqual(last_cursor(output), (ROWS, 2))
        self.assertEqual(self.file_on_disk(), b"hello\nworld\n")

    def test_i_cleared_command_is_not_run_by_enter(self):
        self.run_tim([b":w", b"i", ESC, ENTER, CTRL_C], content=b"hello\nworld\n")

        self.assertEqual(self.file_on_disk(), b"hello\nworld\n")

    def test_typing_in_command_mode_never_changes_the_lines(self):
        typed = [b"abc", b"\t", LEFT, BACKSPACE, b"xyz", ENTER, b"q", BACKSPACE, BACKSPACE]
        self.run_tim(typed + [b":wq", ENTER], content=b"hello\nworld\n")

        self.assertEqual(self.file_on_disk(), b"hello\nworld")

    def test_saving_converts_crlf_line_endings_to_newlines(self):
        self.run_tim([b":wq", ENTER], content=b"hello\r\nworld\r\n")

        self.assertEqual(self.file_on_disk(), b"hello\nworld")

    def test_saving_an_empty_file_writes_an_empty_file(self):
        self.run_tim([b":wq", ENTER], content=b"")

        self.assertEqual(self.file_on_disk(), b"")

    def test_saving_keeps_non_ascii_characters(self):
        self.run_tim([b":wq", ENTER], content="café\nnaïve\n".encode())

        self.assertEqual(self.file_on_disk(), "café\nnaïve".encode())


TAB = b"\t"


class InsertEditingCase(CommandModeCase):
    def edit(self, keys: bytes, content: bytes) -> bytes:
        """Press `i`, send `keys` in one write, then `Esc` and `:wq`; return the saved file."""
        self.run_tim([b"i" + keys, ESC, b":wq\r"], content=content)
        return self.file_on_disk()


class TestInsertTyping(InsertEditingCase):
    """In INSERT mode, typed characters are inserted at the Cursor."""

    def test_typed_characters_are_inserted_at_the_cursor(self):
        saved = self.edit(RIGHT + RIGHT + b"XY", content=b"hello")

        self.assertEqual(saved, b"heXYllo")

    def test_typing_into_an_empty_file(self):
        saved = self.edit(b"abc", content=b"")

        self.assertEqual(saved, b"abc")

    def test_narrow_non_ascii_characters_can_be_typed(self):
        saved = self.edit(RIGHT + "éß".encode() + b"x", content=b"ab")

        self.assertEqual(saved, "aéßxb".encode())

    def test_wide_characters_are_ignored(self):
        saved = self.edit(b"a" + "日".encode() + b"b" + "😀".encode() + "Ａ".encode() + b"c",
                          content=b"hello")

        self.assertEqual(saved, b"abchello")

    def test_tab_inserts_four_spaces_and_moves_the_cursor_four_right(self):
        saved = self.edit(RIGHT + TAB + b"X", content=b"ab")

        self.assertEqual(saved, b"a    Xb")


class TestInsertEnter(InsertEditingCase):
    """`Enter` splits the Line at the Cursor."""

    def test_enter_splits_the_line_and_puts_the_cursor_at_the_start_of_the_second(self):
        saved = self.edit(RIGHT * 2 + ENTER + b"X", content=b"hello\nworld")

        self.assertEqual(saved, b"he\nXllo\nworld")

    def test_enter_at_the_end_of_a_line_creates_an_empty_line_below(self):
        saved = self.edit(RIGHT * 2 + ENTER, content=b"ab\ncd")

        self.assertEqual(saved, b"ab\n\ncd")

    def test_enter_at_the_end_of_the_last_line(self):
        saved = self.edit(RIGHT * 2 + ENTER + b"X", content=b"ab")

        self.assertEqual(saved, b"ab\nX")

    def test_enter_at_the_start_of_a_line_puts_an_empty_line_above(self):
        saved = self.edit(DOWN + ENTER + b"X", content=b"ab\ncd")

        self.assertEqual(saved, b"ab\n\nXcd")

    def test_enter_in_an_empty_file(self):
        saved = self.edit(ENTER + ENTER, content=b"")

        self.assertEqual(saved, b"\n\n")


class TestInsertBackspace(InsertEditingCase):
    """`Backspace` deletes before the Cursor, or joins the Line onto the previous one."""

    def test_backspace_deletes_the_character_before_the_cursor(self):
        saved = self.edit(RIGHT * 3 + BACKSPACE + b"X", content=b"hello")

        self.assertEqual(saved, b"heXlo")

    def test_backspace_past_the_end_of_a_line_deletes_its_last_character(self):
        saved = self.edit(RIGHT * 5 + BACKSPACE + BACKSPACE + b"X", content=b"hello\nworld")

        self.assertEqual(saved, b"helX\nworld")

    def test_backspace_at_the_start_of_a_line_joins_it_onto_the_previous_one(self):
        saved = self.edit(DOWN + BACKSPACE + b"X", content=b"ab\ncd\nef")

        self.assertEqual(saved, b"abXcd\nef")

    def test_backspace_removes_an_empty_line(self):
        saved = self.edit(DOWN + BACKSPACE + b"X", content=b"ab\n\ncd")

        self.assertEqual(saved, b"abX\ncd")

    def test_backspace_at_the_start_of_the_first_line_does_nothing(self):
        saved = self.edit(BACKSPACE + BACKSPACE + b"X", content=b"ab\ncd")

        self.assertEqual(saved, b"Xab\ncd")

    def test_backspace_undoes_enter(self):
        saved = self.edit(RIGHT * 2 + ENTER + BACKSPACE + b"X", content=b"hello")

        self.assertEqual(saved, b"heXllo")


class TestInsertModeInput(InsertEditingCase):
    """Quitting, unsupported keys, split characters and redraws while editing."""

    def test_ctrl_c_after_edits_quits_without_saving(self):
        self.run_tim([b"i" + b"XYZ" + ENTER + TAB + BACKSPACE, CTRL_C], content=b"hello\nworld\n")

        self.assertEqual(self.file_on_disk(), b"hello\nworld\n")

    def test_unsupported_keys_between_typed_characters_insert_nothing(self):
        unsupported = [
            b"\x1b[3~",    # Delete
            b"\x1b[H",     # Home
            b"\x1b[F",     # End
            b"\x1b[1~",    # Home (vt)
            b"\x1b[4~",    # End (vt)
            b"\x1bOH",     # Home (ss3)
            b"\x1bOF",     # End (ss3)
            b"\x1b[15~",   # F5
            b"\x1b[1;5C",  # Ctrl+Right
            b"\x1bx",      # Alt+x
            b"\x01",       # Ctrl+A
            b"\n",         # Ctrl+J
        ]
        typed = b"abcdefghijkl"
        writes = [sequence + typed[i:i + 1] for i, sequence in enumerate(unsupported)]
        self.run_tim([b"i"] + writes + [ESC, b":wq\r"], content=b"hello")

        self.assertEqual(self.file_on_disk(), b"abcdefghijklhello")

    def test_unsupported_keys_in_a_single_write_insert_nothing(self):
        keys = b"a\x1b[3~b\x1b[Hc\x1b[Fd\x1b[15~e\x1bxf\x1bOHg\x01h"
        saved = self.edit(keys, content=b"hello")

        self.assertEqual(saved, b"abcdefghhello")

    def test_multi_byte_character_split_across_two_writes_is_saved_whole(self):
        first, second = "é".encode()[:1], "é".encode()[1:]
        self.run_tim([b"i" + first, second + b"x", ESC, b":wq\r"], content=b"hello")

        self.assertEqual(self.file_on_disk(), "éxhello".encode())

    def test_screen_updates_right_after_an_edit(self):
        output = self.run_tim([b"i", b"XY", CTRL_C], content=b"hello")

        self.assertIn("XYhello", output)
        self.assertEqual(last_cursor(output), (1, 3))

    def test_cursor_is_kept_in_view_after_adding_lines(self):
        # 30 new Lines on a 24-row terminal: the Cursor ends on the last text Row
        output = self.run_tim([b"i", ENTER * 30, CTRL_C], content=b"hello")

        self.assertEqual(last_cursor(output), (ROWS - 2, 1))

    def test_cursor_past_a_line_that_fills_its_row_is_in_the_last_column(self):
        # 80 columns -> 79-wide text; a 79-character Line fills Row 1 exactly
        output = self.run_tim([b"i", RIGHT * 79, CTRL_C], content=b"a" * 79 + b"\nb")

        self.assertEqual(last_cursor(output), (1, 80))


class TestInsertMovingTheCursor(InsertEditingCase):
    """Arrow keys move the Cursor from 0 to the Line's length inclusive."""

    def test_right_moves_up_to_one_past_the_last_character(self):
        saved = self.edit(RIGHT * 3 + b"X", content=b"abc\ndef")

        self.assertEqual(saved, b"abcX\ndef")

    def test_right_at_the_end_of_a_line_moves_to_the_start_of_the_next(self):
        saved = self.edit(RIGHT * 3 + b"X", content=b"ab\ncd")

        self.assertEqual(saved, b"ab\nXcd")

    def test_right_at_the_end_of_the_last_line_does_nothing(self):
        saved = self.edit(RIGHT * 5 + b"X", content=b"ab")

        self.assertEqual(saved, b"abX")

    def test_left_at_the_start_of_a_line_moves_past_the_end_of_the_previous(self):
        saved = self.edit(DOWN + LEFT + b"X", content=b"ab\ncd")

        self.assertEqual(saved, b"abX\ncd")

    def test_left_at_the_start_of_the_first_line_does_nothing(self):
        saved = self.edit(LEFT + LEFT + b"X", content=b"ab\ncd")

        self.assertEqual(saved, b"Xab\ncd")

    def test_down_keeps_the_column_when_the_next_line_is_long_enough(self):
        saved = self.edit(RIGHT * 3 + DOWN + b"X", content=b"abcdef\nghijkl")

        self.assertEqual(saved, b"abcdef\nghiXjkl")

    def test_down_onto_a_shorter_line_moves_past_its_last_character(self):
        saved = self.edit(RIGHT * 5 + DOWN + b"X", content=b"abcdef\ngh")

        self.assertEqual(saved, b"abcdef\nghX")

    def test_down_from_past_the_end_onto_a_line_of_the_same_length(self):
        saved = self.edit(RIGHT * 2 + DOWN + b"X", content=b"ab\ncd")

        self.assertEqual(saved, b"ab\ncdX")

    def test_up_keeps_the_column_when_the_line_above_is_long_enough(self):
        saved = self.edit(DOWN + RIGHT * 2 + UP + b"X", content=b"abcdef\nghijkl")

        self.assertEqual(saved, b"abXcdef\nghijkl")

    def test_up_onto_a_shorter_line_moves_past_its_last_character(self):
        saved = self.edit(DOWN + RIGHT * 5 + UP + b"X", content=b"ab\nghijkl")

        self.assertEqual(saved, b"abX\nghijkl")

    def test_up_onto_an_empty_line(self):
        saved = self.edit(DOWN + RIGHT * 2 + UP + b"X", content=b"\nghijkl")

        self.assertEqual(saved, b"X\nghijkl")

    def test_up_on_the_first_line_does_nothing(self):
        saved = self.edit(RIGHT + UP + b"X", content=b"abc\ndef")

        self.assertEqual(saved, b"aXbc\ndef")

    def test_down_on_the_last_line_does_nothing(self):
        saved = self.edit(DOWN + RIGHT + DOWN + b"X", content=b"abc\ndef")

        self.assertEqual(saved, b"abc\ndXef")



if __name__ == "__main__":
    unittest.main()
