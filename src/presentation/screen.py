from dataclasses import dataclass

from domain.editor import Editor
from presentation.view import View, compute_view

HIDE_CURSOR_AND_HOME = "\x1b[?25l\x1b[H"
CLEAR_SCREEN_AND_HOME = "\x1b[2J\x1b[H"
SHOW_CURSOR = "\x1b[?25h"


@dataclass
class Screen:
    # Which Row of the wrapped Lines is at the top of the screen; kept between
    # frames so the screen only scrolls when the Cursor's Row would leave it
    scroll: int = 0

    def frame(self, editor: Editor, total_cols: int, total_rows: int) -> str:
        """The escape codes that draw `editor` on a terminal of total_cols x total_rows."""
        view, self.scroll = compute_view(editor, total_cols, total_rows, self.scroll)
        if view is None:
            # too small to draw on: just blank it
            return CLEAR_SCREEN_AND_HOME
        return draw(view, total_rows)


def draw(view: View, total_rows: int) -> str:
    """One frame: every Row cleared and rewritten, then the terminal cursor placed and shown."""
    codes = [HIDE_CURSOR_AND_HOME]

    # every Row above the separator Row and the Command field shows text (or nothing)
    for row in range(1, total_rows - 1):
        codes.append(go_to_cleared_row(row))
        if row <= len(view.rows):
            codes.append(view.rows[row - 1])

    codes.append(go_to_cleared_row(total_rows - 1) + "_" * view.text_width)
    codes.append(go_to_cleared_row(total_rows) + view.command_field)

    cursor_row, cursor_col = view.terminal_cursor
    codes.append(f"\x1b[{cursor_row};{cursor_col}H" + SHOW_CURSOR)
    return "".join(codes)


def go_to_cleared_row(row: int) -> str:
    """Move to the start of `row` and clear it."""
    return f"\x1b[{row};1H\x1b[2K"
