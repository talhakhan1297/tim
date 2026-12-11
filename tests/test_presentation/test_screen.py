import copy
import re
import string
import unittest

import helpers
from domain.editor import Editor, Mode
from domain.text import Text
from helpers import VISIBLE_ROW_RE, make_command_field, render_frame
from presentation.screen import Screen


def editor_in_insert_mode(**editor_args) -> Editor:
    """An Editor in INSERT mode, so the terminal cursor is on the Cursor."""
    return helpers.make_editor(**{"mode": Mode.INSERT, **editor_args})


class ScreenCase(unittest.TestCase):
    """Each test draws on its own Screen, whose Scroll starts at 0."""

    def setUp(self):
        self.screen = Screen()


# Most tests use an 11 x 10 terminal:
#   useable_text_cols = 10 (wrap width), usable_text_rows = 8
COLS, ROWS = 11, 10


class TestIssue1ScrollAppliedSameFrame(ScreenCase):
    """Moving past the bottom edge must scroll in the same render, not one keypress later."""

    def test_moving_down_past_bottom_scrolls_immediately(self):
        # 21 x 22 terminal -> 20 usable text rows
        editor = editor_in_insert_mode(lines=[f"line{i}" for i in range(100)])

        for cy in range(21):  # press Down 20 times, rendering after each
            editor.text.cy = cy
            frame = render_frame(self.screen, editor, cols=21, rows=22)

        self.assertEqual(self.screen.scroll, 1)
        self.assertEqual(frame.row(1), "line1")
        self.assertEqual(frame.row(20), "line20")
        self.assertEqual(frame.cursor, (20, 1))


class TestIssue2CursorOnWrappedLineWithoutScroll(ScreenCase):
    """A wrapped line that already fits on screen must not cause scrolling or move the cursor."""

    def test_cursor_in_second_segment_of_two_row_line(self):
        # "a"*15 wraps into rows 1-2; cx=12 is the 3rd char of row 2
        editor = editor_in_insert_mode(lines=["a" * 15], cx=12)
        frame = render_frame(self.screen, editor, COLS, ROWS)

        self.assertEqual(frame.cursor, (2, 3))
        self.assertEqual(self.screen.scroll, 0)

    def test_cursor_in_first_segment_of_three_row_line(self):
        # "a"*25 wraps into rows 1-3; cx=0 is row 1, col 1
        editor = editor_in_insert_mode(lines=["a" * 25], cx=0)
        frame = render_frame(self.screen, editor, COLS, ROWS)

        self.assertEqual(frame.cursor, (1, 1))
        self.assertEqual(self.screen.scroll, 0)


class TestIssue3ScrollUpOntoWrappedLine(ScreenCase):
    """Scrolling up onto a line that wraps must reveal the whole line and place the cursor on it."""

    def setUp(self):
        super().setUp()
        # line 0 wraps into 3 rows (visual rows 0-2); lines 1.. are short
        self.editor = editor_in_insert_mode(
            lines=["a" * 25] + [f"L{i}" for i in range(1, 21)], cy=1, cx=0,
        )
        self.screen.scroll = 3  # top of screen is line 1
        before = render_frame(self.screen, self.editor, COLS, ROWS)
        self.assertEqual(before.row(1), "L1", "setup: line 1 should be the top row")
        self.assertEqual(before.cursor, (1, 1), "setup: cursor should be on row 1")

    def test_up_onto_wrapped_line_shows_its_first_row(self):
        self.editor.text.cy = 0  # press Up
        frame = render_frame(self.screen, self.editor, COLS, ROWS)

        self.assertEqual(frame.row(1), "a" * 10)
        self.assertEqual(frame.cursor, (1, 1))
        self.assertEqual(self.screen.scroll, 0)

    def test_up_onto_wrapped_line_cursor_in_later_segment(self):
        self.editor.text.cy = 0
        self.editor.text.cx = 12  # 3rd char of the line's 2nd row
        frame = render_frame(self.screen, self.editor, COLS, ROWS)

        self.assertEqual(frame.row(1), "a" * 10)
        self.assertEqual(frame.cursor, (2, 3))


# ---------------------------------------------------------------------------
# Helpers for the tests below
# ---------------------------------------------------------------------------

W, H = COLS - 1, ROWS - 2  # wrap width and number of text rows for COLS x ROWS


def all_rows(raw: str) -> dict:
    """Every row a frame clears and writes to, including the separator Row and the Command field."""
    return {int(row): text for row, text in VISIBLE_ROW_RE.findall(raw)}


def visual_rows(lines, width):
    """Expected screen rows of the whole file: each line cut into `width`-sized pieces."""
    rows = []
    for line in lines:
        if line == "":
            rows.append("")
        else:
            rows.extend(line[i:i + width] for i in range(0, len(line), width))
    return rows


def make_lines(lengths):
    """Lines of the given lengths with characters that differ from line to line."""
    alphabet = string.ascii_letters + string.digits
    return [
        "".join(alphabet[(n * 7 + i) % len(alphabet)] for i in range(length))
        for n, length in enumerate(lengths)
    ]


