from dataclasses import dataclass

from domain.editor import Editor, Mode
from domain.text import Text


@dataclass
class View:
    """What one frame shows, worked out from the Editor and the terminal size."""

    rows: list[str]  # the Rows of text shown, top to bottom
    terminal_cursor: tuple[int, int]  # where the terminal's cursor goes, 1-based (row, col)
    command_field: str  # what the Command field Row shows, cut to the text width
    text_width: int  # how many columns a Row of text uses


def compute_view(editor: Editor, total_cols: int, total_rows: int, scroll: int) -> tuple[View | None, int]:
    """
    The View of `editor` on a terminal of total_cols x total_rows, starting
    from `scroll`, and the Scroll that View is shown at. No View (and the same
    Scroll) when the terminal is too small to draw on.
    """
    if total_cols < 2 or total_rows < 3:
        return None, scroll

    # stay off the last column, so the terminal never wraps a Row on its own
    text_width = total_cols - 1
    # the last 2 Rows are the separator Row and the Command field
    text_rows = total_rows - 2

    text = editor.text
    file_rows, line_start, line_end = wrap_lines(text.lines, text.cy, text_width)
    row_in_line, cursor_col = cursor_row_and_col(text, text_width)
    cursor_row = line_start + row_in_line
    scroll = clamp_scroll(scroll, len(file_rows), line_start, line_end, cursor_row, text_rows)

    if editor.mode is Mode.COMMAND:
        # the terminal cursor sits on the Command cursor, kept on the screen
        terminal_cursor = (total_rows, min(total_cols, editor.command_field.cursor + 1))
    else:
        terminal_cursor = (cursor_row - scroll + 1, cursor_col)

    view = View(
        rows=file_rows[scroll:scroll + text_rows],
        terminal_cursor=terminal_cursor,
        command_field=command_field_text(editor)[:text_width],
        text_width=text_width,
    )
    return view, scroll


def wrap_lines(lines: list[str], cursor_line: int, width: int) -> tuple[list[str], int, int]:
    """
    Every Row of the whole file, each Line wrapped to `width`, and the first
    and last of those Rows that hold Line `cursor_line` (the Cursor's Line).
    """
    file_rows = []
    line_start = line_end = 0
    for index, line in enumerate(lines):
        if index == cursor_line:
            line_start = len(file_rows)
        file_rows.extend(wrap(line, width))
        if index == cursor_line:
            line_end = len(file_rows) - 1
    return file_rows, line_start, line_end


def cursor_row_and_col(text: Text, width: int) -> tuple[int, int]:
    """Which Row of its Line the Cursor is on (0-based), and its column on screen (1-based)."""
    row_in_line = text.cx // width
    col = text.cx % width + 1

    # Cursor past the end of a Line that exactly fills its last Row: keep it
    # on that Row, in the column just past the wrap width (the last column)
    line_length = len(text.lines[text.cy]) if text.lines else 0
    if text.cx == line_length and line_length > 0 and line_length % width == 0:
        row_in_line -= 1
        col = width + 1

    return row_in_line, col


def clamp_scroll(scroll: int, total_rows: int, line_start: int, line_end: int,
                 cursor_row: int, text_rows: int) -> int:
    """
    The Scroll closest to `scroll` that shows the whole Cursor's Line (Rows
    line_start..line_end), or at least the Cursor's Row when the Line is
    taller than the screen.
    """
    # never scroll past the end of the file (stale scroll after a resize)
    scroll = min(scroll, max(0, total_rows - text_rows))
    # Line starts above the screen: show it from its first Row
    if line_start < scroll:
        scroll = line_start
    # Line ends below the screen: scroll just enough to show its last Row
    if line_end >= scroll + text_rows:
        scroll = line_end - text_rows + 1
    # Line taller than the screen: keep at least the Cursor's Row visible
    scroll = min(scroll, cursor_row)
    scroll = max(scroll, cursor_row - text_rows + 1)
    return scroll


def command_field_text(editor: Editor) -> str:
    """What the Command field Row says: the mode in INSERT mode, otherwise the Command field."""
    if editor.mode is Mode.INSERT:
        return "-- INSERT --"
    return editor.command_field.text


def wrap(line: str, width: int) -> list[str]:
    # "hello world", 5 -> ["hello", " worl", "d"];  "" -> [""]
    if len(line) == 0:
        return [""]

    line_wraps = []

    for index in range(0, len(line), width):
        line_wraps.append(line[index:(index + width)])

    return line_wraps
