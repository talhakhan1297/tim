import os
import unicodedata


class RefusedFile(Exception):
    """tim can't open this file; the message says why, for the user."""


def load(path: str) -> list[str]:
    """
    The Lines of the file at `path`. Lines end with "\\n" or "\\r\\n"; a final
    line ending doesn't start a new Line, and an empty file has one empty Line.
    Raises RefusedFile if `path` isn't an existing file, or if a Line holds a
    character that doesn't take exactly one column on screen.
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

    for line_number, line in enumerate(lines, start=1):
        for char in line:
            refusal = _refusal_for(char)
            if refusal:
                raise RefusedFile(f"{refusal} (line {line_number})")

    return lines


def _refusal_for(char: str):
    """
    Why `char` can't be in a Line, or None if it can. Tabs and wide characters
    (CJK, emoji, ...) take more than 1 column on screen, and control characters
    take none.

    Typing uses a different rule (input_handler.is_typeable and
    domain.keys.KeyDecoder use str.isprintable), so a few one-column
    characters, such as the non-breaking space, open fine but can't be typed.
    """
    if char == "\t":
        return "Tabs are not supported"
    if unicodedata.east_asian_width(char) in ("W", "F"):
        return "Wide characters are not supported"
    # control (Cc), invisible format (Cf) and line/paragraph separator
    # (Zl, Zp) characters; space separators like U+00A0 are fine
    if unicodedata.category(char) in ("Cc", "Cf", "Zl", "Zp"):
        return "Control characters are not supported"
    return None


def save(path: str, lines: list[str]):
    # the Lines joined by newlines, with no newline added at the end
    with open(path, "w") as file:
        file.write("\n".join(lines))