class RenderCase(ScreenCase):
    def assert_cursor_on_char(self, frame, lines, cy, cx, width, height):
        """The cursor is inside the text area, on the row and column showing lines[cy][cx]."""
        row, col = frame.cursor
        self.assertGreaterEqual(row, 1, f"cursor row {row} is above the screen")
        self.assertLessEqual(row, height, f"cursor row {row} is below the text area")

        line = lines[cy]
        segment = cx // width
        expected_text = line[segment * width:(segment + 1) * width]
        self.assertEqual(frame.row(row), expected_text,
                         f"cursor row {row} does not show line {cy}, piece {segment}")
        self.assertEqual(col, cx % width + 1)

    def assert_view_matches_scroll(self, frame, lines, width, height, scroll):
        """Text rows show exactly the file's screen rows starting at `scroll`."""
        expected = visual_rows(lines, width)[scroll:scroll + height]
        expected += [""] * (height - len(expected))
        shown = [frame.row(i) for i in range(1, height + 1)]
        self.assertEqual(shown, expected)


# ---------------------------------------------------------------------------
# Output structure
# ---------------------------------------------------------------------------

class TestOutputStructure(RenderCase):
    def setUp(self):
        super().setUp()
        self.editor = editor_in_insert_mode(lines=["hello", "world"])

    def test_starts_by_hiding_cursor_and_moving_home(self):
        raw = self.screen.frame(self.editor, COLS, ROWS)
        self.assertTrue(raw.startswith("\x1b[?25l\x1b[H"), repr(raw[:20]))

    def test_ends_by_placing_and_showing_cursor(self):
        raw = self.screen.frame(self.editor, COLS, ROWS)
        self.assertRegex(raw, r"\x1b\[\d+;\d+H\x1b\[\?25h$")

    def test_whole_frame_on_a_6_by_4_terminal(self):
        editor = editor_in_insert_mode(lines=["hi"], cx=1)
        self.assertEqual(Screen().frame(editor, 6, 4), (
            "\x1b[?25l\x1b[H"                # hide the cursor, go home
            "\x1b[1;1H\x1b[2Khi"              # text Row 1
            "\x1b[2;1H\x1b[2K"                # text Row 2, past the last Line
            "\x1b[3;1H\x1b[2K_____"           # separator Row
            "\x1b[4;1H\x1b[2K-- IN"           # Command field, cut to the text width
            "\x1b[1;2H\x1b[?25h"              # cursor on the Cursor, shown
        ))

    def test_clears_every_row_of_the_screen_in_order(self):
        raw = self.screen.frame(self.editor, COLS, ROWS)
        cleared = [int(r) for r in re.findall(r"\x1b\[(\d+);1H\x1b\[2K", raw)]
        self.assertEqual(cleared, list(range(1, ROWS + 1)))

    def test_never_moves_outside_the_screen(self):
        raw = self.screen.frame(self.editor, COLS, ROWS)
        for row, col in re.findall(r"\x1b\[(-?\d+);(-?\d+)H", raw):
            self.assertTrue(1 <= int(row) <= ROWS, f"row {row}")
            self.assertTrue(1 <= int(col) <= COLS, f"col {col}")

    def test_second_last_row_is_a_line_of_underscores(self):
        raw = self.screen.frame(self.editor, COLS, ROWS)
        self.assertEqual(all_rows(raw)[ROWS - 1], "_" * W)

    def test_no_row_is_wider_than_the_text_width(self):
        editor = editor_in_insert_mode(lines=["x" * 57, "", "y" * 10, "z" * 11])
        raw = self.screen.frame(editor, COLS, ROWS)
        for row, text in all_rows(raw).items():
            self.assertLessEqual(len(text), W, f"row {row}: {text!r}")

    def test_different_terminal_sizes(self):
        for cols, rows in [(2, 3), (5, 4), (11, 10), (80, 24), (200, 60)]:
            with self.subTest(cols=cols, rows=rows):
                self.screen = Screen()
                editor = editor_in_insert_mode(lines=["hello world, this is tim"] * 3)
                raw = self.screen.frame(editor, cols, rows)
                rows_written = all_rows(raw)
                self.assertEqual(sorted(rows_written), list(range(1, rows + 1)))
                self.assertEqual(rows_written[rows - 1], "_" * (cols - 1))


# ---------------------------------------------------------------------------
# Terminal too small
# ---------------------------------------------------------------------------

