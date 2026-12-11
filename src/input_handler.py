import sys
import unicodedata

from data import opened_file
from domain.keys import BACKSPACE, CTRL_C, ENTER, ESC, TAB, ArrowKey, KeyDecoder
from state import Mode, state
from domain.text import Text


# keeps an incomplete UTF-8 character at the end of one read for the next read
key_decoder = KeyDecoder()


def handle_keys(data: bytes):
    # the bytes of one read; a paste can bring several keys at once
    for key in key_decoder.feed(data):
        if key == CTRL_C:  # quit without saving
            sys.exit(0)

        if state["mode"] is Mode.COMMAND:
            changed = handle_command_mode_key(key)
        else:
            changed = handle_insert_mode_key(key)

        if changed:
            state["needs_redraw"] = True


def handle_command_mode_key(key) -> bool:
    """Handle one key in COMMAND mode; True if the screen must be redrawn."""
    if key == "i":  # Action: switch to INSERT mode
        clear_command_field()
        state["mode"] = Mode.INSERT
    elif isinstance(key, ArrowKey):
        # the Command field is a single Row: Up and Down do nothing
        if key not in (ArrowKey.LEFT, ArrowKey.RIGHT):
            return False
        move_command_cursor(key)
    elif key == ENTER:  # run the Command, then clear the Command field
        command = state["command"]
        clear_command_field()
        run_command(command)
    elif key == BACKSPACE:
        delete_from_command_field()
    elif is_typeable(key):
        insert_into_command_field(key)
    else:
        return False
    return True


def is_typeable(char):
    # printable and one column wide; wide characters (CJK, emoji) are refused.
    # Close to, but not the same as, the rule for opening a file: see
    # opened_file._refusal_for
    return char.isprintable() and unicodedata.east_asian_width(char) not in ("W", "F")


def run_command(command):
    # any other text does nothing; the caller has already cleared the Command field
    if command in (":w", ":wq"):
        opened_file.save(state["file_path"], state["text"].lines)
    if command in (":q", ":wq"):
        sys.exit(0)  # quit; main restores the terminal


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


def handle_insert_mode_key(key) -> bool:
    """Handle one key in INSERT mode; True if the screen must be redrawn."""
    if key == ESC:  # Action: switch to COMMAND mode
        state["mode"] = Mode.COMMAND
    elif isinstance(key, ArrowKey):
        move_cursor(state["text"], key)
    elif key == TAB:  # 4 spaces, no tab characters in the file
        state["text"].insert("    ")
    elif key == ENTER:
        state["text"].split_line()
    elif key == BACKSPACE:
        state["text"].delete_before_cursor()
    elif is_typeable(key):
        state["text"].insert(key)
    else:
        return False
    return True


def move_cursor(text: Text, pressed_key: ArrowKey):
    match pressed_key:
        case ArrowKey.RIGHT:
            text.move_right()
        case ArrowKey.LEFT:
            text.move_left()
        case ArrowKey.DOWN:
            text.move_down()
        case ArrowKey.UP:
            text.move_up()
