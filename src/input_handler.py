import codecs
import os
import sys

from enum import Enum
from state import Mode, state


class ArrowKey(Enum):
    UP = 0
    DOWN = 1
    RIGHT = 2
    LEFT = 3


# keeps an incomplete UTF-8 sequence at the end of one read for the next read
utf8_decoder = codecs.getincrementaldecoder("utf-8")(errors="ignore")

ESC = "\x1b"
# Enter, Backspace, Tab, Ctrl+C as they arrive in raw mode
KEPT_CONTROL_CHARS = ("\r", "\x7f", "\t", "\x03")
ARROW_KEYS = {"A": ArrowKey.UP, "B": ArrowKey.DOWN, "C": ArrowKey.RIGHT, "D": ArrowKey.LEFT}


def input_handler(file_descriptor: int):
    # one read per ready event; a paste can bring several keys at once
    data = os.read(file_descriptor, 1024)

    for key in decode_keys(utf8_decoder.decode(data)):
        if key == "\x03":  # Ctrl+C: quit without saving
            sys.exit(0)

        if state["mode"] is Mode.COMMAND:
            handle_command_mode_key(key)
        else:
            handle_insert_mode_key(key)


def handle_command_mode_key(key):
    if key == "i":  # Action: switch to INSERT mode
        state["mode"] = Mode.INSERT
        state["needs_redraw"] = True


def handle_insert_mode_key(key):
    if key == ESC:  # Action: switch to COMMAND mode
        state["mode"] = Mode.COMMAND
        state["needs_redraw"] = True
    elif isinstance(key, ArrowKey):
        move_cursor(key)
        state["needs_redraw"] = True


def decode_keys(text: str) -> list:
    """
    Split the text of one read into keys, in order. A key is an ArrowKey or a
    one-character string. A lone "\x1b" at the end of the text is a bare Esc.
    Other escape sequences (Delete, Home, End, ...) and control characters
    other than Enter, Backspace, Tab and Ctrl+C are dropped.
    """
    keys = []
    i = 0
    while i < len(text):
        char = text[i]

        if char != ESC:
            if char.isprintable() or char in KEPT_CONTROL_CHARS:
                keys.append(char)
            i += 1
            continue

        if i + 1 == len(text):  # nothing after ESC in this read: bare Esc
            keys.append(ESC)
            i += 1
            continue

        if text[i + 1] == "[":  # CSI: ESC [ <parameters> <final byte>
            j = i + 2
            while j < len(text) and not "\x40" <= text[j] <= "\x7e":
                j += 1
            if j == i + 2 and j < len(text) and text[j] in ARROW_KEYS:
                keys.append(ARROW_KEYS[text[j]])
            i = j + 1
            continue

        if text[i + 1] == "O":  # SS3: ESC O <one character>
            i += 3
            continue

        i += 2  # ESC + one character (Alt+key)

    return keys


def move_cursor(pressed_key: ArrowKey):
    total_lines = len(state["lines"])
    if total_lines == 0:
        return

    y_last_index = total_lines - 1
    current_line_length = len(state["lines"][state["cy"]])
    x_last_index = current_line_length - 1 if current_line_length != 0 else 0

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
