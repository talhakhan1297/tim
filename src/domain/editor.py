from enum import Enum
from typing import Callable

from domain.characters import supported
from domain.command_field import CommandField
from domain.keys import BACKSPACE, CTRL_C, ENTER, ESC, TAB, ArrowKey, Key
from domain.text import Text


class Mode(Enum):
    INSERT = 0
    COMMAND = 1


class Editor:
    """
    What tim is while it runs: the mode, the Text, the Command field and
    whether tim should quit. Every Key goes through `handle`.
    """

    def __init__(self, text: Text, save: Callable[[list[str]], bool]):
        self.mode = Mode.COMMAND
        self.text = text
        self.command_field = CommandField()
        self.should_quit = False
        # writes the Lines to the opened file; False if the save failed
        self._save = save

    def handle(self, key: Key) -> bool:
        """Handle one Key; True if the screen must be redrawn."""
        if key == CTRL_C:  # quit without saving, from either mode
            self.should_quit = True
            return False

        if self.mode is Mode.COMMAND:
            handlers, type_character = _COMMAND_MODE_KEYS, Editor._type_into_command_field
        else:
            handlers, type_character = _INSERT_MODE_KEYS, Editor._type_into_text

        # a Key with its own handler runs it; any other Key is a character to type
        handler = handlers.get(key)
        if handler is None:
            return type_character(self, key)
        return handler(self)

    # --- COMMAND mode --------------------------------------------------------

    def _switch_to_insert_mode(self) -> bool:  # Action
        self.command_field.clear()  # a half-typed Command is dropped
        self.mode = Mode.INSERT
        return True

    def _move_command_cursor_left(self) -> bool:
        self.command_field.move_left()
        return True

    def _move_command_cursor_right(self) -> bool:
        self.command_field.move_right()
        return True

    def _ignore(self) -> bool:
        # the Command field is a single Row: Up and Down do nothing
        return False

    def _delete_before_command_cursor(self) -> bool:
        self.command_field.delete_before_cursor()
        return True

    def _type_into_command_field(self, char: str) -> bool:
        if not supported(char):
            return False
        self.command_field.insert(char)
        return True

    def _run_command(self) -> bool:
        # the Command field is cleared before the Command runs
        command = self.command_field.text
        self.command_field.clear()
        run = _COMMANDS.get(command)
        if run is not None:  # any other text does nothing
            run(self)
        return True

    # --- Commands ------------------------------------------------------------

    def _write(self):  # :w
        self._save(self.text.lines)

    def _quit(self):  # :q
        self.should_quit = True

    def _write_and_quit(self):  # :wq
        # a failed save doesn't quit, so unsaved edits are never thrown away
        if self._save(self.text.lines):
            self.should_quit = True

    # --- INSERT mode ---------------------------------------------------------

    def _switch_to_command_mode(self) -> bool:  # Action
        self.mode = Mode.COMMAND
        return True

    def _move_up(self) -> bool:
        self.text.move_up()
        return True

    def _move_down(self) -> bool:
        self.text.move_down()
        return True

    def _move_left(self) -> bool:
        self.text.move_left()
        return True

    def _move_right(self) -> bool:
        self.text.move_right()
        return True

    def _insert_tab(self) -> bool:
        self.text.insert("    ")  # 4 spaces, no tab characters in the file
        return True

    def _split_line(self) -> bool:
        self.text.split_line()
        return True

    def _delete_before_cursor(self) -> bool:
        self.text.delete_before_cursor()
        return True

    def _type_into_text(self, char: str) -> bool:
        if not supported(char):
            return False
        self.text.insert(char)
        return True


# Which handler each Key runs, mode by mode. Every arrow has a handler, so only
# characters fall through to typing.
_COMMAND_MODE_KEYS = {
    "i": Editor._switch_to_insert_mode,
    ArrowKey.LEFT: Editor._move_command_cursor_left,
    ArrowKey.RIGHT: Editor._move_command_cursor_right,
    ArrowKey.UP: Editor._ignore,
    ArrowKey.DOWN: Editor._ignore,
    ENTER: Editor._run_command,
    BACKSPACE: Editor._delete_before_command_cursor,
}

_INSERT_MODE_KEYS = {
    ESC: Editor._switch_to_command_mode,
    ArrowKey.UP: Editor._move_up,
    ArrowKey.DOWN: Editor._move_down,
    ArrowKey.LEFT: Editor._move_left,
    ArrowKey.RIGHT: Editor._move_right,
    TAB: Editor._insert_tab,
    ENTER: Editor._split_line,
    BACKSPACE: Editor._delete_before_cursor,
}

_COMMANDS = {
    ":w": Editor._write,
    ":q": Editor._quit,
    ":wq": Editor._write_and_quit,
}
