import unittest

import helpers  # noqa: F401  (puts src/ on the path)
from domain.text import Text


def edit(content: str, *steps: str) -> str:
    """
    Open `content` as a Text, call each named step (e.g. "move_right",
    "split_line"), then type "X" at the Cursor, so the result shows both the
    edit and where the Cursor ended up. Returns the Lines joined by newlines,
    as :w would save them.
    """
    text = Text(content.split("\n"))
    for step in steps:
        getattr(text, step)()
    text.insert("X")
    return "\n".join(text.lines)


RIGHT, LEFT, UP, DOWN = "move_right", "move_left", "move_up", "move_down"
ENTER, BACKSPACE = "split_line", "delete_before_cursor"


class TestInsert(unittest.TestCase):
    def test_inserts_at_the_cursor_and_moves_it_past_the_text(self):
        text = Text(["hello"], cx=2)
        text.insert("XY")

        self.assertEqual(text, Text(["heXYllo"], cx=4))

    def test_inserting_into_an_empty_line(self):
        self.assertEqual(edit(""), "X")


class TestSplitLine(unittest.TestCase):
    """`Enter` splits the Line at the Cursor."""

    def test_splits_the_line_and_puts_the_cursor_at_the_start_of_the_second(self):
        self.assertEqual(edit("hello\nworld", RIGHT, RIGHT, ENTER), "he\nXllo\nworld")

    def test_at_the_end_of_a_line_creates_an_empty_line_below(self):
        self.assertEqual(edit("ab\ncd", RIGHT, RIGHT, ENTER), "ab\nX\ncd")

    def test_at_the_end_of_the_last_line(self):
        self.assertEqual(edit("ab", RIGHT, RIGHT, ENTER), "ab\nX")

    def test_at_the_start_of_a_line_puts_an_empty_line_above(self):
        self.assertEqual(edit("ab\ncd", DOWN, ENTER), "ab\n\nXcd")

    def test_in_an_empty_file(self):
        self.assertEqual(edit("", ENTER, ENTER), "\n\nX")


class TestDeleteBeforeCursor(unittest.TestCase):
    """`Backspace` deletes before the Cursor, or joins the Line onto the previous one."""

    def test_deletes_the_character_before_the_cursor(self):
        self.assertEqual(edit("hello", RIGHT, RIGHT, RIGHT, BACKSPACE), "heXlo")

    def test_past_the_end_of_a_line_deletes_its_last_character(self):
        self.assertEqual(edit("hello\nworld", *[RIGHT] * 5, BACKSPACE, BACKSPACE),
                         "helX\nworld")

    def test_at_the_start_of_a_line_joins_it_onto_the_previous_one(self):
        self.assertEqual(edit("ab\ncd\nef", DOWN, BACKSPACE), "abXcd\nef")

    def test_removes_an_empty_line(self):
        self.assertEqual(edit("ab\n\ncd", DOWN, BACKSPACE), "abX\ncd")

    def test_at_the_start_of_the_first_line_does_nothing(self):
        self.assertEqual(edit("ab\ncd", BACKSPACE, BACKSPACE), "Xab\ncd")

    def test_undoes_split_line(self):
        self.assertEqual(edit("hello", RIGHT, RIGHT, ENTER, BACKSPACE), "heXllo")


class TestMovingTheCursor(unittest.TestCase):
    """The Cursor moves from 0 to the Line's length inclusive."""

    def test_right_moves_up_to_one_past_the_last_character(self):
        self.assertEqual(edit("abc\ndef", RIGHT, RIGHT, RIGHT), "abcX\ndef")

    def test_right_at_the_end_of_a_line_moves_to_the_start_of_the_next(self):
        self.assertEqual(edit("ab\ncd", RIGHT, RIGHT, RIGHT), "ab\nXcd")

    def test_right_at_the_end_of_the_last_line_does_nothing(self):
        self.assertEqual(edit("ab", *[RIGHT] * 5), "abX")

    def test_left_at_the_start_of_a_line_moves_past_the_end_of_the_previous(self):
        self.assertEqual(edit("ab\ncd", DOWN, LEFT), "abX\ncd")

    def test_left_at_the_start_of_the_first_line_does_nothing(self):
        self.assertEqual(edit("ab\ncd", LEFT, LEFT), "Xab\ncd")

    def test_down_keeps_the_column_when_the_next_line_is_long_enough(self):
        self.assertEqual(edit("abcdef\nghijkl", RIGHT, RIGHT, RIGHT, DOWN), "abcdef\nghiXjkl")

    def test_down_onto_a_shorter_line_moves_past_its_last_character(self):
        self.assertEqual(edit("abcdef\ngh", *[RIGHT] * 5, DOWN), "abcdef\nghX")

    def test_down_from_past_the_end_onto_a_line_of_the_same_length(self):
        self.assertEqual(edit("ab\ncd", RIGHT, RIGHT, DOWN), "ab\ncdX")

    def test_up_keeps_the_column_when_the_line_above_is_long_enough(self):
        self.assertEqual(edit("abcdef\nghijkl", DOWN, RIGHT, RIGHT, UP), "abXcdef\nghijkl")

    def test_up_onto_a_shorter_line_moves_past_its_last_character(self):
        self.assertEqual(edit("ab\nghijkl", DOWN, *[RIGHT] * 5, UP), "abX\nghijkl")

    def test_up_onto_an_empty_line(self):
        self.assertEqual(edit("\nghijkl", DOWN, RIGHT, RIGHT, UP), "X\nghijkl")

    def test_up_on_the_first_line_does_nothing(self):
        self.assertEqual(edit("abc\ndef", RIGHT, UP), "aXbc\ndef")

    def test_down_on_the_last_line_does_nothing(self):
        self.assertEqual(edit("abc\ndef", DOWN, RIGHT, DOWN), "abc\ndXef")

    def test_no_lines_at_all_does_not_crash(self):
        text = Text([])
        for step in (RIGHT, LEFT, UP, DOWN):
            getattr(text, step)()

        self.assertEqual(text, Text([]))


if __name__ == "__main__":
    unittest.main()