class TestTinyTerminal(RenderCase):
    def setUp(self):
        super().setUp()
        self.editor = editor_in_insert_mode(lines=["hello", "world"], cy=1, cx=2)

    def assert_only_clears(self, cols, rows):
        raw = self.screen.frame(self.editor, cols, rows)
        self.assertEqual(raw, "\x1b[2J\x1b[H")

    def test_one_column(self):
        self.assert_only_clears(1, 10)

    def test_two_rows(self):
        self.assert_only_clears(80, 2)

    def test_one_row(self):
        self.assert_only_clears(80, 1)

    def test_zero_by_zero(self):
        # what a pseudo-terminal reports before its size is set
        self.assert_only_clears(0, 0)

    def test_does_not_change_scroll(self):
        self.screen.scroll = 4
        self.screen.frame(self.editor, 1, 1)
        self.assertEqual(self.screen.scroll, 4)

    def test_smallest_usable_size_renders_normally(self):
        # 2 x 3 -> wrap width 1, one text row
        self.editor.text = Text(["abc"])
        frame = render_frame(self.screen, self.editor, 2, 3)
        self.assertEqual(frame.row(1), "a")
        self.assertEqual(frame.cursor, (1, 1))


# ---------------------------------------------------------------------------
# Text area content (no scrolling)
# ---------------------------------------------------------------------------

class TestTextContent(RenderCase):
    def test_no_lines(self):
        editor = editor_in_insert_mode(lines=[])
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual([frame.row(i) for i in range(1, H + 1)], [""] * H)
        self.assertEqual(frame.cursor, (1, 1))

    def test_single_empty_line(self):
        editor = editor_in_insert_mode(lines=[""])
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual([frame.row(i) for i in range(1, H + 1)], [""] * H)
        self.assertEqual(frame.cursor, (1, 1))

    def test_short_lines_fill_top_rows_and_rest_are_blank(self):
        lines = ["one", "two", "three"]
        editor = editor_in_insert_mode(lines=lines)
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assert_view_matches_scroll(frame, lines, W, H, 0)

    def test_empty_line_in_middle_is_a_blank_row(self):
        lines = ["one", "", "three"]
        editor = editor_in_insert_mode(lines=lines)
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(frame.row(2), "")
        self.assertEqual(frame.row(3), "three")

    def test_exactly_one_screen_of_lines(self):
        lines = [f"L{i}" for i in range(H)]
        editor = editor_in_insert_mode(lines=lines)
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assert_view_matches_scroll(frame, lines, W, H, 0)

    def test_more_lines_than_screen_shows_only_first_screen(self):
        lines = [f"L{i}" for i in range(H + 5)]
        editor = editor_in_insert_mode(lines=lines)
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assert_view_matches_scroll(frame, lines, W, H, 0)
        self.assertNotIn(f"L{H}", frame.raw)

    def test_line_exactly_text_width_does_not_wrap(self):
        editor = editor_in_insert_mode(lines=["a" * W, "next"])
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(frame.row(1), "a" * W)
        self.assertEqual(frame.row(2), "next")

    def test_line_one_longer_than_text_width_wraps(self):
        editor = editor_in_insert_mode(lines=["a" * W + "b", "next"])
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(frame.row(1), "a" * W)
        self.assertEqual(frame.row(2), "b")
        self.assertEqual(frame.row(3), "next")

    def test_wrapped_lines_push_later_lines_down(self):
        lines = ["x" * 25, "short", "y" * 12]
        editor = editor_in_insert_mode(lines=lines)
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assert_view_matches_scroll(frame, lines, W, H, 0)

    def test_spaces_are_kept(self):
        editor = editor_in_insert_mode(lines=["  indented", "trailing  ", "a  b"])
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(frame.row(1), "  indented")
        self.assertEqual(frame.row(2), "trailing  ")
        self.assertEqual(frame.row(3), "a  b")

    def test_width_one_puts_each_character_on_its_own_row(self):
        editor = editor_in_insert_mode(lines=["abc", "d"])
        frame = render_frame(self.screen, editor, 2, 10)  # width 1, 8 text rows
        self.assertEqual([frame.row(i) for i in range(1, 5)], ["a", "b", "c", "d"])


# ---------------------------------------------------------------------------
# Cursor position (no scrolling)
# ---------------------------------------------------------------------------

