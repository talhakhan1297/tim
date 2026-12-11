from enum import Enum


class Mode(Enum):
    INSERT = 0
    COMMAND = 1


state = {
    "file_path": "",
    "mode": Mode.COMMAND,
    "lines": [""],  # file contents split in lines
    "cy": 0, "cx": 0,  # cursor location in lines list (0-based)
    "command": "",
    "command_cursor": 0,  # Command cursor location in the Command field (0-based)
    "scroll": 0,
    "needs_redraw": False
}
