from enum import Enum
from typing import TypedDict

from domain.command_field import CommandField
from domain.text import Text


class Mode(Enum):
    INSERT = 0
    COMMAND = 1


class State(TypedDict):
    file_path: str
    mode: Mode
    text: Text  # the Lines of the file and the Cursor in them
    command_field: CommandField  # the Command field and the Command cursor in it
    scroll: int
    needs_redraw: bool


state: State = {
    "file_path": "",
    "mode": Mode.COMMAND,
    "text": Text(),
    "command_field": CommandField(),
    "scroll": 0,
    "needs_redraw": False
}
