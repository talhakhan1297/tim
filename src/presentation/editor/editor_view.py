from domain.cursor import Cursor
from domain.text import Text
from presentation.editor.editor_state import EditorState, Mode

HIDE_CURSOR_AND_HOME = "\x1b[?25l\x1b[H"
CLEAR_SCREEN_AND_HOME = "\x1b[2J\x1b[H"
SHOW_CURSOR = "\x1b[?25h"
GO_TO_CLEARED_ROW = "\x1b[{};1H\x1b[2K"


class EditorView:
    def __init__(self, terminal):
        self._terminal = terminal

    def render(self, state: EditorState):
        self._terminal.write(frame(state))


def frame(state: EditorState) -> str:
    """The whole screen for state: every Row cleared and rewritten, then the cursor placed and shown."""
    if state.text_size is None:
        return CLEAR_SCREEN_AND_HOME
    width, height = state.text_size

    codes = [HIDE_CURSOR_AND_HOME]
    text_rows = _text_rows(state)
    for row in range(height):
        codes.append(GO_TO_CLEARED_ROW.format(row + 1))
        if row < len(text_rows):
            codes.append(text_rows[row])
    codes.append(GO_TO_CLEARED_ROW.format(height + 1) + "_" * width)
    codes.append(GO_TO_CLEARED_ROW.format(height + 2) + _bottom_row(state))

    cursor_row, cursor_col = _terminal_cursor(state)
    codes.append(f"\x1b[{cursor_row};{cursor_col}H" + SHOW_CURSOR)
    return "".join(codes)


def _text_rows(state: EditorState) -> list[str]:
    width, height = state.text_size
    return Text.wrap(state.lines, width)[state.scroll:state.scroll + height]


def _bottom_row(state: EditorState) -> str:
    width, _ = state.text_size
    if state.message:
        return state.message[:width]
    if state.mode is Mode.INSERT:
        return "-- INSERT --"[:width]
    return state.command[:width]


def _terminal_cursor(state: EditorState) -> tuple[int, int]:
    cols, rows = state.size
    if state.mode is Mode.COMMAND:
        return rows, min(cols, state.command_cursor + 1)
    width, _ = state.text_size
    row, col = Cursor.screen_position(state.lines, state.cursor, width)
    return row - state.scroll + 1, col + 1
