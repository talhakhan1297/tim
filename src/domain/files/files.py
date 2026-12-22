import os
import shutil
import tempfile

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
        target = os.path.realpath(path)  # write through a symlink, don't replace it
        temp = None
        try:
            open(target, "a").close()  # still refuse a read-only file
            fd, temp = tempfile.mkstemp(dir=os.path.dirname(target))
            with open(fd, "w", encoding="utf-8") as file:
                file.write("\n".join(lines))
                file.flush()
                os.fsync(fd)
            shutil.copymode(target, temp)
            os.replace(temp, target)  # the file is never left half written
        except OSError as error:
            if temp and os.path.exists(temp):
                os.remove(temp)
            raise SaveFailed(error.strerror or str(error)) from error

    @staticmethod
    def _read_text(path: str) -> str:
        # newline="" keeps a lone "\r" as it is, so it isn't taken as a line end
        try:
            with open(path, "r", encoding="utf-8", newline="") as file:
                return file.read()
        except UnicodeDecodeError:
            raise RefusedFile("File is not UTF-8 text") from None
        except OSError as error:
            raise RefusedFile(error.strerror or str(error)) from None

    @staticmethod
    def _split_lines(contents: str) -> list[str]:
        lines = contents.replace("\r\n", "\n").split("\n")
        if contents.endswith("\n"):
            lines.pop()  # a final line ending doesn't start a new Line
        return lines or [""]  # an empty file still has one Line for the Cursor
