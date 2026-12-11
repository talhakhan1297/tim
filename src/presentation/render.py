import os
import sys

from state import Mode, state


def render():
    total_cols, total_rows = os.get_terminal_size()

    # hide cursor, move cursor to top left (1, 1)
    terminal_commands = ["\x1b[?25l", "\x1b[H"]

    # total text rows are 2 less, last 2 are the separator Row and the Command field
    usable_text_rows = total_rows - 2

    # total text cols are 1 less, to stay off the last column (pending wrap)
    useable_text_cols = total_cols - 1

    # every row of the whole file, each line wrapped to the text width
    file_rows = []

    if total_cols < 2 or total_rows < 3:
        sys.stdout.write("\x1b[2J\x1b[H")
        sys.stdout.flush()
        return

    text = state["text"]

    # 0-based rows. start and end of cy's wrapped version in file_rows.
    wrapped_line_start = 0
    wrapped_line_end = 0
    for index, line in enumerate(text.lines):
        if index == text.cy:
            wrapped_line_start = len(file_rows)

        file_rows.extend(wrap(line, useable_text_cols))

        if index == text.cy:
            wrapped_line_end = len(file_rows) - 1

    # Cursor's row offset within its line and its column on screen
    cursor_row_in_line = text.cx // useable_text_cols
    tcursor_col = text.cx % useable_text_cols + 1

    # Cursor past the end of a line that exactly fills its last row: keep it
    # on that row, in the column just past the wrap width (the last column)
    cursor_line_length = len(text.lines[text.cy]) if text.lines else 0
    if (text.cx == cursor_line_length and cursor_line_length > 0
            and cursor_line_length % useable_text_cols == 0):
        cursor_row_in_line -= 1
        tcursor_col = useable_text_cols + 1

    # row in the whole wrapped file that holds the cursor
    cursor_visual = wrapped_line_start + cursor_row_in_line

    scroll = state["scroll"]
    # never scroll past the end of the file (stale scroll after a resize)
    scroll = min(scroll, max(0, len(file_rows) - usable_text_rows))
    # line starts above the screen: show it from its first row
    if wrapped_line_start < scroll:
        scroll = wrapped_line_start
    # line ends below the screen: scroll just enough to show its last row
    if wrapped_line_end >= scroll + usable_text_rows:
        scroll = wrapped_line_end - usable_text_rows + 1
    # line taller than the screen: keep at least the cursor's row visible
    scroll = min(scroll, cursor_visual)
    scroll = max(scroll, cursor_visual - usable_text_rows + 1)
    state["scroll"] = scroll

    tcursor_row = cursor_visual - scroll + 1

    shown_rows = file_rows[scroll:scroll + usable_text_rows]

    for i in range(usable_text_rows):
        # set cursor to each index+1 and clears that whole row
        terminal_commands.append(f"\x1b[{i+1};1H\x1b[2K")

        if i < len(shown_rows):
            terminal_commands.append(shown_rows[i])

    # Moves to second last row. Clears row. Write cols - 1 underscores.
    terminal_commands.append(
        f"\x1b[{total_rows-1};1H\x1b[2K" + "_" * useable_text_cols
    )
    # Moves to last row. Clears row. Writes the Command field for the mode.
    if state["mode"] is Mode.INSERT:
        command_field = "-- INSERT --"
    else:
        command_field = state["command_field"].text
    terminal_commands.append(
        f"\x1b[{total_rows};1H\x1b[2K" + command_field[:useable_text_cols]
    )

    # In COMMAND mode the terminal cursor sits on the Command cursor instead.
    if state["mode"] is Mode.COMMAND:
        tcursor_row = total_rows
        tcursor_col = min(total_cols, state["command_field"].cursor + 1)

    # Moves to cursor to decide place and shows it.
    terminal_commands.append(f"\x1b[{tcursor_row};{tcursor_col}H\x1b[?25h")

    # Write the whole list of command in one go and flushes it.
    sys.stdout.write("".join(terminal_commands))
    sys.stdout.flush()


def wrap(line: str, width: int) -> list[str]:
    # "hello world", 5 -> ["hello", " worl", "d"];  "" -> [""]
    if len(line) == 0:
        return [""]

    line_wraps = []

    for index in range(0, len(line), width):
        line_wraps.append(line[index:(index + width)])

    return line_wraps
