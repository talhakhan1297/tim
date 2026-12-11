import unittest

import helpers
import main
from presentation.screen import Screen


class FakeTerminal:
    """A terminal of 11 x 10 that records each write made to it."""

    def __init__(self):
        self.writes = []

    def size(self) -> tuple[int, int]:
        return 11, 10

    def write(self, frame: str):
        self.writes.append(frame)


class TestDraw(unittest.TestCase):

    def test_one_frame_goes_to_the_terminal_in_exactly_one_write(self):
        # several Lines, so a frame is many Rows of escape codes, not one
        editor = helpers.make_editor(lines=["hello", "world", "a" * 25])
        terminal = FakeTerminal()

        main.draw(editor, Screen(), terminal)

        self.assertEqual(terminal.writes, [Screen().frame(editor, 11, 10)])


if __name__ == "__main__":
    unittest.main()
