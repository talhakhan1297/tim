import os
import sys


def main():
    args = sys.argv
    filepath = args[1]

    if not os.path.exists(filepath):
        print("[ERROR] File doesn't exist")
        sys.exit(1)

    print("exists wohooo")


main()
