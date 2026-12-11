import unittest
from unittest import mock

import helpers  # noqa: F401  (puts src/ on the path)
from domain.args import Args, UsageError


class TestPath(unittest.TestCase):
    def test_the_first_argument_is_the_path(self):
        with mock.patch("sys.argv", ["main.py", "notes.txt", "extra"]):
            self.assertEqual(Args.path(), "notes.txt")

    def test_no_argument_raises_usage_error(self):
        with mock.patch("sys.argv", ["main.py"]):
            with self.assertRaises(UsageError) as error:
                Args.path()

        self.assertEqual(str(error.exception), "Usage: ./tim <filename>")


if __name__ == "__main__":
    unittest.main()
