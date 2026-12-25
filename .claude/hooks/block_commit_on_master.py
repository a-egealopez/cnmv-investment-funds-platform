"""PreToolUse hook: reject `git commit` while the checked-out branch is master.

Every change reaches master through a branch and a pull request, so CI and review
always run. Claude Code passes the tool call as JSON on stdin; exit code 2 blocks the
call and shows stderr to the model.

The `if: Bash(git commit *)` filter in settings.json also fires for any command it
cannot fully parse (`$(...)`, loops, heredocs), so the script checks the command
text itself and lets everything without a `git commit` through.
"""

import json
import re
import subprocess
import sys

# `git`, optional global options (e.g. `-C path`), then the `commit` subcommand.
GIT_COMMIT = re.compile(r"\bgit\b[^;&|\n]*?\scommit\b")

payload = json.load(sys.stdin)
command = payload.get("tool_input", {}).get("command", "")
if not GIT_COMMIT.search(command):
    sys.exit(0)

cwd = payload.get("cwd") or None

branch = subprocess.run(
    ["git", "branch", "--show-current"],
    capture_output=True,
    text=True,
    cwd=cwd,
    check=False,
).stdout.strip()

if branch == "master":
    print(
        "Blocked: do not commit on master. Create a branch "
        "(git switch -c <type>/<topic>) and open a pull request.",
        file=sys.stderr,
    )
    sys.exit(2)