class TestCursorPosition(RenderCase):
    def test_top_left(self):
        editor = editor_in_insert_mode(lines=["hello"], cy=0, cx=0)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (1, 1))

    def test_middle_of_line(self):
        editor = editor_in_insert_mode(lines=["hello"], cy=0, cx=2)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (1, 3))

    def test_last_character_of_line(self):
        editor = editor_in_insert_mode(lines=["hello"], cy=0, cx=4)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (1, 5))

    def test_later_line(self):
        editor = editor_in_insert_mode(lines=["a", "b", "c", "dddd"], cy=3, cx=2)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (4, 3))

    def test_empty_line(self):
        editor = editor_in_insert_mode(lines=["abc", "", "def"], cy=1, cx=0)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (2, 1))

    def test_last_line_of_screen(self):
        editor = editor_in_insert_mode(lines=[f"L{i}" for i in range(H)], cy=H - 1, cx=1)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (H, 2))

    def test_line_below_a_wrapped_line(self):
        # line 0 takes rows 1-2, so line 1 is on row 3
        editor = editor_in_insert_mode(lines=["a" * 15, "bcd"], cy=1, cx=1)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (3, 2))

    def test_line_below_several_wrapped_lines(self):
        # rows: 1-3 line 0, 4 line 1, 5-6 line 2, 7 line 3
        editor = editor_in_insert_mode(lines=["a" * 25, "", "b" * 11, "cd"], cy=3, cx=1)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (7, 2))

    def test_last_column_of_first_piece(self):
        editor = editor_in_insert_mode(lines=["a" * 20], cy=0, cx=W - 1)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (1, W))

    def test_first_column_of_second_piece(self):
        lines = ["a" * 20]
        editor = editor_in_insert_mode(lines=lines, cy=0, cx=W)
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(frame.cursor, (2, 1))
        self.assertEqual(self.screen.scroll, 0)

    def test_last_character_of_wrapped_line(self):
        editor = editor_in_insert_mode(lines=["a" * 20], cy=0, cx=19)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (2, W))

    def test_last_character_of_short_last_piece(self):
        # "a"*23 -> pieces of 10, 10, 3
        editor = editor_in_insert_mode(lines=["a" * 23], cy=0, cx=22)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (3, 3))

    def test_every_position_in_a_wrapped_line_without_scroll(self):
        lines = make_lines([3, 27, 5])
        for cx in range(0, len(lines[1]), 4):
            with self.subTest(cx=cx):
                self.screen = Screen()
                editor = editor_in_insert_mode(lines=lines, cy=1, cx=cx)
                frame = render_frame(self.screen, editor, COLS, ROWS)
                self.assert_cursor_on_char(frame, lines, 1, cx, W, H)
                self.assertEqual(self.screen.scroll, 0)

    def test_width_one(self):
        editor = editor_in_insert_mode(lines=["abc"], cy=0, cx=2)
        self.assertEqual(render_frame(self.screen, editor, 2, 10).cursor, (3, 1))


class TestCursorPastEndOfLine(RenderCase):
    """In INSERT mode the Cursor can sit one position past a Line's last character."""

    def test_line_that_fills_its_row_puts_cursor_in_the_last_terminal_column(self):
        # "a"*10 fills row 1 exactly; the Cursor past it stays on row 1, column 11
        editor = editor_in_insert_mode(lines=["a" * W, "next"], cy=0, cx=W)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (1, COLS))

    def test_wrapped_line_that_fills_its_last_row(self):
        # "a"*20 takes rows 1-2 exactly; the Cursor past it is on row 2, not row 3
        editor = editor_in_insert_mode(lines=["a" * 20, "next"], cy=0, cx=20)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (2, COLS))

    def test_full_row_line_below_other_lines(self):
        # rows: 1 "x", 2-3 line 1 (fills both rows), 4 "next"
        editor = editor_in_insert_mode(lines=["x", "b" * 20, "next"], cy=1, cx=20)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (3, COLS))

    def test_short_line(self):
        editor = editor_in_insert_mode(lines=["hello"], cy=0, cx=5)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (1, 6))

    def test_wrapped_line_with_short_last_row(self):
        # "a"*15 -> rows of 10 and 5; past the end is row 2, column 6
        editor = editor_in_insert_mode(lines=["a" * 15], cy=0, cx=15)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (2, 6))

    def test_empty_line(self):
        editor = editor_in_insert_mode(lines=["abc", ""], cy=1, cx=0)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (2, 1))

    def test_width_one(self):
        # each character fills its own row; past the end stays on the last one
        editor = editor_in_insert_mode(lines=["abc"], cy=0, cx=3)
        self.assertEqual(render_frame(self.screen, editor, 2, 10).cursor, (3, 2))

    def test_full_row_line_on_the_bottom_row_does_not_scroll(self):
        # 7 one-row lines, then a full line on row 8, the last text row
        lines = [f"L{i}" for i in range(H - 1)] + ["c" * W]
        editor = editor_in_insert_mode(lines=lines, cy=H - 1, cx=W)
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(frame.cursor, (H, COLS))
        self.assertEqual(self.screen.scroll, 0)

    def test_full_row_line_taller_than_the_screen(self):
        # 100 chars -> 10 full rows on an 8-row text area; the last row is shown
        lines = make_lines([100])
        editor = editor_in_insert_mode(lines=lines, cy=0, cx=100)
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(frame.cursor, (H, COLS))
        self.assertEqual(self.screen.scroll, 2)
        self.assertEqual(frame.row(H), lines[0][90:])


# ---------------------------------------------------------------------------
# Scrolling down
# ---------------------------------------------------------------------------

