import unittest

import helpers  # noqa: F401  (puts src/ on the path)
from domain.files import SaveFailed
from domain.inputs import Resized
from domain.inputs.inputs import _keys
from domain.text import Position
from presentation.editor import EditorCubit, EditorState, Mode

UP, DOWN, RIGHT, LEFT = "\x1b[A", "\x1b[B", "\x1b[C", "\x1b[D"
ESC = "\x1b"
BACKSPACE = "\x7f"
ENTER = "\r"
TAB = "\t"
CTRL_C = "\x03"


class FakeInputs:
    """Streams the Keys of each read (or a Resized as it is), then ends."""

    def __init__(self, reads):
        self._reads = reads

    def stream(self):
        for read in self._reads:
            yield from [read] if isinstance(read, Resized) else _keys(read)


class FakeFiles:
    """Records the Lines of each save; raises SaveFailed if `fails`."""

    def __init__(self, fails=False):
        self.fails = fails
        self.saved = []

    def save(self, path, lines):
        self.saved.append(list(lines))
        if self.fails:
            raise SaveFailed("Permission denied")


def press(*reads, lines=None, files=None) -> EditorCubit:
    """Start a cubit (COMMAND mode, 80 x 24) on `lines`, stream the reads to it, return it."""
    state = EditorState("file.txt", ["hello"] if lines is None else lines, size=(80, 24))
    cubit = EditorCubit(state, FakeInputs(reads), files or FakeFiles(), on_change=lambda state: None)
    cubit.start()
    return cubit


def renders(*reads) -> int:
    """How many times the view is asked to render while the reads are streamed."""
    rendered = []
    state = EditorState("file.txt", ["hello"], size=(80, 24))
    EditorCubit(state, FakeInputs(reads), FakeFiles(), on_change=rendered.append).start()
    return len(rendered)


class TestCommandField(unittest.TestCase):
    """In COMMAND mode, typing edits the Command field at the Command cursor."""

    def assert_command_field(self, cubit, command, command_cursor):
        self.assertEqual((cubit.state.command, cubit.state.command_cursor), (command, command_cursor))

    def test_typed_characters_go_into_the_command_field(self):
        self.assert_command_field(press(":", "w", "x"), ":wx", 3)

    def test_backspace_deletes_the_character_before_the_command_cursor(self):
        self.assert_command_field(press(":wx", BACKSPACE), ":w", 2)

    def test_backspace_at_the_start_of_the_command_field_does_nothing(self):
        self.assert_command_field(press(BACKSPACE, ":w"), ":w", 2)

    def test_left_and_right_move_the_command_cursor_to_fix_a_typo(self):
        self.assert_command_field(press(":wxq", LEFT, BACKSPACE, LEFT, RIGHT), ":wq", 2)

    def test_typing_inserts_at_the_command_cursor(self):
        self.assert_command_field(press(":q", LEFT, "w"), ":wq", 2)

    def test_left_stops_at_the_start_of_the_command_field(self):
        self.assert_command_field(press("ab", LEFT, LEFT, LEFT, LEFT, "x"), "xab", 1)

    def test_right_stops_at_the_end_of_the_command_field(self):
        self.assert_command_field(press("ab", LEFT, RIGHT, RIGHT, RIGHT, "y"), "aby", 3)

    def test_up_and_down_do_nothing_in_the_command_field(self):
        self.assert_command_field(press(":wq", LEFT, UP, DOWN), ":wq", 2)

    def test_esc_and_tab_do_nothing_in_the_command_field(self):
        self.assert_command_field(press(":", ESC, TAB, "w"), ":w", 2)

    def test_i_clears_a_half_typed_command(self):
        cubit = press(":w", "i", ESC, "x")

        self.assertIs(cubit.state.mode, Mode.COMMAND)
        self.assert_command_field(cubit, "x", 1)

    def test_typing_never_changes_the_lines(self):
        self.assertEqual(press(":abc", BACKSPACE, LEFT, "x").state.lines, ["hello"])


