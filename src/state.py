from enum import Enum

from text import Text


class Mode(Enum):
    INSERT = 0
    COMMAND = 1


state = {
    "file_path": "",
    "mode": Mode.COMMAND,
    "text": Text(),  # the Lines of the file and the Cursor in them
    "command": "",
    "command_cursor": 0,  # Command cursor location in the Command field (0-based)
    "scroll": 0,
    "needs_redraw": False
}
