import codecs
import re
from collections.abc import Iterator

from domain.inputs.keys import SPECIAL_KEYS, ArrowKey, Input, Key, Resized
from domain.support import Support

ARROWS = {
    "\x1b[A": ArrowKey.UP,
    "\x1b[B": ArrowKey.DOWN,
    "\x1b[C": ArrowKey.RIGHT,
    "\x1b[D": ArrowKey.LEFT,
}

# an escape sequence (CSI "ESC [ ... final" or SS3 "ESC O x"), or any one character
TOKEN = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1bO.|.", re.DOTALL)
# an escape sequence that may still be arriving
PARTIAL = re.compile(r"\x1b(\[[0-?]*[ -/]*|O)?\Z")


class Inputs:
    def __init__(self, terminal):
        self._terminal = terminal

    def stream(self) -> Iterator[Input]:
        # keeps a UTF-8 character split across two reads until its second half arrives
        decoder = codecs.getincrementaldecoder("utf-8")(errors="ignore")
        pending = ""
        while True:
            data = self._terminal.read_bytes()
            if self._terminal.was_resized():
                yield Resized(*self._terminal.size())
            text = pending + decoder.decode(data)
            partial = PARTIAL.search(text) if data else None  # after a quiet read it is complete
            pending = partial.group() if partial else ""
            yield from _keys(text.removesuffix(pending))


def _keys(text: str) -> list[Key]:
    """The arrows, special keys and supported characters in text; everything else is dropped."""
    keys = []
    for token in TOKEN.findall(text):
        if token in ARROWS:
            keys.append(ARROWS[token])
        elif token in SPECIAL_KEYS or (len(token) == 1 and Support.is_char_supported(token)):
            keys.append(token)
    return keys
