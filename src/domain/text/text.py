from dataclasses import dataclass


@dataclass(frozen=True)
class Position:
    line: int = 0
    col: int = 0  # may be one past the Line's last character


class Text:
    @staticmethod
    def insert(lines: list[str], pos: Position, chars: str) -> tuple[list[str], Position]:
        line = lines[pos.line]
        edited = line[:pos.col] + chars + line[pos.col:]
        return _replace(lines, pos.line, [edited]), Position(pos.line, pos.col + len(chars))

    @staticmethod
    def split_line(lines: list[str], pos: Position) -> tuple[list[str], Position]:
        line = lines[pos.line]
        split = [line[:pos.col], line[pos.col:]]
        return _replace(lines, pos.line, split), Position(pos.line + 1, 0)

    @staticmethod
    def delete_before(lines: list[str], pos: Position) -> tuple[list[str], Position]:
        """Delete the character before pos, or join its Line onto the previous one at col 0."""
        line = lines[pos.line]
        if pos.col > 0:
            edited = line[:pos.col - 1] + line[pos.col:]
            return _replace(lines, pos.line, [edited]), Position(pos.line, pos.col - 1)
        if pos.line == 0:
            return lines, pos

        previous = lines[pos.line - 1]
        joined = lines[:pos.line - 1] + [previous + line] + lines[pos.line + 1:]
        return joined, Position(pos.line - 1, len(previous))

    @staticmethod
    def wrap(lines: list[str], width: int) -> list[str]:
        return [row for line in lines for row in Text.wrap_line(line, width)]

    @staticmethod
    def wrap_line(line: str, width: int) -> list[str]:
        return [line[i:i + width] for i in range(0, len(line), width)] or [""]

    @staticmethod
    def line_rows(lines: list[str], line: int, width: int) -> tuple[int, int]:
        first = len(Text.wrap(lines[:line], width))
        return first, first + len(Text.wrap_line(lines[line], width)) - 1


def _replace(lines: list[str], index: int, new_lines: list[str]) -> list[str]:
    return lines[:index] + new_lines + lines[index + 1:]
