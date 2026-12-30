# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""commands runs each command and each tool. project.py starts it for a person,
and a tool starts it for its children.

run_tool  Runs the tool in this process. A tool that ends with a text writes it
          to the errors and gives 1, as Python does.
refused_file
          A file that the system refuses is no fault of a tool, so the person
          gets its name and the reason.
output_read
          A program can stop reading the output, as head does. The rest of it
          then goes nowhere, and the command ends with 1.
main      fetch also writes the hooks of git. check also reads the case files,
          as test does. Then it names the groups of cases that test the change.
          A person runs only those. clean gets no temporary folder, since it
          removes the folder that holds it.
"""
import argparse
import importlib
import os
import sys
from pathlib import Path

from core.folders import SOURCE, keep_inside, start_root
from core.tool_commands import COMMANDS, tool_path


def run_tool(tool, given, named=False):
    path = tool_path(tool) or sys.exit('project.py: name a command: ' + ' '.join(COMMANDS))
    sys.argv = [str(path)] + given
    try:
        if named:
            print(path.name, flush=True)
        importlib.import_module('.'.join(path.relative_to(SOURCE).with_suffix('').parts)).main()
    except SystemExit as end:
        if isinstance(end.code, str):
            print(end.code, file=sys.stderr, flush=True)
        return 1 if isinstance(end.code, str) else end.code or 0
    except OSError as error:
        return refused_file(path.name, error)
    return 0


def refused_file(tool, error):
    if output_read():
        named = error.filename or 'the system'
        print('%s: %s: %s' % (tool, named, error.strerror or error), file=sys.stderr, flush=True)
    return 1


def output_read():
    try:
        sys.stdout.flush()
    except OSError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return False
    return True


def main(root):
    command, given = sys.argv[1] if len(sys.argv) > 1 else '', sys.argv[2:]
    tool, *first = COMMANDS.get(command, [command])
    rooted = argparse.ArgumentParser(allow_abbrev=False, add_help=False)
    rooted.add_argument('--root', type=Path, default=root)
    keep_inside(rooted.parse_known_args(given)[0].root.resolve(), tool != 'clean')
    status = run_tool(tool, first + given)
    more = ('git_hooks',) if command == 'fetch' and not status else ()
    if command == 'check' and '--only' not in given:
        more = ('case_files', 'affected_tests')
    for one in more:
        status = run_tool(one, [], command == 'check') or status
    sys.exit(status if output_read() else 1)


if __name__ == '__main__':
    main(start_root())
