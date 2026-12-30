# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""check_server runs many checks in 1 process, one after the other. The start of
Python and of our code is longer than most checks.

It reads 1 line for each check: the name of the tool, and its words. All that
the check says goes to the output. Then ENDED and the status come, and nothing
else has the letter 0. If a check ends the process, the output ends too.

main     A check gives back each folder that it holds, as at the end of a
         process.
"""
import json
import sys
import traceback

from core.arguments import arguments
from core.locks import folders_left
from core.tool_runs import run_tool

ENDED = '\0ended '


def main():
    root = arguments().root
    for line in sys.stdin:
        tool, *words = json.loads(line)
        try:
            status = run_tool(tool, ['--root', str(root), *words])
        except Exception:
            traceback.print_exc()
            status = 1
        folders_left()
        sys.stderr.flush()
        print('%s%d' % (ENDED, status), flush=True)
