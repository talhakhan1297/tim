import unittest

import helpers
from input_handler import handle_keys
from state import Mode

UP, DOWN, RIGHT, LEFT = b"\x1b[A", b"\x1b[B", b"\x1b[C", b"\x1b[D"
ESC = b"\x1b"
BACKSPACE = b"\x7f"


def press(*reads: bytes) -> dict:
    """Start in COMMAND mode, hand each read's bytes to the key module, return the state."""
    state = helpers.reset_state()
    for data in reads:
        handle_keys(data)
    return state


class TestCommandField(unittest.TestCase):
    """In COMMAND mode, typing edits the Command field at the Command cursor."""

    def assert_command_field(self, state, command, command_cursor):
        field = state["command_field"]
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
        state = press(b":w", b"i", ESC, b"x")

        self.assertIs(state["mode"], Mode.COMMAND)
        self.assert_command_field(state, "x", 1)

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
        state = press(b"i", "á​͸ b".encode())

        self.assertEqual(state["text"].lines, ["a b"])


class TestRedraw(unittest.TestCase):
    """A key asks for a redraw only when it changes what is on screen."""

    def test_up_and_down_in_command_mode_do_not_redraw(self):
        self.assertFalse(press(UP, DOWN, UP)["needs_redraw"])

    def test_unsupported_keys_do_not_redraw(self):
        self.assertFalse(press(b"\x1b[3~", b"\x01")["needs_redraw"])

    def test_characters_that_are_not_supported_do_not_redraw(self):
        self.assertFalse(press("́​͸".encode())["needs_redraw"])

    def test_typing_in_command_mode_redraws(self):
        self.assertTrue(press(b":")["needs_redraw"])

    def test_moving_the_cursor_in_insert_mode_redraws(self):
        state = press(b"i")
        state["needs_redraw"] = False
        handle_keys(DOWN)

        self.assertTrue(state["needs_redraw"])


if __name__ == "__main__":
    unittest.main()
