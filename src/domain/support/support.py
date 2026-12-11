import unicodedata

# control (incl. tab), invisible format, line/paragraph separator, combining
# marks (zero width), unassigned and private-use (unknown width)
UNSUPPORTED_CATEGORIES = ("Cc", "Cf", "Zl", "Zp", "Mn", "Me", "Cn", "Co")


class UnsupportedFile(Exception):
    pass


class Support:
    @staticmethod
    def is_char_supported(char: str) -> bool:
        """True if char takes exactly one column on screen."""
        if unicodedata.east_asian_width(char) in ("W", "F"):
            return False
        return unicodedata.category(char) not in UNSUPPORTED_CATEGORIES

    @staticmethod
    def is_file_supported(lines: list[str]) -> None:
        for line in lines:
            if not all(Support.is_char_supported(char) for char in line):
                raise UnsupportedFile("File has unsupported characters")
