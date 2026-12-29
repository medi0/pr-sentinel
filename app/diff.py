import re

HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)")


def added_lines(patch: str) -> dict[int, str]:
    """Map new-file line numbers to the text of lines added by a GitHub patch."""
    result: dict[int, str] = {}
    line = 0
    for row in patch.splitlines():
        if match := HUNK.match(row):
            line = int(match[1])
        elif line and row.startswith("+"):
            result[line] = row[1:]
            line += 1
        elif line and row.startswith(" "):
            line += 1
    return result
