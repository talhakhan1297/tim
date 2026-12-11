from dataclasses import dataclass
from enum import Enum

from domain.text import Position


class Mode(Enum):
    COMMAND = 0
    INSERT = 1


@dataclass(frozen=True)
class EditorState:
    path: str
    lines: list[str]
    cursor: Position = Position()
    mode: Mode = Mode.COMMAND
    command: str = ""
    command_cursor: int = 0
    scroll: int = 0
    size: tuple[int, int] = (0, 0)  # (cols, rows) of the terminal
    message: str = ""  # an error shown in the bottom Row until the next key
    should_quit: bool = False

    @property
    def text_size(self) -> tuple[int, int] | None:
        cols, rows = self.size
        if cols < 2 or rows < 3:
            return None
        # the last column stays empty so the terminal never wraps a Row by itself;
        # the last 2 Rows are the separator and the bottom Row
        return cols - 1, rows - 2
