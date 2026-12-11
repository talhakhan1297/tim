from dataclasses import dataclass, field


@dataclass
class CommandField:
    """
    The Command field and the Command cursor in it. Every edit and every
    Command cursor move goes through here, so the Command cursor always stays
    between 0 and the length of the text inclusive (one position past the
    last character).
    """

    # not constructor arguments: a Command field always starts empty
    _text: str = field(default="", init=False)
    _cursor: int = field(default=0, init=False)  # Command cursor location in the text (0-based)

    # read only, so callers can't move the Command cursor out of the text
    @property
    def text(self) -> str:
        return self._text

    @property
    def cursor(self) -> int:
        return self._cursor

    def insert(self, chars: str):
        self._text = self._text[:self._cursor] + chars + self._text[self._cursor:]
        self._cursor += len(chars)

    def move_left(self):
        self._cursor = max(0, self._cursor - 1)

    def move_right(self):
        # the Command cursor may sit one position past the last character
        self._cursor = min(len(self._text), self._cursor + 1)

    def delete_before_cursor(self):
        if self._cursor == 0:  # nothing before the Command cursor
            return
        self._text = self._text[:self._cursor - 1] + self._text[self._cursor:]
        self._cursor -= 1

    def clear(self):
        self._text = ""
        self._cursor = 0
