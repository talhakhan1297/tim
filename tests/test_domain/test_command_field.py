import unittest

import helpers  # noqa: F401  (puts src/ on the path)
from domain.command_field import CommandField


def typed(chars: str) -> CommandField:
    """A Command field after typing `chars`, with the Command cursor at the end."""
    field = CommandField()
    field.insert(chars)
    return field


class TestInsert(unittest.TestCase):
    def test_starts_empty_with_the_command_cursor_at_0(self):
        field = CommandField()

        self.assertEqual((field.text, field.cursor), ("", 0))

    def test_inserts_at_the_command_cursor_and_moves_it_past_the_text(self):
        field = typed(":q")
        field.move_left()
        field.insert("wx")

        self.assertEqual((field.text, field.cursor), (":wxq", 3))


class TestDeleteBeforeCursor(unittest.TestCase):
    def test_deletes_the_character_before_the_command_cursor(self):
        field = typed(":wxq")
        field.move_left()
        field.delete_before_cursor()

        self.assertEqual((field.text, field.cursor), (":wq", 2))

    def test_does_nothing_at_the_start_of_the_command_field(self):
        field = typed(":w")
        field.move_left()
        field.move_left()
        field.delete_before_cursor()

        self.assertEqual((field.text, field.cursor), (":w", 0))


class TestMoveCursor(unittest.TestCase):
    def test_left_stops_at_the_start_of_the_command_field(self):
        field = typed("ab")
        for _ in range(4):
            field.move_left()

        self.assertEqual(field.cursor, 0)

    def test_right_moves_the_command_cursor_one_character(self):
        field = typed("ab")
        field.move_left()
        field.move_left()
        field.move_right()

        self.assertEqual(field.cursor, 1)

    def test_right_stops_one_past_the_last_character(self):
        field = typed("ab")
        field.move_left()
        for _ in range(3):
            field.move_right()

        self.assertEqual(field.cursor, 2)


class TestClear(unittest.TestCase):
    def test_empties_the_text_and_moves_the_command_cursor_to_0(self):
        field = typed(":wq")
        field.move_left()
        field.clear()

        self.assertEqual((field.text, field.cursor), ("", 0))


class TestEquality(unittest.TestCase):
    def test_equal_when_the_text_and_the_command_cursor_match(self):
        self.assertEqual(typed(":w"), typed(":w"))

    def test_not_equal_when_the_command_cursor_differs(self):
        moved = typed(":w")
        moved.move_left()

        self.assertNotEqual(moved, typed(":w"))
