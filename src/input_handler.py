import codecs
import os
import sys
import unicodedata

from enum import Enum
from state import Mode, state


class ArrowKey(Enum):
    UP = 0
    DOWN = 1
    RIGHT = 2
    LEFT = 3


# keeps an incomplete UTF-8 sequence at the end of one read for the next read
utf8_decoder = codecs.getincrementaldecoder("utf-8")(errors="ignore")

# keys as they arrive in raw mode
ESC = "\x1b"
ENTER = "\r"
BACKSPACE = "\x7f"
TAB = "\t"
CTRL_C = "\x03"
KEPT_CONTROL_CHARS = (ENTER, BACKSPACE, TAB, CTRL_C)
ARROW_KEYS = {"A": ArrowKey.UP, "B": ArrowKey.DOWN, "C": ArrowKey.RIGHT, "D": ArrowKey.LEFT}


def input_handler(file_descriptor: int):
    # one read per ready event; a paste can bring several keys at once
    data = os.read(file_descriptor, 1024)

    for key in decode_keys(utf8_decoder.decode(data)):
        if key == CTRL_C:  # quit without saving
            sys.exit(0)

        if state["mode"] is Mode.COMMAND:
            handle_command_mode_key(key)
        else:
            handle_insert_mode_key(key)


def handle_command_mode_key(key):
    if key == "i":  # Action: switch to INSERT mode
        clear_command_field()
        state["mode"] = Mode.INSERT
        state["needs_redraw"] = True
    elif isinstance(key, ArrowKey):
        # the Command field is a single Row: Up and Down do nothing
        if key in (ArrowKey.LEFT, ArrowKey.RIGHT):
            move_command_cursor(key)
            state["needs_redraw"] = True
    elif key == ENTER:  # run the Command, then clear the Command field
        command = state["command"]
        clear_command_field()
        state["needs_redraw"] = True
        run_command(command)
    elif key == BACKSPACE:
        delete_from_command_field()
        state["needs_redraw"] = True
    elif is_typeable(key):
        insert_into_command_field(key)
        state["needs_redraw"] = True


def is_typeable(char):
    # printable and one column wide; wide characters (CJK, emoji) are refused,
    # the same rule used when opening a file
    return char.isprintable() and unicodedata.east_asian_width(char) not in ("W", "F")


def run_command(command):
    # any other text does nothing; the caller has already cleared the Command field
    if command in (":w", ":wq"):
        save_file()
    if command in (":q", ":wq"):
        sys.exit(0)  # quit; main restores the terminal


def save_file():
    # the Lines joined by newlines, with no newline added at the end
    with open(state["file_path"], "w") as file:
        file.write("\n".join(state["lines"]))


def clear_command_field():
    state["command"] = ""
    state["command_cursor"] = 0


def insert_into_command_field(char):
    command, position = state["command"], state["command_cursor"]
    state["command"] = command[:position] + char + command[position:]
    state["command_cursor"] = position + 1


def move_command_cursor(pressed_key: ArrowKey):
    # the Command field is a single Row: Up and Down do nothing
    if pressed_key is ArrowKey.LEFT:
        state["command_cursor"] = max(0, state["command_cursor"] - 1)
    elif pressed_key is ArrowKey.RIGHT:
        state["command_cursor"] = min(len(state["command"]), state["command_cursor"] + 1)


def delete_from_command_field():
    command, position = state["command"], state["command_cursor"]
    if position == 0:
        return
    state["command"] = command[:position - 1] + command[position:]
    state["command_cursor"] = position - 1


def handle_insert_mode_key(key):
    if key == ESC:  # Action: switch to COMMAND mode
        state["mode"] = Mode.COMMAND
        state["needs_redraw"] = True
    elif isinstance(key, ArrowKey):
        move_cursor(key)
        state["needs_redraw"] = True
    elif key == TAB:  # 4 spaces, no tab characters in the file
        insert_into_line("    ")
        state["needs_redraw"] = True
    elif key == ENTER:
        split_line()
        state["needs_redraw"] = True
    elif key == BACKSPACE:
        delete_from_line()
        state["needs_redraw"] = True
    elif is_typeable(key):
        insert_into_line(key)
        state["needs_redraw"] = True


def delete_from_line():
    cy, cx = state["cy"], state["cx"]
    line = state["lines"][cy]

    if cx > 0:  # delete the character before the Cursor
        state["lines"][cy] = line[:cx - 1] + line[cx:]
        state["cx"] = cx - 1
        return

    if cy == 0:  # start of the first line: nothing before it
        return

    # start of a line: join it onto the end of the previous line
    previous_line = state["lines"][cy - 1]
    state["lines"][cy - 1:cy + 1] = [previous_line + line]
    state["cy"], state["cx"] = cy - 1, len(previous_line)


def split_line():
    # the text after the Cursor becomes a new line below; the Cursor goes to its start
    cy, cx = state["cy"], state["cx"]
    line = state["lines"][cy]
    state["lines"][cy:cy + 1] = [line[:cx], line[cx:]]
    state["cy"], state["cx"] = cy + 1, 0


def insert_into_line(text):
    line, position = state["lines"][state["cy"]], state["cx"]
    state["lines"][state["cy"]] = line[:position] + text + line[position:]
    state["cx"] = position + len(text)


def decode_keys(text: str) -> list:
    """
    Split the text of one read into keys, in order. A key is an ArrowKey or a
    one-character string. "\x1b" is a bare Esc when it is the last character
    of the text or is followed by anything other than "[" (CSI) or "O" (SS3);
    the character after it is then decoded as a key of its own. Other escape
    sequences (Delete, Home, End, ...) and control characters other than
    Enter, Backspace, Tab and Ctrl+C are dropped.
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

        # ESC + anything else: a bare Esc, then that key decoded normally
        keys.append(ESC)
        i += 1

    return keys


def move_cursor(pressed_key: ArrowKey):
    total_lines = len(state["lines"])
    if total_lines == 0:
        return

    y_last_index = total_lines - 1
    current_line_length = len(state["lines"][state["cy"]])

    match(pressed_key):
        case ArrowKey.RIGHT:
            # the Cursor may sit one position past the last character
            if state["cy"] == y_last_index and state["cx"] == current_line_length:
                return

            if state["cx"] < current_line_length:
                state["cx"] += 1
                return

            state["cy"] += 1
            state["cx"] = 0

        case ArrowKey.DOWN:
            if state["cy"] == y_last_index:
                return

            state["cy"] += 1
            # keep the column, or go past the last character of a shorter line
            state["cx"] = min(state["cx"], len(state["lines"][state["cy"]]))

        case ArrowKey.UP:
            if state["cy"] == 0:
                return

            state["cy"] -= 1
            # keep the column, or go past the last character of a shorter line
            state["cx"] = min(state["cx"], len(state["lines"][state["cy"]]))

        case ArrowKey.LEFT:
            if state["cy"] == 0 and state["cx"] == 0:
                return

            if state["cx"] > 0:
                state["cx"] -= 1
                return

            # to the end of the previous line, past its last character
            state["cy"] -= 1
            state["cx"] = len(state["lines"][state["cy"]])
