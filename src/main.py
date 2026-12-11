import os
import select
import signal
import sys
import termios
import tty

from data import opened_file
from domain.characters import first_refusal
from domain.editor import Editor
from domain.keys import Key, KeyDecoder
from domain.text import Text
from presentation.screen import Screen

fd = sys.stdin.fileno()
old = termios.tcgetattr(fd)

# set when the terminal is resized; the loop redraws and clears it
resized = False


def main():
    path = handle_args()
    editor = Editor(read_file(path), save=save_to(path))
    screen = Screen()

    try:
        setup_editor(editor, screen)
        loop(editor, screen)

    finally:
        clean_and_exit()


def handle_args() -> str:
    args = sys.argv
    if len(args) < 2:
        print("Usage: ./tim <filename>")
        sys.exit(1)

    return args[1]


def save_to(path: str):
    # the Editor's save: write the Lines to the opened file, True once saved.
    # A failed save (e.g. a read-only file) returns False: the Editor stays open.
    def save(lines: list[str]) -> bool:
        try:
            opened_file.save(path, lines)
        except opened_file.SaveFailed:
            return False
        return True

    return save


def setup_editor(editor: Editor, screen: Screen):
    tty.setraw(fd)
    sys.stdout.write("\x1b[?1049h")   # enter alternate screen
    sys.stdout.write("\x1b[2J")       # clear screen
    sys.stdout.flush()
    draw(editor, screen)

    signal.signal(signal.SIGWINCH, on_resize)


def on_resize(_signal, _frame):
    global resized
    resized = True


def read_file(path: str) -> Text:
    try:
        lines = opened_file.load(path)
    except opened_file.RefusedFile as refusal:
        print(f"[ERROR] {refusal}")
        sys.exit(1)

    # a Line may hold only Supported characters, the same rule as for typing
    refusal = first_refusal(lines)
    if refusal:
        print(f"[ERROR] {refusal}")
        sys.exit(1)

    return Text(lines)


def loop(editor: Editor, screen: Screen):
    global resized
    # keeps an incomplete UTF-8 character at the end of one read for the next read
    key_decoder = KeyDecoder()
    needs_redraw = False

    # stops once the Editor asks to quit; main's finally restores the terminal
    while not editor.should_quit:
        # wait up to 50ms for a key; returns early if one arrives
        ready, _, _ = select.select([fd], [], [], 0.05)

        if needs_redraw or resized:
            needs_redraw = resized = False
            draw(editor, screen)

        if not ready:
            continue  # timed out, no key, loop again

        # one read per ready event; a paste can bring several keys at once
        keys = key_decoder.feed(os.read(fd, 1024))
        needs_redraw = handle_keys(editor, keys)


def draw(editor: Editor, screen: Screen):
    """Write one frame of `editor` for the terminal's current size, in one go."""
    sys.stdout.write(screen.frame(editor, *os.get_terminal_size()))
    sys.stdout.flush()


def handle_keys(editor: Editor, keys: list[Key]) -> bool:
    """Hand each Key to the Editor in order; True if any of them needs a redraw."""
    needs_redraw = False
    for key in keys:
        needs_redraw = editor.handle(key) or needs_redraw
        if editor.should_quit:
            break  # Keys after a quit are not handled (Ctrl+C mid-paste quits)
    return needs_redraw


def clean_and_exit():
    termios.tcsetattr(fd, termios.TCSADRAIN, old)
    sys.stdout.write("\x1b[?1049l")   # exit alternate screen
    sys.stdout.write("\x1b[?25h")   # reset cursor
    sys.stdout.flush()


main()