class TestScrollDown(RenderCase):
    def setUp(self):
        super().setUp()
        self.lines = [f"L{i}" for i in range(20)]
        self.editor = editor_in_insert_mode(lines=self.lines)

    def test_short_file_never_scrolls(self):
        lines = [f"L{i}" for i in range(H)]
        for cy in range(H):
            with self.subTest(cy=cy):
                self.screen = Screen()
                editor = editor_in_insert_mode(lines=lines, cy=cy)
                frame = render_frame(self.screen, editor, COLS, ROWS)
                self.assertEqual(self.screen.scroll, 0)
                self.assertEqual(frame.cursor, (cy + 1, 1))

    def test_no_scroll_while_cursor_is_on_screen(self):
        for cy in range(H):
            with self.subTest(cy=cy):
                self.editor.text.cy = cy
                frame = render_frame(self.screen, self.editor, COLS, ROWS)
                self.assertEqual(self.screen.scroll, 0)
                self.assertEqual(frame.cursor, (cy + 1, 1))

    def test_one_line_past_bottom_scrolls_by_one(self):
        self.editor.text.cy = H
        frame = render_frame(self.screen, self.editor, COLS, ROWS)
        self.assertEqual(self.screen.scroll, 1)
        self.assertEqual(frame.row(1), "L1")
        self.assertEqual(frame.row(H), f"L{H}")
        self.assertEqual(frame.cursor, (H, 1))

    def test_pressing_down_through_whole_file(self):
        for cy in range(len(self.lines)):
            with self.subTest(cy=cy):
                self.editor.text.cy = cy
                frame = render_frame(self.screen, self.editor, COLS, ROWS)
                expected_scroll = max(0, cy - (H - 1))
                self.assertEqual(self.screen.scroll, expected_scroll)
                self.assert_view_matches_scroll(frame, self.lines, W, H, expected_scroll)
                self.assertEqual(frame.cursor, (min(cy + 1, H), 1))

    def test_jump_to_last_line(self):
        self.editor.text.cy = 19
        frame = render_frame(self.screen, self.editor, COLS, ROWS)
        self.assertEqual(self.screen.scroll, 19 - (H - 1))
        self.assertEqual(frame.row(H), "L19")
        self.assertEqual(frame.cursor, (H, 1))

    def test_scrolled_view_with_cursor_in_middle_keeps_scroll(self):
        # rows 5..12 are on screen, line 8 is on screen row 4
        self.screen.scroll = 5
        self.editor.text.cy = 8
        frame = render_frame(self.screen, self.editor, COLS, ROWS)
        self.assertEqual(self.screen.scroll, 5)
        self.assertEqual(frame.row(1), "L5")
        self.assertEqual(frame.cursor, (4, 1))

    def test_scrolled_view_with_cursor_on_bottom_row_keeps_scroll(self):
        self.screen.scroll = 5
        self.editor.text.cy = 5 + H - 1
        frame = render_frame(self.screen, self.editor, COLS, ROWS)
        self.assertEqual(self.screen.scroll, 5)
        self.assertEqual(frame.cursor, (H, 1))

    def test_down_onto_wrapped_line_shows_all_of_it(self):
        # line H takes 3 screen rows (H, H+1, H+2 in the whole file)
        lines = [f"L{i}" for i in range(H)] + ["a" * 25] + ["after"] * 5
        editor = editor_in_insert_mode(lines=lines, cy=H, cx=0)
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(self.screen.scroll, 3)
        self.assertEqual(frame.row(H - 2), "a" * 10)
        self.assertEqual(frame.row(H), "a" * 5)
        self.assertEqual(frame.cursor, (H - 2, 1))

    def test_down_onto_wrapped_line_cursor_in_last_piece(self):
        lines = [f"L{i}" for i in range(H)] + ["a" * 25] + ["after"] * 5
        editor = editor_in_insert_mode(lines=lines, cy=H, cx=22)
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(frame.cursor, (H, 3))

    def test_down_from_wrapped_line_to_next_line(self):
        lines = [f"L{i}" for i in range(H)] + ["a" * 25] + ["after"] * 5
        editor = editor_in_insert_mode(lines=lines, cy=H, cx=0)
        render_frame(self.screen, editor, COLS, ROWS)
        editor.text.cy = H + 1
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(self.screen.scroll, 4)
        self.assertEqual(frame.row(H), "after")
        self.assertEqual(frame.cursor, (H, 1))


# ---------------------------------------------------------------------------
# Scrolling up
# ---------------------------------------------------------------------------

