import unittest

import helpers  # noqa: F401  (puts src/ on the path)
from domain.cursor import Cursor
from domain.text import Position
from test_domain.test_text import DOWN, LEFT, RIGHT, UP, edit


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


class TestScreenPosition(unittest.TestCase):
    """Where the Cursor is among the wrapped Rows: (Row, column), both 0-based."""

    def test_on_a_later_row_of_a_wrapped_line(self):
        self.assertEqual(Cursor.screen_position(["ab", "a" * 15], Position(1, 12), 10), (2, 2))

    def test_past_a_line_that_fills_its_last_row_stays_on_that_row(self):
        self.assertEqual(Cursor.screen_position(["a" * 20], Position(0, 20), 10), (1, 10))

    def test_past_an_empty_line(self):
        self.assertEqual(Cursor.screen_position([""], Position(0, 0), 10), (0, 0))


class TestScroll(unittest.TestCase):
    """The Scroll keeps the Cursor's Line on a screen of `height` Rows; more cases in test_editor_view.py."""

    LINES = [f"L{i}" for i in range(20)]

    def test_cursor_on_screen_keeps_the_scroll(self):
        self.assertEqual(Cursor.scroll(self.LINES, Position(8, 0), 5, 10, 8), 5)

    def test_line_below_the_screen_scrolls_just_enough_to_show_it(self):
        self.assertEqual(Cursor.scroll(self.LINES, Position(8, 0), 0, 10, 8), 1)

    def test_line_above_the_screen_becomes_the_top_row(self):
        self.assertEqual(Cursor.scroll(self.LINES, Position(2, 0), 12, 10, 8), 2)


if __name__ == "__main__":
    unittest.main()
