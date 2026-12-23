"""PreToolUse hook: reject `git commit` while the checked-out branch is master.

Every change reaches master through a branch and a pull request, so CI and review
always run. Claude Code passes the tool call as JSON on stdin; exit code 2 blocks the
call and shows stderr to the model.
"""

import json
import subprocess
import sys

payload = json.load(sys.stdin)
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
