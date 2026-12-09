from enum import Enum


class Mode(Enum):
    INSERT = 0
    COMMAND = 1


class ArrowKey(Enum):
    UP = 0
    DOWN = 1
    RIGHT = 2
    LEFT = 2


state = {
    "file_path": "",
    "mode": Mode.COMMAND,
    "lines": [""],  # file contents split in lines
    "cy": 0, "cx": 0,  # cursor location in lines list (0-based)
    "command": "",
    "needs_redraw": False
}
