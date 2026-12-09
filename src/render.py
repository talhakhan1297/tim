import os
import sys

from state import Mode, state


def render():
    total_cols, total_rows = os.get_terminal_size()

    # hide cursor, move cursor to top left (1, 1)
    terminal_commands = ["\x1b[?25l", "\x1b[H"]

    # total text rows are 2 less, last 2 are for command field
    usable_text_rows = total_rows - 2

    # total text cols are 1 less, to stay off the last column (pending wrap)
    useable_text_cols = total_cols - 1

    visible_lines = []

    if total_cols < 2 or total_rows < 3:
        sys.stdout.write("\x1b[2J\x1b[H")
        sys.stdout.flush()
        return

    for line in state["lines"]:
        if len(visible_lines) >= usable_text_rows:
            visible_lines = visible_lines[:usable_text_rows]
            break
        wrapped_lines = wrap(line, useable_text_cols)
        visible_lines.extend(wrapped_lines)

    for i in range(usable_text_rows):
        # set cursor to each index+1 and clears that whole row
        terminal_commands.append(f"\x1b[{i+1};1H\x1b[2K")

        if i < len(visible_lines):
            terminal_commands.append(visible_lines[i])

    # Moves to second last row. Clears row. Write cols - 1 underscores.
    terminal_commands.append(
        f"\x1b[{total_rows-1};1H\x1b[2K" + "_" * useable_text_cols
    )
    # Moves to last row. Clears row. Write command from state.
    terminal_commands.append(
        f"\x1b[{total_rows};1H\x1b[2K" + state["command"][:useable_text_cols]
    )

    # # Works out where the cursor should end up in command/insert mode.
    terminal_row = 0
    terminal_col = 0

    if state["mode"] is Mode.COMMAND:
        terminal_row = total_rows,
        terminal_col = min(total_cols, len(state["command"]) + 1)

    elif state["mode"] is Mode.INSERT:
        terminal_row = min(state["cy"] + 1, usable_text_rows)
        terminal_col = min(state["cx"] + 1, useable_text_cols)

    # Moves to cursor to decide place and shows it.
    terminal_commands.append(f"\x1b[{terminal_row};{terminal_col}H\x1b[?25h")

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
