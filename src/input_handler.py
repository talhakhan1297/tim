import os
import sys
from enum import Enum

from state import state


class ArrowKey(Enum):
    UP = 0
    DOWN = 1
    RIGHT = 2
    LEFT = 2


def input_handler(file_descriptor: int):
    key = os.read(file_descriptor, 1).decode()

    if key == "q":
        sys.exit(0)
    if key == "\x1b":
        arrow_key = os.read(file_descriptor, 2).decode()
        if arrow_key == "[A":  # up arrow
            move_cursor(ArrowKey.UP)
        if arrow_key == "[B":  # down arrow
            move_cursor(ArrowKey.DOWN)
        if arrow_key == "[C":  # right arrow
            move_cursor(ArrowKey.RIGHT)
        if arrow_key == "[D":  # left arrow
            move_cursor(ArrowKey.LEFT)

        state["needs_redraw"] = True

        # if key == "i" and current_mode != Mode.INSERT:
        #     enter_insert_mode()
        #     continue

        # if str.isprintable(key):
        #     # TODO: Handle backspace, tab and enter, arrow keys
        #     sys.stdout.write(key)
        #     sys.stdout.flush()


def move_cursor(pressed_key: ArrowKey):
    total_lines = len(state["lines"])
    y_last_index = total_lines - 1
    current_line_length = len(state["lines"][state["cy"]])
    x_last_index = current_line_length - 1 if current_line_length != 0 else 0

    if total_lines == 0:
        return

    match(pressed_key):
        case ArrowKey.RIGHT:
            if state["cy"] == y_last_index and state["cx"] == x_last_index:
                return

            if state["cx"] < x_last_index:
                state["cx"] += 1
                return

            state["cy"] += 1
            state["cx"] = 0

        case ArrowKey.DOWN:
            if state["cy"] == y_last_index:
                return

            state["cy"] += 1
            new_line_length = len(state["lines"][state["cy"]])
            new_line_last_index = new_line_length - 1 if new_line_length != 0 else 0
            state["cx"] = min(state["cx"], new_line_last_index)

        case ArrowKey.UP:
            if state["cy"] == 0:
                return

            state["cy"] -= 1
            new_line_length = len(state["lines"][state["cy"]])
            new_line_last_index = new_line_length - 1 if new_line_length != 0 else 0
            state["cx"] = min(state["cx"], new_line_last_index)

        case ArrowKey.LEFT:
            if state["cy"] == 0 and state["cx"] == 0:
                return

            if state["cx"] > 0:
                state["cx"] -= 1
                return

            state["cy"] -= 1
            new_line_length = len(state["lines"][state["cy"]])
            new_line_last_index = new_line_length - 1 if new_line_length != 0 else 0
            state["cx"] = new_line_last_index
