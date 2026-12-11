import unittest

import helpers  # noqa: F401  (puts src/ on the path)
from domain.cursor import Cursor
from domain.text import Position, Text


def edit(content: str, *steps) -> str:
    """
    Open `content` as Lines with the Cursor at the start, apply each step
    (a Cursor move or a Text edit), then type "X" at the Cursor, so the result
    shows both the edit and where the Cursor ended up. Returns the Lines joined
    by newlines, as :w would save them.
    """
    lines, pos = content.split("\n"), Position()
    for step in steps:
        if step in (RIGHT, LEFT, UP, DOWN):
            pos = step(lines, pos)
        else:
            lines, pos = step(lines, pos)
    lines, _ = Text.insert(lines, pos, "X")
    return "\n".join(lines)


RIGHT, LEFT, UP, DOWN = Cursor.right, Cursor.left, Cursor.up, Cursor.down
ENTER, BACKSPACE = Text.split_line, Text.delete_before


class TestInsert(unittest.TestCase):
    def test_inserts_at_the_cursor_and_moves_it_past_the_text(self):
        self.assertEqual(Text.insert(["hello"], Position(0, 2), "XY"),
                         (["heXYllo"], Position(0, 4)))

    def test_does_not_change_the_lines_it_is_given(self):
        lines = ["hello"]
        Text.insert(lines, Position(0, 2), "XY")

        self.assertEqual(lines, ["hello"])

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


class TestWrap(unittest.TestCase):
    def test_a_line_is_cut_into_rows_of_the_width(self):
        self.assertEqual(Text.wrap_line("hello world", 5), ["hello", " worl", "d"])

    def test_an_empty_line_is_one_empty_row(self):
        self.assertEqual(Text.wrap_line("", 5), [""])

    def test_lines_are_wrapped_one_after_another(self):
        self.assertEqual(Text.wrap(["abcdefg", "", "hi"], 5), ["abcde", "fg", "", "hi"])

    def test_line_rows_are_the_first_and_last_row_of_a_line(self):
        self.assertEqual(Text.line_rows(["abcdefg", "", "abcdefghijk"], 2, 5), (3, 5))


if __name__ == "__main__":
    unittest.main()