class TestScrollUp(RenderCase):
    def setUp(self):
        super().setUp()
        self.lines = [f"L{i}" for i in range(20)]
        self.editor = editor_in_insert_mode(lines=self.lines)

    def test_up_past_top_scrolls_by_one(self):
        self.screen.scroll = 5
        self.editor.text.cy = 4
        frame = render_frame(self.screen, self.editor, COLS, ROWS)
        self.assertEqual(self.screen.scroll, 4)
        self.assertEqual(frame.row(1), "L4")
        self.assertEqual(frame.cursor, (1, 1))

    def test_up_to_first_line(self):
        self.screen.scroll = 1
        self.editor.text.cy = 0
        frame = render_frame(self.screen, self.editor, COLS, ROWS)
        self.assertEqual(self.screen.scroll, 0)
        self.assertEqual(frame.row(1), "L0")
        self.assertEqual(frame.cursor, (1, 1))

    def test_up_within_screen_keeps_scroll(self):
        self.screen.scroll = 5
        self.editor.text.cy = 6
        frame = render_frame(self.screen, self.editor, COLS, ROWS)
        self.assertEqual(self.screen.scroll, 5)
        self.assertEqual(frame.cursor, (2, 1))

    def test_up_onto_top_row_keeps_scroll(self):
        self.screen.scroll = 5
        self.editor.text.cy = 5
        frame = render_frame(self.screen, self.editor, COLS, ROWS)
        self.assertEqual(self.screen.scroll, 5)
        self.assertEqual(frame.cursor, (1, 1))

    def test_pressing_up_through_whole_file_from_the_bottom(self):
        last = len(self.lines) - 1
        self.editor.text.cy = last
        render_frame(self.screen, self.editor, COLS, ROWS)
        top = self.screen.scroll

        for cy in range(last, -1, -1):
            with self.subTest(cy=cy):
                self.editor.text.cy = cy
                frame = render_frame(self.screen, self.editor, COLS, ROWS)
                top = min(top, cy)
                self.assertEqual(self.screen.scroll, top)
                self.assert_view_matches_scroll(frame, self.lines, W, H, top)
                self.assertEqual(frame.cursor, (cy - top + 1, 1))

    def test_jump_far_above_the_screen(self):
        # cursor jumps from the bottom of the file to line 2 in one step
        self.screen.scroll = 12
        self.editor.text.cy = 2
        frame = render_frame(self.screen, self.editor, COLS, ROWS)
        self.assertEqual(frame.row(1), "L2")
        self.assertEqual(frame.cursor, (1, 1))
        self.assertEqual(self.screen.scroll, 2)

    def test_up_onto_two_row_line(self):
        lines = ["L0", "b" * 15] + [f"L{i}" for i in range(2, 20)]
        editor = editor_in_insert_mode(lines=lines, cy=2, cx=0)
        self.screen.scroll = 3  # line 2 on top
        editor.text.cy = 1
        editor.text.cx = 0
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(frame.row(1), "b" * 10)
        self.assertEqual(frame.cursor, (1, 1))
        self.assertEqual(self.screen.scroll, 1)


# ---------------------------------------------------------------------------
# Lines taller than the screen
# ---------------------------------------------------------------------------

class TestLineTallerThanScreen(RenderCase):
    # one line of 100 chars -> 10 screen rows, but only 8 text rows
    def setUp(self):
        super().setUp()
        self.lines = make_lines([100])

    def test_start_of_line_is_visible(self):
        editor = editor_in_insert_mode(lines=self.lines, cy=0, cx=0)
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assert_cursor_on_char(frame, self.lines, 0, 0, W, H)
        self.assertEqual(frame.cursor, (1, 1))
        self.assertEqual(self.screen.scroll, 0)

    def test_every_position_has_cursor_on_its_character(self):
        for cx in range(0, 100, 7):
            with self.subTest(cx=cx):
                self.screen = Screen()
                editor = editor_in_insert_mode(lines=self.lines, cy=0, cx=cx)
                frame = render_frame(self.screen, editor, COLS, ROWS)
                self.assert_cursor_on_char(frame, self.lines, 0, cx, W, H)
                self.assert_view_matches_scroll(frame, self.lines, W, H, self.screen.scroll)


# ---------------------------------------------------------------------------
# Terminal resize (scroll left over from a different size)
# ---------------------------------------------------------------------------

class TestResize(RenderCase):
    def test_terminal_shrinks_cursor_stays_visible(self):
        lines = [f"L{i}" for i in range(20)]
        editor = editor_in_insert_mode(lines=lines, cy=10)
        render_frame(self.screen, editor, 11, 22)  # 20 text rows, no scroll
        self.assertEqual(self.screen.scroll, 0)

        frame = render_frame(self.screen, editor, COLS, ROWS)  # now only 8 text rows
        self.assertEqual(self.screen.scroll, 10 - (H - 1))
        self.assertEqual(frame.row(H), "L10")
        self.assertEqual(frame.cursor, (H, 1))

    def test_terminal_grows_until_file_fits(self):
        lines = [f"L{i}" for i in range(12)]
        editor = editor_in_insert_mode(lines=lines, cy=11)
        render_frame(self.screen, editor, COLS, ROWS)
        self.assertGreater(self.screen.scroll, 0)

        frame = render_frame(self.screen, editor, 11, 30)  # 28 text rows: whole file fits
        self.assert_view_matches_scroll(frame, lines, W, 28, 0)
        self.assertEqual(frame.cursor, (12, 1))
        self.assertEqual(self.screen.scroll, 0)

    def test_stale_scroll_with_short_file(self):
        lines = ["a", "b", "c"]
        editor = editor_in_insert_mode(lines=lines, cy=0)
        self.screen.scroll = 3
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(frame.row(1), "a")
        self.assertEqual(frame.cursor, (1, 1))
        self.assertEqual(self.screen.scroll, 0)

    def test_terminal_narrows_and_line_starts_wrapping(self):
        lines = ["a" * 15, "bc"]
        editor = editor_in_insert_mode(lines=lines, cy=1, cx=1)
        self.assertEqual(render_frame(self.screen, editor, 30, ROWS).cursor, (2, 2))

        frame = render_frame(self.screen, editor, COLS, ROWS)  # width 10: line 0 now takes 2 rows
        self.assertEqual(frame.cursor, (3, 2))
        self.assertEqual(self.screen.scroll, 0)


