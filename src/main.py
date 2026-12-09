import os
import select
import signal
import sys
import termios
import tty

from render import render
from state import state
from input_handler import input_handler

fd = sys.stdin.fileno()
old = termios.tcgetattr(fd)


def main():
    handle_args()

    try:
        setup_editor()
        loop()

    finally:
        clean_and_exit()


def handle_args():
    args = sys.argv
    filepath = args[1]

    if not os.path.exists(filepath):
        print("[ERROR] File doesn't exist")
        sys.exit(1)

    state["file_path"] = filepath


def setup_editor():
    tty.setraw(fd)
    sys.stdout.write("\x1b[?1049h")   # enter alternate screen
    sys.stdout.write("\x1b[2J")       # clear screen
    sys.stdout.flush()
    read_file()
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

    lines = file_contents.splitlines()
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
