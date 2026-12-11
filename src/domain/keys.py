import codecs
import unicodedata

from enum import Enum


class ArrowKey(Enum):
    UP = 0
    DOWN = 1
    RIGHT = 2
    LEFT = 3


# A Key is an ArrowKey or a one-character string
Key = ArrowKey | str

# Keys as they arrive in raw mode
ESC = "\x1b"
ENTER = "\r"
BACKSPACE = "\x7f"
TAB = "\t"
CTRL_C = "\x03"
KEPT_CONTROL_CHARS = (ENTER, BACKSPACE, TAB, CTRL_C)
ARROW_KEYS = {"A": ArrowKey.UP, "B": ArrowKey.DOWN, "C": ArrowKey.RIGHT, "D": ArrowKey.LEFT}


class KeyDecoder:
    """
    Turns the bytes of each read into Keys, in order. A UTF-8 character split
    across two reads waits for the second read and comes out whole.
    """

    def __init__(self):
        self._utf8_decoder = codecs.getincrementaldecoder("utf-8")(errors="ignore")

    def feed(self, data: bytes) -> list[Key]:
        text = self._utf8_decoder.decode(data)
        keys = []
        i = 0
        while i < len(text):
            if text[i] == ESC:
                key, i = _decode_escape(text, i)
            else:
                key, i = _decode_character(text[i]), i + 1
            if key is not None:
                keys.append(key)
        return keys


def _decode_character(char: str) -> Key | None:
    # control characters (Cc) other than Enter, Backspace, Tab and Ctrl+C are
    # dropped; every other character is a Key, and the Supported character
    # rule (domain.characters) decides whether it can be typed
    if unicodedata.category(char) != "Cc" or char in KEPT_CONTROL_CHARS:
        return char
    return None


def _decode_escape(text: str, i: int) -> tuple[Key | None, int]:
    """
    Decode what starts with the ESC at text[i]; returns the Key (None if it
    is dropped) and where the next Key starts. ESC is a bare Esc when it is
    the last character of the read or is followed by anything other than "["
    (CSI) or "O" (SS3); the character after it is then a Key of its own.
    """
    after = text[i + 1:i + 2]
    if after == "[":
        return _decode_csi(text, i)
    if after == "O":
        return _skip_ss3(i)
    return ESC, i + 1


def _decode_csi(text: str, i: int) -> tuple[Key | None, int]:
    # CSI: ESC [ <parameters> <final byte>; only plain arrows are kept, so
    # Delete, Home, End, F-keys and modified arrows (Ctrl+Right) are dropped
    start = i + 2
    end = start
    while end < len(text) and not "\x40" <= text[end] <= "\x7e":
        end += 1
    if end == start and end < len(text) and text[end] in ARROW_KEYS:
        return ARROW_KEYS[text[end]], end + 1
    return None, end + 1


def _skip_ss3(i: int) -> tuple[None, int]:
    # SS3: ESC O <one character>, such as Home and End on some terminals; dropped
    return None, i + 3
