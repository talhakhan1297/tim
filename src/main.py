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
    size = os.get_terminal_size()

    draw_command_field(size.lines, size.columns)
    enter_command_mode(size.lines)

    signal.signal(signal.SIGWINCH, on_resize)


def clean_and_exit():
    termios.tcsetattr(fd, termios.TCSADRAIN, old)
    sys.stdout.write("\x1b[?10491")   # exit alternate screen
    sys.stdout.write("\x1b[?25h")   # reset cursor


def on_resize(signum, frame):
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
