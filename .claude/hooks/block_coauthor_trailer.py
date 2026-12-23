"""PreToolUse hook: reject `git commit` commands that carry a Co-Authored-By trailer.

Commits in this repository are authored by the developer alone. Claude Code passes the
tool call as JSON on stdin; exit code 2 blocks the call and shows stderr to the model.
Only the command line is inspected, so a message read from a file (`git commit -F`) is
not checked.
"""

import json
import re
import sys

command = json.load(sys.stdin).get("tool_input", {}).get("command", "")

if re.search(r"co-authored-by", command, re.IGNORECASE):
    print(
        "Blocked: commit messages in this repository must not include a "
        "Co-Authored-By trailer.",
        file=sys.stderr,
    )
    sys.exit(2)