# ---------------------------------------------------------------------------
# Walking through a mixed file: cursor always on the right character
# ---------------------------------------------------------------------------

class TestWalkThroughFile(RenderCase):
    LENGTHS = [3, 0, 25, 5, 12, 0, 30, 1, 9, 10, 11, 4, 0, 22, 7, 2, 15, 6, 8, 3]

    def walk(self, cols, rows, cx_for):
        width, height = cols - 1, rows - 2
        lines = make_lines(self.LENGTHS)
        editor = editor_in_insert_mode(lines=lines)
        order = list(range(len(lines))) + list(range(len(lines) - 2, -1, -1))

        # stops at the first wrong step: once the view is off, later steps say nothing new
        for step, cy in enumerate(order):
            cx = cx_for(lines[cy])
            editor.text.cy = cy
            editor.text.cx = cx
            frame = render_frame(self.screen, editor, cols, rows)
            try:
                self.assert_cursor_on_char(frame, lines, cy, cx, width, height)
                self.assert_view_matches_scroll(frame, lines, width, height, self.screen.scroll)
            except AssertionError as error:
                direction = "down" if step < len(lines) else "up"
                self.fail(f"step {step} (moving {direction}) cy={cy} cx={cx} "
                          f"scroll={self.screen.scroll} cursor={frame.cursor}: {error}")

    def test_down_then_up_at_line_start(self):
        self.walk(COLS, ROWS, lambda line: 0)

    def test_down_then_up_at_line_end(self):
        self.walk(COLS, ROWS, lambda line: max(0, len(line) - 1))

    def test_down_then_up_in_middle_of_line(self):
        self.walk(COLS, ROWS, lambda line: len(line) // 2)

    def test_tall_screen_where_nothing_scrolls(self):
        self.walk(COLS, 60, lambda line: max(0, len(line) - 1))

    def test_wider_screen(self):
        self.walk(17, 9, lambda line: max(0, len(line) - 1))


# ---------------------------------------------------------------------------
# Command field and COMMAND mode
# ---------------------------------------------------------------------------

class TestCommandField(RenderCase):
    def test_last_row_is_empty_when_no_command(self):
        editor = editor_in_insert_mode(lines=["hi"], mode=Mode.COMMAND,
            command_field=make_command_field(""))
        raw = self.screen.frame(editor, COLS, ROWS)
        self.assertEqual(all_rows(raw)[ROWS], "")

    def test_last_row_shows_command(self):
        editor = editor_in_insert_mode(lines=["hi"], mode=Mode.COMMAND,
            command_field=make_command_field(":wq"))
        raw = self.screen.frame(editor, COLS, ROWS)
        self.assertEqual(all_rows(raw)[ROWS], ":wq")

    def test_long_command_is_cut_to_text_width(self):
        editor = editor_in_insert_mode(lines=["hi"], mode=Mode.COMMAND,
            command_field=make_command_field(":" + "x" * 30))
        raw = self.screen.frame(editor, COLS, ROWS)
        self.assertEqual(all_rows(raw)[ROWS], (":" + "x" * 30)[:W])

    def test_insert_mode_cursor_stays_in_text_even_with_a_command(self):
        editor = editor_in_insert_mode(lines=["hello"], cx=3, mode=Mode.INSERT,
            command_field=make_command_field(":w"))
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (1, 4))

    def test_command_mode_empty_command_cursor(self):
        editor = editor_in_insert_mode(lines=["hello"], cx=3, mode=Mode.COMMAND,
            command_field=make_command_field(""))
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (ROWS, 1))

    def test_command_mode_cursor_after_command(self):
        editor = editor_in_insert_mode(lines=["hello"], cx=3, mode=Mode.COMMAND,
            command_field=make_command_field(":wq", cursor=3))
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (ROWS, 4))

    def test_command_mode_cursor_with_long_command_stays_on_screen(self):
        editor = editor_in_insert_mode(lines=["hello"], mode=Mode.COMMAND,
            command_field=make_command_field(":" + "x" * 30, cursor=31))
        row, col = render_frame(self.screen, editor, COLS, ROWS).cursor
        self.assertEqual(row, ROWS)
        self.assertLessEqual(col, COLS)

    def test_command_cursor_column_is_command_cursor_plus_one(self):
        command = ":" + "x" * (W - 1)
        for position in range(len(command) + 1):
            with self.subTest(position=position):
                self.screen = Screen()
                editor = editor_in_insert_mode(lines=["hello"], mode=Mode.COMMAND,
                    command_field=make_command_field(command, cursor=position))
                self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (ROWS, position + 1))

    def test_command_cursor_past_the_screen_is_kept_in_the_last_column(self):
        editor = editor_in_insert_mode(lines=["hello"], mode=Mode.COMMAND,
            command_field=make_command_field(":" + "x" * 30, cursor=31))
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (ROWS, COLS))

    def test_command_mode_still_draws_text(self):
        lines = ["one", "two"]
        editor = editor_in_insert_mode(lines=lines, mode=Mode.COMMAND,
            command_field=make_command_field(":q"))
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assert_view_matches_scroll(frame, lines, W, H, 0)

    def test_command_mode_still_scrolls_to_cursor_line(self):
        lines = [f"L{i}" for i in range(20)]
        editor = editor_in_insert_mode(lines=lines, cy=15, mode=Mode.COMMAND,
            command_field=make_command_field(":"))
        frame = render_frame(self.screen, editor, COLS, ROWS)
        self.assertEqual(self.screen.scroll, 15 - (H - 1))
        self.assertEqual(frame.row(H), "L15")


