import os
import sys


def input_handler(file_descriptor: int):
    key = os.read(file_descriptor, 1).decode()

    if key == "q":
        sys.exit(0)
    if key == "\x1b":
        arrow_key = os.read(file_descriptor, 2).decode()
        if arrow_key == "[A":  # up arrow
            sys.stdout.write("up")
        if arrow_key == "[B":  # down arrow
            sys.stdout.write("down")
        if arrow_key == "[C":  # right arrow
            sys.stdout.write("right")
        if arrow_key == "[D":  # left arrow
            sys.stdout.write("left")
        sys.stdout.flush()

        # if key == "i" and current_mode != Mode.INSERT:
        #     enter_insert_mode()
        #     continue

        # if str.isprintable(key):
        #     # TODO: Handle backspace, tab and enter, arrow keys
        #     sys.stdout.write(key)
        #     sys.stdout.flush()
