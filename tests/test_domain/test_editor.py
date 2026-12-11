import unittest

import helpers
from domain.editor import Editor, Mode
from domain.keys import ArrowKey, KeyDecoder

UP, DOWN, RIGHT, LEFT = b"\x1b[A", b"\x1b[B", b"\x1b[C", b"\x1b[D"
ESC = b"\x1b"
BACKSPACE = b"\x7f"
ENTER = b"\r"
TAB = b"\t"
CTRL_C = b"\x03"


def handle_reads(editor: Editor, reads) -> bool:
    """Decode each read's bytes into Keys and hand them to the Editor; True if any asked for a redraw."""
    decoder = KeyDecoder()
    redraw = False
    for data in reads:
        for key in decoder.feed(data):
            redraw = editor.handle(key) or redraw
    return redraw


def press(*reads: bytes, lines=None, save=None) -> Editor:
    """Start a new Editor (COMMAND mode) on `lines`, press the Keys in `reads`, return the Editor."""
    editor = helpers.make_editor(lines, save=save)
    handle_reads(editor, reads)
    return editor


def redraws(*reads: bytes) -> bool:
    """Whether pressing the Keys in `reads` on a new Editor asks for a redraw."""
    return handle_reads(helpers.make_editor(), reads)


class TestCommandField(unittest.TestCase):
    """In COMMAND mode, typing edits the Command field at the Command cursor."""

    def assert_command_field(self, editor, command, command_cursor):
        field = editor.command_field
        self.assertEqual((field.text, field.cursor), (command, command_cursor))

    def test_typed_characters_go_into_the_command_field(self):
        self.assert_command_field(press(b":", b"w", b"x"), ":wx", 3)

    def test_backspace_deletes_the_character_before_the_command_cursor(self):
        self.assert_command_field(press(b":wx", BACKSPACE), ":w", 2)

    def test_backspace_at_the_start_of_the_command_field_does_nothing(self):
        self.assert_command_field(press(BACKSPACE, b":w"), ":w", 2)

    def test_left_and_right_move_the_command_cursor_to_fix_a_typo(self):
        self.assert_command_field(press(b":wxq", LEFT, BACKSPACE, LEFT, RIGHT), ":wq", 2)

    def test_typing_inserts_at_the_command_cursor(self):
        self.assert_command_field(press(b":q", LEFT, b"w"), ":wq", 2)

    def test_left_stops_at_the_start_of_the_command_field(self):
        self.assert_command_field(press(b"ab", LEFT, LEFT, LEFT, LEFT, b"x"), "xab", 1)

    def test_right_stops_at_the_end_of_the_command_field(self):
        self.assert_command_field(press(b"ab", LEFT, RIGHT, RIGHT, RIGHT, b"y"), "aby", 3)

    def test_up_and_down_do_nothing_in_the_command_field(self):
        self.assert_command_field(press(b":wq", LEFT, UP, DOWN), ":wq", 2)

    def test_i_clears_a_half_typed_command(self):
        editor = press(b":w", b"i", ESC, b"x")

        self.assertIs(editor.mode, Mode.COMMAND)
        self.assert_command_field(editor, "x", 1)

    def test_narrow_non_ascii_characters_can_be_typed(self):
        self.assert_command_field(press("é".encode(), b"x"), "éx", 2)

    def test_wide_characters_and_tab_are_ignored(self):
        self.assert_command_field(press(b":", "日".encode(), "😀".encode(), b"\t", b"w"), ":w", 2)

    def test_non_breaking_space_can_be_typed(self):
        self.assert_command_field(press(b":", " ".encode(), b"w"), ": w", 3)

    def test_zero_width_and_unknown_width_characters_are_ignored(self):
        # combining accent, zero-width space, private-use, unassigned
        chars = ["́", "​", "", "͸"]
        self.assert_command_field(press(b":", *(char.encode() for char in chars), b"w"), ":w", 2)


class TestInsertModeTyping(unittest.TestCase):
    """In INSERT mode, only Supported characters go into the Line."""

    def test_unsupported_characters_are_ignored_and_supported_ones_inserted(self):
        editor = press(b"i", "á​͸ b".encode())

        self.assertEqual(editor.text.lines, ["a b"])


class TestRedraw(unittest.TestCase):
    """A key asks for a redraw only when it changes what is on screen."""

    def test_up_and_down_in_command_mode_do_not_redraw(self):
        self.assertFalse(redraws(UP, DOWN, UP))

    def test_unsupported_keys_do_not_redraw(self):
        self.assertFalse(redraws(b"\x1b[3~", b"\x01"))

    def test_characters_that_are_not_supported_do_not_redraw(self):
        self.assertFalse(redraws("́​͸".encode()))

    def test_typing_in_command_mode_redraws(self):
        self.assertTrue(redraws(b":"))

    def test_moving_the_cursor_in_insert_mode_redraws(self):
        editor = press(b"i")

        self.assertTrue(editor.handle(ArrowKey.DOWN))


