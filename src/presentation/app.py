import sys

from domain.args import Args, UsageError
from domain.files import Files, RefusedFile
from domain.inputs import Inputs
from domain.terminal import Terminal
from presentation.editor import EditorCubit, EditorState, EditorView


class App:
    def run(self):
        try:
            path = Args.path()
            lines = Files.load(path)
        except (UsageError, RefusedFile) as error:
            print(f"[ERROR] {error}")
            sys.exit(1)

        # leaving the with block, however it happens, restores the terminal
        with Terminal() as terminal:
            view = EditorView(terminal)
            state = EditorState(path, lines, size=terminal.size())
            cubit = EditorCubit(state, Inputs(terminal), Files, on_change=view.render)
            view.render(cubit.state)
            cubit.start()
