import sys


class UsageError(Exception):
    pass


class Args:
    @staticmethod
    def path() -> str:
        if len(sys.argv) < 2:
            raise UsageError("Usage: ./tim <filename>")
        return sys.argv[1]
