import os
import select
import signal
import sys
import termios
import tty

from render import render
from state import state

fd = sys.stdin.fileno()
old = termios.tcgetattr(fd)
needs_redraw = False


def main():
    handle_args()

    try:
        setup_editor()
        global needs_redraw

        while True:
            # wait up to 50ms for a key; returns early if one arrives
            ready, _, _ = select.select([fd], [], [], 0.05)

            if needs_redraw:
                needs_redraw = False
                render()

            if not ready:
                continue  # timed out, no key, loop again

            key = os.read(fd, 1).decode()

            if key == "q":
                break
            if key == "\x1b":
                arrow_key = os.read(fd, 2).decode()
                if arrow_key == "[A":  # up arrow
                    sys.stdout.write("up")
                if arrow_key == "[B":  # down arrow
                    sys.stdout.write("down")
                if arrow_key == "[C":  # right arrow
                    sys.stdout.write("right")
                if arrow_key == "[D":  # left arrow
                    sys.stdout.write("left")
                sys.stdout.flush()

            # if key == "i" and current_mode != Mode.INSERT:
            #     enter_insert_mode()
            #     continue

            # if str.isprintable(key):
            #     # TODO: Handle backspace, tab and enter, arrow keys
            #     sys.stdout.write(key)
            #     sys.stdout.flush()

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

    signal.signal(signal.SIGWINCH, on_resize)


def read_file():
    filepath = state["file_path"]

    with open(filepath, "r") as file:
        file_contents = file.read()

    lines = file_contents.splitlines()
    state["lines"] = lines


def on_resize(signum, frame):
    global needs_redraw
    needs_redraw = True


def clean_and_exit():
    termios.tcsetattr(fd, termios.TCSADRAIN, old)
    sys.stdout.write("\x1b[?1049l")   # exit alternate screen
    sys.stdout.write("\x1b[?25h")   # reset cursor
    sys.stdout.flush()


main()
