import os
import sys
import termios
import tty

fd = sys.stdin.fileno()
old = termios.tcgetattr(fd)


def main():
    args = sys.argv
    filepath = args[1]

    if not os.path.exists(filepath):
        print("[ERROR] File doesn't exist")
        sys.exit(1)

    try:
        enable_raw_mode()

        with open(filepath, "r") as file:
            from_file_contents = file.read()

        for line in from_file_contents.splitlines():
            print(line, end="\r\n")

        while True:
            if sys.stdin.read(1) == "q":
                break

    finally:
        disable_raw_mode()


def enable_raw_mode():
    tty.setraw(fd)


def disable_raw_mode():
    termios.tcsetattr(fd, termios.TCSADRAIN, old)


main()
