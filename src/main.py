import os
import select
import signal
import sys
import termios
import tty
import unicodedata

from render import render
from state import state
from input_handler import input_handler

fd = sys.stdin.fileno()
old = termios.tcgetattr(fd)


def main():
    handle_args()
    read_file()

    try:
        setup_editor()
        loop()

    finally:
        clean_and_exit()


def handle_args():
    args = sys.argv
    if len(args) < 2:
        print("Usage: ./tim <filename>")
        sys.exit(1)

    filepath = args[1]

    if not os.path.exists(filepath):
        print("[ERROR] File doesn't exist")
        sys.exit(1)

    if not os.path.isfile(filepath):
        print("[ERROR] Not a file")
        sys.exit(1)

    state["file_path"] = filepath


def setup_editor():
    tty.setraw(fd)
    sys.stdout.write("\x1b[?1049h")   # enter alternate screen
    sys.stdout.write("\x1b[2J")       # clear screen
    sys.stdout.flush()
    render()

    # signal.signal(signal.SIGWINCH, on_resize)
    signal.signal(
        signal.SIGWINCH,
        lambda _, __: state.update(needs_redraw=True)
    )


def read_file():
    filepath = state["file_path"]

    with open(filepath, "r") as file:
        file_contents = file.read()

    # an empty file still has one (empty) line for the cursor to sit on
    lines = file_contents.splitlines() or [""]

    # tabs and wide characters (CJK, emoji, ...) take more than 1 column on
    # screen; not supported
    for line_number, line in enumerate(lines, start=1):
        for char in line:
            if char == "\t":
                print(f"[ERROR] Tabs are not supported (line {line_number})")
                sys.exit(1)
            if unicodedata.east_asian_width(char) in ("W", "F"):
                print(f"[ERROR] Wide characters are not supported (line {line_number})")
                sys.exit(1)

    state["lines"] = lines


def loop():
    while True:
        # wait up to 50ms for a key; returns early if one arrives
        ready, _, _ = select.select([fd], [], [], 0.05)

        if state["needs_redraw"]:
            state["needs_redraw"] = False
            render()

        if not ready:
            continue  # timed out, no key, loop again

        input_handler(fd)


def clean_and_exit():
    termios.tcsetattr(fd, termios.TCSADRAIN, old)
    sys.stdout.write("\x1b[?1049l")   # exit alternate screen
    sys.stdout.write("\x1b[?25h")   # reset cursor
    sys.stdout.flush()


main()
