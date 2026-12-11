import unittest

import helpers
from domain.editor import Mode
from presentation.view import View, compute_view


def insert_mode_editor(**editor_args):
    """An Editor in INSERT mode, so the terminal cursor is on the Cursor."""
    return helpers.make_editor(**{"mode": Mode.INSERT, **editor_args})


class TestTooSmallTerminal(unittest.TestCase):
    def test_gives_no_view_and_keeps_the_scroll(self):
        editor = insert_mode_editor(lines=["hello", "world"], cy=1)
        for cols, rows in [(1, 10), (80, 2), (0, 0)]:
            with self.subTest(cols=cols, rows=rows):
                self.assertEqual(compute_view(editor, cols, rows, scroll=4), (None, 4))


# An 11 x 10 terminal: Rows are 10 columns wide and 8 Rows show text
COLS, ROWS = 11, 10


class TestCursorPlacement(unittest.TestCase):
    def test_cursor_on_the_second_row_of_a_wrapped_line(self):
        editor = insert_mode_editor(lines=["a" * 15, "bc"], cy=0, cx=12)
        view, scroll = compute_view(editor, COLS, ROWS, scroll=0)
        self.assertEqual(view, View(
            rows=["a" * 10, "a" * 5, "bc"],
            terminal_cursor=(2, 3),
            command_field="-- INSERT ",
            text_width=10,
        ))
        self.assertEqual(scroll, 0)

    def test_cursor_past_a_line_that_exactly_fills_its_rows_stays_on_its_last_row(self):
        editor = insert_mode_editor(lines=["a" * 20, "bc"], cy=0, cx=20)
        view, _ = compute_view(editor, COLS, ROWS, scroll=0)
        self.assertEqual(view.terminal_cursor, (2, 11))

    def test_command_mode_puts_the_terminal_cursor_on_the_command_cursor(self):
        editor = helpers.make_editor(lines=["hello"], cx=4, mode=Mode.COMMAND,
            command_field=helpers.make_command_field(":wq", cursor=1))
        view, _ = compute_view(editor, COLS, ROWS, scroll=0)
        self.assertEqual(view.terminal_cursor, (10, 2))
        self.assertEqual(view.command_field, ":wq")

    def test_command_cursor_past_the_screen_stays_in_the_last_column(self):
        editor = helpers.make_editor(lines=["hello"], mode=Mode.COMMAND,
            command_field=helpers.make_command_field(":" + "x" * 30))
        view, _ = compute_view(editor, COLS, ROWS, scroll=0)
        self.assertEqual(view.terminal_cursor, (10, 11))
        self.assertEqual(view.command_field, ":xxxxxxxxx")


class TestScrollClamp(unittest.TestCase):
    # 20 one-Row Lines: L0 .. L19
    LINES = [f"L{i}" for i in range(20)]

    def scroll_for(self, cy, scroll, lines=LINES, cx=0, rows=ROWS):
        editor = insert_mode_editor(lines=lines, cy=cy, cx=cx)
        view, new_scroll = compute_view(editor, COLS, rows, scroll)
        return new_scroll, view

    def test_cursor_on_screen_keeps_the_scroll(self):
        scroll, view = self.scroll_for(cy=8, scroll=5)
        self.assertEqual(scroll, 5)
        self.assertEqual(view.rows, [f"L{i}" for i in range(5, 13)])
        self.assertEqual(view.terminal_cursor, (4, 1))

    def test_line_below_the_screen_scrolls_just_enough_to_show_it(self):
        scroll, view = self.scroll_for(cy=8, scroll=0)
        self.assertEqual(scroll, 1)
        self.assertEqual(view.terminal_cursor, (8, 1))

    def test_line_above_the_screen_becomes_the_top_row(self):
        scroll, view = self.scroll_for(cy=2, scroll=12)
        self.assertEqual(scroll, 2)
        self.assertEqual(view.terminal_cursor, (1, 1))

    def test_wrapped_line_below_the_screen_is_shown_whole(self):
        # Line 8 wraps across 3 Rows (file Rows 8..10)
        lines = [f"L{i}" for i in range(8)] + ["a" * 25, "after"]
        scroll, view = self.scroll_for(cy=8, scroll=0, lines=lines)
        self.assertEqual(scroll, 3)
        self.assertEqual(view.rows[-3:], ["a" * 10, "a" * 10, "a" * 5])
        self.assertEqual(view.terminal_cursor, (6, 1))

    def test_wrapped_line_above_the_screen_is_shown_from_its_first_row(self):
        lines = ["a" * 25] + [f"L{i}" for i in range(1, 20)]
        scroll, view = self.scroll_for(cy=0, cx=12, scroll=3, lines=lines)
        self.assertEqual(scroll, 0)
        self.assertEqual(view.terminal_cursor, (2, 3))

    def test_stale_scroll_after_a_resize_never_goes_past_the_end_of_the_file(self):
        # 3 Lines fit on screen, so a Scroll left over from a shorter terminal drops to 0
        scroll, view = self.scroll_for(cy=0, scroll=3, lines=["a", "b", "c"])
        self.assertEqual(scroll, 0)
        self.assertEqual(view.rows, ["a", "b", "c"])

    def test_terminal_grows_and_the_whole_file_fits(self):
        scroll, _ = self.scroll_for(cy=19, scroll=12, rows=30)
        self.assertEqual(scroll, 0)

    def test_line_taller_than_the_screen_keeps_the_cursors_row_visible(self):
        # 100 characters wrap into 10 Rows, 2 more than the screen shows
        lines = ["a" * 100]
        scroll, view = self.scroll_for(cy=0, cx=95, scroll=0, lines=lines)
        self.assertEqual(scroll, 2)
        self.assertEqual(view.terminal_cursor, (8, 6))

    def test_line_taller_than_the_screen_shows_its_start_when_the_cursor_is_there(self):
        scroll, view = self.scroll_for(cy=0, cx=0, scroll=2, lines=["a" * 100])
        self.assertEqual(scroll, 0)
        self.assertEqual(view.terminal_cursor, (1, 1))


if __name__ == "__main__":
    unittest.main()
