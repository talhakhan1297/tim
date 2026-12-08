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


def main():
    args = sys.argv
    filepath = args[1]

    if not os.path.exists(filepath):
        print("[ERROR] File doesn't exist")
        sys.exit(1)

    try:
        enable_raw_mode()
        sys.stdout.write("\x1b[?1049h")   # enter alternate screen
        sys.stdout.write("\x1b[2J")       # clear screen

        signal.signal(signal.SIGWINCH, on_resize)
        (height, width) = os.get_terminal_size()

        draw_command_field(height, width)
        enter_command_mode(height)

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

    finally:
        disable_raw_mode()


def enable_raw_mode():
    tty.setraw(fd)


def disable_raw_mode():
    termios.tcsetattr(fd, termios.TCSADRAIN, old)  # disable_raw_mode
    sys.stdout.write("\x1b[?10491")  # exit alternate screen
    sys.stdout.write("\x1b[?25h")   # reset cursor


def on_resize(_, __):
    size = os.get_terminal_size()
    height = size.lines
    width = size.columns
    draw_command_field(height, width)


def draw_command_field(height: int, width: int):
    # move cursor to second last line and write underscores till width
    sys.stdout.write(f"\x1b[{height - 1};1H")
    sys.stdout.write("_" * width)
    sys.stdout.flush()


def enter_command_mode(height):
    # move cursor to command field
    global current_mode
    current_mode = Mode.COMMAND
    sys.stdout.write(f"\x1b[{height};1H")
    sys.stdout.flush()


def enter_insert_mode():
    # move cursor to edit field (1, 1)
    global current_mode
    current_mode = Mode.INSERT
    sys.stdout.write(f"\x1b[1;1H")
    sys.stdout.flush()


main()