class TestCommands(unittest.TestCase):
    """Enter runs the Command in the Command field."""

    def test_w_saves_the_lines_and_does_not_quit(self):
        files = FakeFiles()
        cubit = press("i", "x", ESC, ":w", ENTER, files=files)

        self.assertEqual(files.saved, [["xhello"]])
        self.assertFalse(cubit.state.should_quit)

    def test_q_quits_without_saving(self):
        files = FakeFiles()
        cubit = press(":q", ENTER, files=files)

        self.assertEqual(files.saved, [])
        self.assertTrue(cubit.state.should_quit)

    def test_wq_saves_and_quits(self):
        files = FakeFiles()
        cubit = press(":wq", ENTER, files=files)

        self.assertEqual(files.saved, [["hello"]])
        self.assertTrue(cubit.state.should_quit)

    def test_wq_does_not_quit_when_the_save_fails(self):
        cubit = press(":wq", ENTER, files=FakeFiles(fails=True))

        self.assertFalse(cubit.state.should_quit)

    def test_a_failed_save_shows_a_message_and_keeps_the_lines(self):
        cubit = press("i", "x", ESC, ":w", ENTER, files=FakeFiles(fails=True))

        self.assertEqual(cubit.state.message, "[ERROR] Permission denied")
        self.assertEqual(cubit.state.lines, ["xhello"])
        self.assertEqual(cubit.state.command, "")

    def test_the_message_is_gone_after_the_next_key(self):
        cubit = press(":w", ENTER, "x", files=FakeFiles(fails=True))

        self.assertEqual((cubit.state.message, cubit.state.command), ("", "x"))

    def test_q_still_quits_after_a_failed_save(self):
        cubit = press(":wq", ENTER, ":q", ENTER, files=FakeFiles(fails=True))

        self.assertTrue(cubit.state.should_quit)

    def test_any_other_text_does_nothing_but_clear_the_command_field(self):
        files = FakeFiles()
        cubit = press(":x", ENTER, files=files)

        self.assertEqual(files.saved, [])
        self.assertFalse(cubit.state.should_quit)
        self.assertEqual(cubit.state.command, "")


class TestCtrlC(unittest.TestCase):
    """Ctrl+C quits without saving, from either mode, and later keys are not handled."""

    def test_quits_from_command_mode(self):
        files = FakeFiles()
        cubit = press(":w", CTRL_C, ENTER, files=files)

        self.assertEqual(files.saved, [])
        self.assertTrue(cubit.state.should_quit)

    def test_quits_from_insert_mode_and_ignores_the_keys_after_it(self):
        cubit = press("i", "a" + CTRL_C + "b")

        self.assertTrue(cubit.state.should_quit)
        self.assertEqual(cubit.state.lines, ["ahello"])


class TestModes(unittest.TestCase):
    def test_starts_in_command_mode_with_an_empty_command_field(self):
        state = press().state

        self.assertIs(state.mode, Mode.COMMAND)
        self.assertEqual((state.command, state.command_cursor, state.should_quit), ("", 0, False))

    def test_i_switches_to_insert_mode_and_esc_back_to_command_mode(self):
        self.assertIs(press("i").state.mode, Mode.INSERT)
        self.assertIs(press("i", ESC).state.mode, Mode.COMMAND)


class TestInsertModeEditing(unittest.TestCase):
    """In INSERT mode the Keys move the Cursor and edit the Lines."""

    def test_arrows_move_the_cursor(self):
        cubit = press("i", DOWN, RIGHT, RIGHT, LEFT, UP, lines=["abc", "def"])

        self.assertEqual(cubit.state.cursor, Position(0, 1))

    def test_typing_inserts_at_the_cursor(self):
        self.assertEqual(press("i", RIGHT, "XY", lines=["ab"]).state.lines, ["aXYb"])

    def test_tab_inserts_four_spaces(self):
        self.assertEqual(press("i", TAB, lines=["x"]).state.lines, ["    x"])

    def test_enter_splits_the_line_at_the_cursor(self):
        self.assertEqual(press("i", RIGHT, ENTER, lines=["ab"]).state.lines, ["a", "b"])

    def test_backspace_deletes_before_the_cursor(self):
        self.assertEqual(press("i", RIGHT, BACKSPACE, lines=["ab"]).state.lines, ["b"])


class TestScrollAndSize(unittest.TestCase):
    def test_the_scroll_follows_the_cursor(self):
        # 24 rows: 22 show text, so the 31st Line needs a Scroll of 9
        self.assertEqual(press("i", ENTER * 30).state.scroll, 9)

    def test_a_resize_updates_the_size_and_the_scroll(self):
        state = press("i", ENTER * 30, Resized(40, 10)).state

        self.assertEqual((state.size, state.scroll), ((40, 10), 23))


class TestRendering(unittest.TestCase):
    """The view renders only when the state changes."""

    def test_keys_that_change_nothing_do_not_render(self):
        self.assertEqual(renders(UP, DOWN, BACKSPACE, ESC, LEFT), 0)

    def test_every_change_renders_once(self):
        self.assertEqual(renders(":", "i", RIGHT), 3)

    def test_a_resize_renders(self):
        self.assertEqual(renders(Resized(40, 10)), 1)


if __name__ == "__main__":
    unittest.main()