class TestModesOnScreen(RenderCase):
    def test_initial_state_is_command_mode_with_cursor_in_command_field(self):
        editor = Editor(Text(["hello", "world"]), save=lambda lines: True)
        raw = self.screen.frame(editor, COLS, ROWS)
        self.assertEqual(all_rows(raw)[ROWS], "")
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (ROWS, 1))

    def test_insert_mode_command_field_shows_insert(self):
        editor = editor_in_insert_mode(lines=["hello"], mode=Mode.INSERT)
        raw = self.screen.frame(editor, 40, ROWS)
        self.assertEqual(all_rows(raw)[ROWS], "-- INSERT --")

    def test_insert_mode_shows_insert_not_the_command_text(self):
        editor = editor_in_insert_mode(lines=["hello"], mode=Mode.INSERT,
            command_field=make_command_field(":w", cursor=2))
        raw = self.screen.frame(editor, 40, ROWS)
        self.assertEqual(all_rows(raw)[ROWS], "-- INSERT --")

    def test_insert_is_cut_to_text_width(self):
        editor = editor_in_insert_mode(lines=["hello"], mode=Mode.INSERT)
        raw = self.screen.frame(editor, COLS, ROWS)
        self.assertEqual(all_rows(raw)[ROWS], "-- INSERT ")

    def test_insert_mode_cursor_is_on_the_cursor(self):
        editor = editor_in_insert_mode(lines=["hello", "world"], cy=1, cx=2, mode=Mode.INSERT)
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (2, 3))

    def test_command_mode_cursor_is_on_the_command_cursor(self):
        editor = editor_in_insert_mode(lines=["hello"], cx=4, mode=Mode.COMMAND,
            command_field=make_command_field(":wq", cursor=1))
        self.assertEqual(render_frame(self.screen, editor, COLS, ROWS).cursor, (ROWS, 2))

# ---------------------------------------------------------------------------
# State changes and repeat renders
# ---------------------------------------------------------------------------

class TestStateAndRepeatRenders(RenderCase):
    SCENARIOS = {
        "top of short file": dict(lines=["a", "b"], cy=0, cx=0, scroll=0),
        "scrolled down": dict(lines=[f"L{i}" for i in range(20)], cy=15, cx=0, scroll=0),
        "scrolled up": dict(lines=[f"L{i}" for i in range(20)], cy=4, cx=0, scroll=5),
        "wrapped line": dict(lines=["a" * 25, "b"], cy=0, cx=12, scroll=0),
        "up onto wrapped line": dict(lines=["a" * 25] + ["L"] * 20, cy=0, cx=0, scroll=3),
        "tall line": dict(lines=["a" * 100], cy=0, cx=55, scroll=0),
    }

    def test_only_scroll_is_changed(self):
        for name, scenario in self.SCENARIOS.items():
            with self.subTest(name):
                scenario = copy.deepcopy(scenario)
                self.screen = Screen(scroll=scenario.pop("scroll"))
                editor = editor_in_insert_mode(**scenario)
                before = copy.deepcopy(vars(editor))
                render_frame(self.screen, editor, COLS, ROWS)
                self.assertEqual(vars(editor), before)

    def test_scroll_is_never_negative(self):
        for name, scenario in self.SCENARIOS.items():
            with self.subTest(name):
                scenario = copy.deepcopy(scenario)
                self.screen = Screen(scroll=scenario.pop("scroll"))
                editor = editor_in_insert_mode(**scenario)
                render_frame(self.screen, editor, COLS, ROWS)
                self.assertGreaterEqual(self.screen.scroll, 0)

    def test_rendering_twice_gives_the_same_screen(self):
        for name, scenario in self.SCENARIOS.items():
            with self.subTest(name):
                scenario = copy.deepcopy(scenario)
                self.screen = Screen(scroll=scenario.pop("scroll"))
                editor = editor_in_insert_mode(**scenario)
                first = render_frame(self.screen, editor, COLS, ROWS)
                first_scroll = self.screen.scroll
                second = render_frame(self.screen, editor, COLS, ROWS)
                self.assertEqual(second.raw, first.raw)
                self.assertEqual(self.screen.scroll, first_scroll)


if __name__ == "__main__":
    unittest.main()
