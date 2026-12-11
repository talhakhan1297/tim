from dataclasses import dataclass, field


@dataclass
class Text:
    """
    The Lines of the opened file and the Cursor in them. Every Cursor move and
    every edit goes through here, so the Cursor always stays between 0 and the
    length of its Line inclusive (one position past the last character).
    """

    lines: list[str] = field(default_factory=lambda: [""])
    cy: int = 0  # Cursor location in lines (0-based)
    cx: int = 0

    # --- moving the Cursor -------------------------------------------------

    def move_right(self):
        if not self.lines:
            return
        line_length = len(self.lines[self.cy])

        # the Cursor may sit one position past the last character
        if self.cy == len(self.lines) - 1 and self.cx == line_length:
            return

        if self.cx < line_length:
            self.cx += 1
            return

        self.cy += 1
        self.cx = 0

    def move_left(self):
        if not self.lines:
            return
        if self.cy == 0 and self.cx == 0:
            return

        if self.cx > 0:
            self.cx -= 1
            return

        # to the end of the previous line, past its last character
        self.cy -= 1
        self.cx = len(self.lines[self.cy])

    def move_down(self):
        if not self.lines or self.cy == len(self.lines) - 1:
            return

        self.cy += 1
        self._keep_column()

    def move_up(self):
        if not self.lines or self.cy == 0:
            return

        self.cy -= 1
        self._keep_column()

    def _keep_column(self):
        # keep the column, or go past the last character of a shorter line
        self.cx = min(self.cx, len(self.lines[self.cy]))

    # --- editing -----------------------------------------------------------

    def insert(self, chars):
        line = self.lines[self.cy]
        self.lines[self.cy] = line[:self.cx] + chars + line[self.cx:]
        self.cx += len(chars)

    def split_line(self):
        # the text after the Cursor becomes a new line below; the Cursor goes to its start
        line = self.lines[self.cy]
        self.lines[self.cy:self.cy + 1] = [line[:self.cx], line[self.cx:]]
        self.cy, self.cx = self.cy + 1, 0

    def delete_before_cursor(self):
        cy, cx = self.cy, self.cx
        line = self.lines[cy]

        if cx > 0:  # delete the character before the Cursor
            self.lines[cy] = line[:cx - 1] + line[cx:]
            self.cx = cx - 1
            return

        if cy == 0:  # start of the first line: nothing before it
            return

        # start of a line: join it onto the end of the previous line
        previous_line = self.lines[cy - 1]
        self.lines[cy - 1:cy + 1] = [previous_line + line]
        self.cy, self.cx = cy - 1, len(previous_line)