class FakeSave:
    """Stands in for saving the file: records the Lines of each save and returns `succeeds`."""

    def __init__(self, succeeds=True):
        self.succeeds = succeeds
        self.saved = []

    def __call__(self, lines: list[str]) -> bool:
        self.saved.append(list(lines))
        return self.succeeds


class TestCommands(unittest.TestCase):
    """Enter runs the Command in the Command field; the Editor never saves or quits by itself."""

    def test_w_saves_the_lines_and_does_not_quit(self):
        save = FakeSave()
        editor = press(b"i", b"x", ESC, b":w", ENTER, lines=["hello"], save=save)

        self.assertEqual(save.saved, [["xhello"]])
        self.assertFalse(editor.should_quit)

    def test_q_quits_without_saving(self):
        save = FakeSave()
        editor = press(b":q", ENTER, save=save)

        self.assertEqual(save.saved, [])
        self.assertTrue(editor.should_quit)

    def test_wq_saves_and_quits(self):
        save = FakeSave()
        editor = press(b":wq", ENTER, lines=["hello"], save=save)

        self.assertEqual(save.saved, [["hello"]])
        self.assertTrue(editor.should_quit)

    def test_wq_does_not_quit_when_the_save_fails(self):
        save = FakeSave(succeeds=False)
        editor = press(b":wq", ENTER, lines=["hello"], save=save)

        self.assertEqual(save.saved, [["hello"]])
        self.assertFalse(editor.should_quit)

    def test_a_failed_save_keeps_the_lines_and_clears_the_command_field(self):
        editor = press(b"i", b"x", ESC, b":w", ENTER, lines=["hello"], save=FakeSave(succeeds=False))

        self.assertEqual(editor.text.lines, ["xhello"])
        self.assertEqual(editor.command_field.text, "")

    def test_q_still_quits_after_a_failed_save(self):
        editor = press(b":wq", ENTER, b":q", ENTER, save=FakeSave(succeeds=False))

        self.assertTrue(editor.should_quit)

    def test_any_other_text_does_nothing_but_clear_the_command_field(self):
        save = FakeSave()
        editor = press(b":x", ENTER, save=save)

        self.assertEqual(save.saved, [])
        self.assertFalse(editor.should_quit)
        self.assertEqual(editor.command_field.text, "")


class TestCtrlC(unittest.TestCase):
    """Ctrl+C quits without saving, from either mode."""

    def test_quits_from_command_mode(self):
        save = FakeSave()
        editor = press(b":w", CTRL_C, save=save)

        self.assertEqual(save.saved, [])
        self.assertTrue(editor.should_quit)

    def test_quits_from_insert_mode(self):
        save = FakeSave()
        editor = press(b"i", CTRL_C, save=save)

        self.assertEqual(save.saved, [])
        self.assertTrue(editor.should_quit)


class TestModes(unittest.TestCase):
    def test_starts_in_command_mode_with_an_empty_command_field(self):
        editor = press()

        self.assertIs(editor.mode, Mode.COMMAND)
        self.assertEqual((editor.command_field.text, editor.command_field.cursor), ("", 0))
        self.assertFalse(editor.should_quit)

    def test_i_switches_to_insert_mode_and_esc_back_to_command_mode(self):
        self.assertIs(press(b"i").mode, Mode.INSERT)
        self.assertIs(press(b"i", ESC).mode, Mode.COMMAND)


class TestInsertModeEditing(unittest.TestCase):
    """In INSERT mode the Keys move the Cursor and edit the Lines."""

    def test_arrows_move_the_cursor(self):
        editor = press(b"i", DOWN, RIGHT, RIGHT, LEFT, UP, lines=["abc", "def"])

        self.assertEqual((editor.text.cy, editor.text.cx), (0, 1))

    def test_tab_inserts_four_spaces(self):
        self.assertEqual(press(b"i", TAB, lines=["x"]).text.lines, ["    x"])

    def test_enter_splits_the_line_at_the_cursor(self):
        self.assertEqual(press(b"i", RIGHT, ENTER, lines=["ab"]).text.lines, ["a", "b"])

    def test_backspace_deletes_before_the_cursor(self):
        self.assertEqual(press(b"i", RIGHT, BACKSPACE, lines=["ab"]).text.lines, ["b"])


if __name__ == "__main__":
    unittest.main()
