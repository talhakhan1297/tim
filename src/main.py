import os
import signal
import sys
import termios
import tty

from enum import Enum

fd = sys.stdin.fileno()
old = termios.tcgetattr(fd)


class Mode(Enum):
    INSERT = 0
    COMMAND = 1


current_mode: Mode = Mode.COMMAND
entered_command: str = ""
cursor_position: tuple[int, int] = (1, 1)  # (row, col)


def main():
    handle_args()

    try:
        setup_editor()

        # with open(filepath, "r") as file:
        #     from_file_contents = file.read()
        # lines = from_file_contents.splitlines()
        # for line_index in range(len(lines)):
        #     line = lines[line_index]
        #     for char_index in range(len(line)):
        #         char = line[char_index]
        #         sys.stdout.write(f"\x1b[{line_index + 1};{char_index + 1}H")
        #         sys.stdout.write(char)
        #         sys.stdout.flush()

        while True:
            key = sys.stdin.read(1)
            if key == "q":
                break

            if key == "i" and current_mode != Mode.INSERT:
                enter_insert_mode()
                continue

            if str.isprintable(key):
                # TODO: Handle backspace, tab and enter
                sys.stdout.write(key)
                sys.stdout.flush()
                update_cursor_position()

    finally:
        clean_and_exit()


def handle_args():
    args = sys.argv
    filepath = args[1]

    if not os.path.exists(filepath):
        print("[ERROR] File doesn't exist")
        sys.exit(1)


def setup_editor():
    tty.setraw(fd)
    sys.stdout.write("\x1b[?1049h")   # enter alternate screen
    sys.stdout.write("\x1b[2J")       # clear screen
    sys.stdout.flush()
    size = os.get_terminal_size()

    draw_command_field(size)
    enter_command_mode(size.lines)

    signal.signal(signal.SIGWINCH, on_resize)


def clean_and_exit():
    termios.tcsetattr(fd, termios.TCSADRAIN, old)
    sys.stdout.write("\x1b[?1049l")   # exit alternate screen
    sys.stdout.write("\x1b[?25h")   # reset cursor
    sys.stdout.flush()


def on_resize(signum, frame):
    size = os.get_terminal_size()
    sys.stdout.write("\x1b[2J\x1b[H")       # clear screen
    sys.stdout.flush()

    previous_cursor_position = cursor_position  # TODO:
    draw_command_field(size)
    set_cursor_position(previous_cursor_position)


def draw_command_field(size):
    # move cursor to second last line and write underscores till width
    height = size.lines
    width = size.columns
    set_cursor_position((height - 1, 1))
    # sys.stdout.write("\x1b[2K")
    sys.stdout.flush()

    sys.stdout.write("_" * (width - 1))
    sys.stdout.flush()


def enter_command_mode(height: int):
    # move cursor to command field
    global current_mode
    current_mode = Mode.COMMAND
    set_cursor_position((height, 1))
    sys.stdout.flush()


def enter_insert_mode():
    # move cursor to edit field (1, 1)
    global current_mode
    current_mode = Mode.INSERT
    set_cursor_position((1, 1))
    sys.stdout.flush()


def set_cursor_position(position: tuple[int, int]):
    global cursor_position
    row = position[0]
    col = position[1]
    cursor_position = (row, col)
    sys.stdout.write(f"\x1b[{row};{col}H")
    sys.stdout.flush()


def update_cursor_position():
    sys.stdout.write("\x1b[6n")
    sys.stdout.flush()

    response = ""
    while True:
        ch = sys.stdin.read(1)
        response += ch
        if ch == "R":
            break

    # response looks like "\x1b[12;5R"
    row, col = response[2:-1].split(";")
    global cursor_position
    cursor_position = (int(row), int(col))


main()
