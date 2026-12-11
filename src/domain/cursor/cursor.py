from domain.text import Position, Text


class Cursor:
    @staticmethod
    def up(lines: list[str], pos: Position) -> Position:
        if pos.line == 0:
            return pos
        return Position(pos.line - 1, min(pos.col, len(lines[pos.line - 1])))

    @staticmethod
    def down(lines: list[str], pos: Position) -> Position:
        if pos.line == len(lines) - 1:
            return pos
        return Position(pos.line + 1, min(pos.col, len(lines[pos.line + 1])))

    @staticmethod
    def left(lines: list[str], pos: Position) -> Position:
        if pos.col > 0:
            return Position(pos.line, pos.col - 1)
        if pos.line == 0:
            return pos
        return Position(pos.line - 1, len(lines[pos.line - 1]))

    @staticmethod
    def right(lines: list[str], pos: Position) -> Position:
        if pos.col < len(lines[pos.line]):
            return Position(pos.line, pos.col + 1)
        if pos.line == len(lines) - 1:
            return pos
        return Position(pos.line + 1, 0)

    @staticmethod
    def screen_position(lines: list[str], pos: Position, width: int) -> tuple[int, int]:
        """(Row among all wrapped Rows, column), 0-based; past a Line that fills its last Row the column is width."""
        first_row, _ = Text.line_rows(lines, pos.line, width)
        row, col = divmod(pos.col, width)
        if col == 0 and pos.col > 0 and pos.col == len(lines[pos.line]):
            row, col = row - 1, width
        return first_row + row, col

    @staticmethod
    def scroll(lines: list[str], pos: Position, scroll: int, width: int, height: int) -> int:
        """The Scroll closest to scroll that shows the Cursor's whole Line, or at least its Row."""
        total_rows = len(Text.wrap(lines, width))
        line_start, line_end = Text.line_rows(lines, pos.line, width)
        cursor_row, _ = Cursor.screen_position(lines, pos, width)

        scroll = min(scroll, max(0, total_rows - height))  # never past the end of the file
        if line_start < scroll:
            scroll = line_start
        if line_end >= scroll + height:
            scroll = line_end - height + 1
        # a Line taller than the screen: keep at least the Cursor's Row in view
        scroll = min(scroll, cursor_row)
        return max(scroll, cursor_row - height + 1)
