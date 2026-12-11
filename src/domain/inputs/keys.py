from dataclasses import dataclass
from enum import Enum


class ArrowKey(Enum):
    UP = 0
    DOWN = 1
    RIGHT = 2
    LEFT = 3


@dataclass(frozen=True)
class Resized:
    cols: int
    rows: int


# an arrow or a one-character string
Key = ArrowKey | str
Input = Key | Resized

# keys as they arrive in raw mode
ESC = "\x1b"
ENTER = "\r"
BACKSPACE = "\x7f"
TAB = "\t"
CTRL_C = "\x03"
SPECIAL_KEYS = (ESC, ENTER, BACKSPACE, TAB, CTRL_C)
