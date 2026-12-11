import os


class RefusedFile(Exception):
    """tim can't open this file; the message says why, for the user."""


def load(path: str) -> list[str]:
    """
    The Lines of the file at `path`. Lines end with "\\n" or "\\r\\n"; a final
    line ending doesn't start a new Line, and an empty file has one empty Line.
    Raises RefusedFile if `path` isn't an existing file. Which characters a
    Line may hold is not checked here: see domain.characters.
    """
    if not os.path.exists(path):
        raise RefusedFile("File doesn't exist")
    if not os.path.isfile(path):
        raise RefusedFile("Not a file")

    # newline="" keeps "\r" as it is, so a lone "\r" is not taken as a line end
    with open(path, "r", newline="") as file:
        file_contents = file.read()

    lines = file_contents.replace("\r\n", "\n").split("\n")
    if file_contents.endswith("\n"):
        lines.pop()
    # an empty file still has one (empty) line for the cursor to sit on
    lines = lines or [""]

    return lines


def save(path: str, lines: list[str]):
    # the Lines joined by newlines, with no newline added at the end
    with open(path, "w") as file:
        file.write("\n".join(lines))
