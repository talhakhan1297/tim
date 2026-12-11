import os


class RefusedFile(Exception):
    """tim can't open this file; the message says why, for the user."""


class SaveFailed(Exception):
    """Writing the Lines to the file failed; it wraps the OSError that says why."""


def load(path: str) -> list[str]:
    """
    The Lines of the file at `path`. Lines end with "\\n" or "\\r\\n"; a final
    line ending doesn't start a new Line, and an empty file has one empty Line.
    Raises RefusedFile if `path` isn't an existing file or isn't UTF-8 text.
    Which characters a Line may hold is not checked here: see domain.characters.
    """
    if not os.path.exists(path):
        raise RefusedFile("File doesn't exist")
    if not os.path.isfile(path):
        raise RefusedFile("Not a file")

    file_contents = _read_text(path)
    lines = file_contents.replace("\r\n", "\n").split("\n")
    if file_contents.endswith("\n"):
        lines.pop()
    # an empty file still has one (empty) line for the cursor to sit on
    lines = lines or [""]

    return lines


def _read_text(path: str) -> str:
    # newline="" keeps "\r" as it is, so a lone "\r" is not taken as a line end
    try:
        with open(path, "r", encoding="utf-8", newline="") as file:
            return file.read()
    except UnicodeDecodeError:
        raise RefusedFile("File is not UTF-8 text") from None


def save(path: str, lines: list[str]):
    """
    Write the Lines joined by newlines, with no newline added at the end.
    Raises SaveFailed if the file can't be written (e.g. it is read-only).
    """
    try:
        with open(path, "w", encoding="utf-8") as file:
            file.write("\n".join(lines))
    except OSError as error:
        raise SaveFailed(error) from error
