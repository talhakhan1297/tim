import os
import select
import signal
import sys
import termios
import tty

from data import opened_file
from presentation.render import render
from state import state
from domain.characters import first_refusal
from domain.text import Text
from input_handler import handle_keys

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

    state["file_path"] = args[1]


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
    try:
        lines = opened_file.load(state["file_path"])
    except opened_file.RefusedFile as refusal:
        print(f"[ERROR] {refusal}")
        sys.exit(1)

    # a Line may hold only Supported characters, the same rule as for typing
    refusal = first_refusal(lines)
    if refusal:
        print(f"[ERROR] {refusal}")
        sys.exit(1)

    state["text"] = Text(lines)


def loop():
    while True:
        # wait up to 50ms for a key; returns early if one arrives
        ready, _, _ = select.select([fd], [], [], 0.05)

        if state["needs_redraw"]:
            state["needs_redraw"] = False
            render()

        if not ready:
            continue  # timed out, no key, loop again

        # one read per ready event; a paste can bring several keys at once
        handle_keys(os.read(fd, 1024))


def clean_and_exit():
    termios.tcsetattr(fd, termios.TCSADRAIN, old)
    sys.stdout.write("\x1b[?1049l")   # exit alternate screen
    sys.stdout.write("\x1b[?25h")   # reset cursor
    sys.stdout.flush()


main()
