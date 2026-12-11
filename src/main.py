import sys

from data import opened_file
from data.terminal import Terminal
from domain.characters import first_refusal
from domain.editor import Editor
from domain.keys import Key, KeyDecoder
from domain.text import Text
from presentation.screen import Screen


def main():
    path = handle_args()
    editor = Editor(read_file(path), save=save_to(path))
    screen = Screen()

    # leaving the with block, however it happens, restores the terminal
    with Terminal() as terminal:
        draw(editor, screen, terminal)
        loop(editor, screen, terminal)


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


def loop(editor: Editor, screen: Screen, terminal: Terminal):
    # keeps an incomplete UTF-8 character at the end of one read for the next read
    key_decoder = KeyDecoder()
    needs_redraw = False

    # stops once the Editor asks to quit
    while not editor.should_quit:
        # wait up to 50ms for a key; returns early if one arrives
        ready = terminal.wait_for_key_press(0.05)

        if needs_redraw or terminal.resized:
            needs_redraw = terminal.resized = False
            draw(editor, screen, terminal)

        if not ready:
            continue  # timed out, no key, loop again

        # one read per ready event; a paste can bring several keys at once
        keys = key_decoder.feed(terminal.read_bytes())
        needs_redraw = handle_keys(editor, keys)


def draw(editor: Editor, screen: Screen, terminal: Terminal):
    """Write one frame of `editor` for the terminal's current size, in one go."""
    terminal.write(screen.frame(editor, *terminal.size()))


def handle_keys(editor: Editor, keys: list[Key]) -> bool:
    """Hand each Key to the Editor in order; True if any of them needs a redraw."""
    needs_redraw = False
    for key in keys:
        needs_redraw = editor.handle(key) or needs_redraw
        if editor.should_quit:
            break  # Keys after a quit are not handled (Ctrl+C mid-paste quits)
    return needs_redraw


if __name__ == "__main__":
    main()
