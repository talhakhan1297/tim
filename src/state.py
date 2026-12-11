from enum import Enum
from typing import TypedDict

from domain.text import Text


class Mode(Enum):
    INSERT = 0
    COMMAND = 1


class State(TypedDict):
    file_path: str
    mode: Mode
    text: Text  # the Lines of the file and the Cursor in them
    command: str
    command_cursor: int  # Command cursor location in the Command field (0-based)
    scroll: int
    needs_redraw: bool


state: State = {
    "file_path": "",
    "mode": Mode.COMMAND,
    "text": Text(),
    "command": "",
    "command_cursor": 0,
    "scroll": 0,
    "needs_redraw": False
}
