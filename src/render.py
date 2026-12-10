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

    tcursor_row = 1
    tcursor_col = 1

    scroll = state["scroll"]

    def set_scroll(value: int):
        global scroll
        scroll = value
        state["scroll"] = value

    if total_cols < 2 or total_rows < 3:
        sys.stdout.write("\x1b[2J\x1b[H")
        sys.stdout.flush()
        return

    tcursor_row_buffer = 1
    for index, line in enumerate(state["lines"]):
        wrapped_lines = wrap(line, useable_text_cols)
        visible_lines.extend(wrapped_lines)

        if index == state["cy"]:
            tcursor_row = min(usable_text_rows, tcursor_row_buffer)
            wrapped_lines_length = len(wrapped_lines) - 1
            next_scroll = tcursor_row_buffer - tcursor_row + wrapped_lines_length

            if scroll > next_scroll:
                tcursor_row = max(0, tcursor_row_buffer - scroll)
                if tcursor_row == 0:
                    set_scroll(scroll - 1)
            else:
                set_scroll(
                    tcursor_row_buffer - tcursor_row + wrapped_lines_length
                )
                tcursor_row -= wrapped_lines_length

            count = 0
            for i, wline in enumerate(wrapped_lines):
                count += len(wline)
                if count == (state["cx"] + 1):
                    tcursor_col = min(total_cols, len(wline))
                    new_row = tcursor_row + i
                    tcursor_row = min(usable_text_rows, new_row)
                    break
                elif count > (state["cx"] + 1):
                    diff = count - (state["cx"] + 1)
                    tcursor_col = min(total_cols, len(wline) - diff)
                    new_row = tcursor_row + i
                    tcursor_row = min(usable_text_rows, new_row)
                    break

        tcursor_row_buffer += len(wrapped_lines)

    if len(visible_lines) >= usable_text_rows:
        visible_line_start = scroll
        visible_line_end = usable_text_rows + scroll
        visible_lines = visible_lines[visible_line_start:visible_line_end]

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

    # Works out where the cursor should end up in command mode.
    if state["mode"] is Mode.COMMAND:
        tcursor_row = total_rows
        tcursor_col = min(total_cols, len(state["command"]) + 1)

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
