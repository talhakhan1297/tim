from dataclasses import replace
from typing import Callable

from domain.cursor import Cursor
from domain.files import SaveFailed
from domain.inputs import BACKSPACE, CTRL_C, ENTER, ESC, TAB, ArrowKey, Input, Key, Resized
from domain.text import Position, Text
from presentation.editor.editor_state import EditorState, Mode

MOVES = {
    ArrowKey.UP: Cursor.up,
    ArrowKey.DOWN: Cursor.down,
    ArrowKey.LEFT: Cursor.left,
    ArrowKey.RIGHT: Cursor.right,
}


class EditorCubit:
    def __init__(self, state: EditorState, inputs, files, on_change: Callable[[EditorState], None]):
        self.state = state
        self._inputs = inputs
        self._files = files
        self._on_change = on_change

    def start(self):
        for input in self._inputs.stream():
            self._on_input(input)
            if self.state.should_quit:
                return  # keys after a quit are not handled

    def emit(self, state: EditorState):
        state = self._with_scroll(state)
        if state != self.state:
            self.state = state
            self._on_change(state)

    def _on_input(self, input: Input):
        if input == CTRL_C:
            self.emit(replace(self.state, should_quit=True))
        elif isinstance(input, Resized):
            self.emit(replace(self.state, size=(input.cols, input.rows)))
        else:
            state = replace(self.state, message="")  # a message lasts until the next key
            if state.mode is Mode.INSERT:
                self.emit(self._on_insert_key(state, input))
            else:
                self.emit(self._on_command_key(state, input))

    def _on_insert_key(self, state: EditorState, key: Key) -> EditorState:
        if key == ESC:
            return self._switch_to_command_mode(state)
        if isinstance(key, ArrowKey):
            return self._move(state, key)
        if key == TAB:
            return self._insert_tab(state)
        if key == ENTER:
            return self._split_line(state)
        if key == BACKSPACE:
            return self._delete_before(state)
        return self._type(state, key)

    def _on_command_key(self, state: EditorState, key: Key) -> EditorState:
        if key == "i":
            return self._switch_to_insert_mode(state)
        if isinstance(key, ArrowKey):
            return self._move_command_cursor(state, key)
        if key == ENTER:
            return self._run_command(state)
        if key == BACKSPACE:
            return self._delete_before_command(state)
        if key in (ESC, TAB):
            return state
        return self._type_command(state, key)

    # --- INSERT mode ---------------------------------------------------------

    def _type(self, state: EditorState, char: str) -> EditorState:
        lines, cursor = Text.insert(state.lines, state.cursor, char)
        return replace(state, lines=lines, cursor=cursor)

    def _insert_tab(self, state: EditorState) -> EditorState:
        return self._type(state, "    ")  # 4 spaces: the file never holds tabs

    def _split_line(self, state: EditorState) -> EditorState:
        lines, cursor = Text.split_line(state.lines, state.cursor)
        return replace(state, lines=lines, cursor=cursor)

    def _delete_before(self, state: EditorState) -> EditorState:
        lines, cursor = Text.delete_before(state.lines, state.cursor)
        return replace(state, lines=lines, cursor=cursor)

    def _move(self, state: EditorState, arrow: ArrowKey) -> EditorState:
        return replace(state, cursor=MOVES[arrow](state.lines, state.cursor))

    def _switch_to_command_mode(self, state: EditorState) -> EditorState:
        return replace(state, mode=Mode.COMMAND)

    # --- COMMAND mode: the Command field is edited as a single Line ----------

    def _switch_to_insert_mode(self, state: EditorState) -> EditorState:
        return replace(state, mode=Mode.INSERT, command="", command_cursor=0)

    def _type_command(self, state: EditorState, char: str) -> EditorState:
        [command], cursor = Text.insert([state.command], Position(0, state.command_cursor), char)
        return replace(state, command=command, command_cursor=cursor.col)

    def _delete_before_command(self, state: EditorState) -> EditorState:
        [command], cursor = Text.delete_before([state.command], Position(0, state.command_cursor))
        return replace(state, command=command, command_cursor=cursor.col)

    def _move_command_cursor(self, state: EditorState, arrow: ArrowKey) -> EditorState:
        # on a single Line, up and down stay where they are
        cursor = MOVES[arrow]([state.command], Position(0, state.command_cursor))
        return replace(state, command_cursor=cursor.col)

    def _run_command(self, state: EditorState) -> EditorState:
        command = state.command
        state = replace(state, command="", command_cursor=0)
        if command in (":w", ":wq"):
            try:
                self._files.save(state.path, state.lines)
            except SaveFailed as error:
                return replace(state, message=f"[ERROR] {error}")  # unsaved edits are never thrown away
        if command in (":q", ":wq"):
            return replace(state, should_quit=True)
        return state

    def _with_scroll(self, state: EditorState) -> EditorState:
        if state.text_size is None:
            return state
        width, height = state.text_size
        return replace(state, scroll=Cursor.scroll(state.lines, state.cursor, state.scroll, width, height))
