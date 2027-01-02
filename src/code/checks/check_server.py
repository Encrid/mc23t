# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""check_server runs many checks in 1 process, one after the other. The start of
Python and of our code is longer than most checks.

It reads 1 line for each check: the name of the tool, and its words. All that
the check says goes to the output. Then ENDED, the status and the options that
the checks took come, and nothing else has the letter 0. If a check ends the
process, the output ends too.

requests A program that a check starts gets the input of this process. So the
         requests go to another handle, and the input is empty.
main     A check gives back each folder that it holds, as at the end of a
         process.
"""
import json
import os
import sys
import traceback

from core.arguments import FOR_CHECKS, TAKEN, arguments, hand_on
from core.locks import folders_left
from core.tool_runs import need_turned, run_tool

ENDED = '\0ended '


def requests():
    given = os.fdopen(os.dup(sys.stdin.fileno()), encoding='utf-8')
    with open(os.devnull, encoding='utf-8') as empty:
        need_turned(empty.fileno(), sys.stdin)
    return given


def main():
    args = arguments(*FOR_CHECKS)
    hand_on(args)
    for line in requests():
        tool, *words = json.loads(line)
        try:
            status = run_tool(tool, ['--root', str(args.root), *words])
        except Exception:
            traceback.print_exc()
            status = 1
        folders_left()
        sys.stderr.flush()
        print('%s%d %s' % (ENDED, status, ' '.join(sorted(TAKEN))), flush=True)
