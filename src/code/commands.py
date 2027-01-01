# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""commands runs each command and each tool. project.py starts it for a person,
and a tool starts it for its children.

main      fetch also writes the hooks of git. check also reads the case files,
          as test does. Then it names the groups of cases that test the change.
          A person runs only those.
own_group A stop of the command also ends each program that it started.
keep_inside
          clean gets no temporary folder, since it removes the folder that
          holds it. A wrong --root stops before the first folder.
"""
import sys
from pathlib import Path

from core.arguments import read_options
from core.folders import keep_inside, start_root
from core.languages import hide_variables
from core.process_groups import own_group
from core.settings import need_project
from core.tool_commands import COMMANDS
from core.tool_runs import output_read, run_tool


def main(root):
    own_group()
    command, given = sys.argv[1] if len(sys.argv) > 1 else '', sys.argv[2:]
    tool, *first = COMMANDS.get(command, [command])
    stated = read_options([('--root', {'type': Path})], given, some=True, allow_abbrev=False, add_help=False).root
    if stated:
        need_project(stated.resolve())
    keep_inside((stated or root).resolve(), tool != 'clean')
    hide_variables()
    status = run_tool(tool, first + given)
    more = ('git_hooks',) if command == 'fetch' and not status else ()
    if command == 'check' and '--only' not in given:
        more = ('case_files', 'affected_tests')
    for one in more:
        status = run_tool(one, [], command == 'check') or status
    sys.exit(status if output_read() else 1)


if __name__ == '__main__':
    main(start_root())
