import unicodedata


def supported(char: str) -> bool:
    """True if `char` is a Supported character: it takes exactly one column."""
    return refusal(char) is None


def refusal(char: str) -> str | None:
    """
    Why `char` can't be in a Line or the Command field, or None if it can.
    Tabs and wide characters (CJK, emoji, ...) take more than one column on
    screen, control characters and combining marks take none, and unassigned
    or private-use characters have no width tim can count on.
    """
    category = unicodedata.category(char)
    if char == "\t":
        return "Tabs are not supported"
    if unicodedata.east_asian_width(char) in ("W", "F"):
        return "Wide characters are not supported"
    # control (Cc), invisible format (Cf) and line/paragraph separator
    # (Zl, Zp) characters; space separators like U+00A0 are fine
    if category in ("Cc", "Cf", "Zl", "Zp"):
        return "Control characters are not supported"
    # combining marks (Mn, Me), such as a decomposed accent, sit on the
    # character before them: the Cursor could land between the two
    if category in ("Mn", "Me"):
        return "Zero-width characters are not supported"
    # unassigned (Cn) and private-use (Co): terminals disagree on their width
    if category in ("Cn", "Co"):
        return "Unknown-width characters are not supported"
    return None


def first_refusal(lines: list[str]) -> str | None:
    """The message for the first character in `lines` that isn't supported, or None."""
    for line_number, line in enumerate(lines, start=1):
        for char in line:
            reason = refusal(char)
            if reason:
                return f"{reason} (line {line_number})"
    return None
