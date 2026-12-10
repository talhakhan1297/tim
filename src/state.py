from enum import Enum


class Mode(Enum):
    INSERT = 0
    COMMAND = 1


state = {
    "file_path": "",
    "mode": Mode.INSERT,  # default must be command
    "lines": [""],  # file contents split in lines
    "cy": 0, "cx": 0,  # cursor location in lines list (0-based)
    "command": "",
    "scroll": 0,
    "needs_redraw": False
}
