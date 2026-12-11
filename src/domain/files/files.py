import os

from domain.support import Support, UnsupportedFile


class RefusedFile(Exception):
    pass


class SaveFailed(Exception):
    pass


class Files:
    @staticmethod
    def load(path: str) -> list[str]:
        if not os.path.exists(path):
            raise RefusedFile("File doesn't exist")
        if not os.path.isfile(path):
            raise RefusedFile("Not a file")

        lines = Files._split_lines(Files._read_text(path))
        try:
            Support.is_file_supported(lines)
        except UnsupportedFile as error:
            raise RefusedFile(str(error)) from None
        return lines

    @staticmethod
    def save(path: str, lines: list[str]) -> None:
        try:
            with open(path, "w", encoding="utf-8") as file:
                file.write("\n".join(lines))
        except OSError as error:
            raise SaveFailed(error.strerror or str(error)) from error

    @staticmethod
    def _read_text(path: str) -> str:
        # newline="" keeps a lone "\r" as it is, so it isn't taken as a line end
        try:
            with open(path, "r", encoding="utf-8", newline="") as file:
                return file.read()
        except UnicodeDecodeError:
            raise RefusedFile("File is not UTF-8 text") from None

    @staticmethod
    def _split_lines(contents: str) -> list[str]:
        lines = contents.replace("\r\n", "\n").split("\n")
        if contents.endswith("\n"):
            lines.pop()  # a final line ending doesn't start a new Line
        return lines or [""]  # an empty file still has one Line for the Cursor
