# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tool_runs runs a tool in this process, and reads how it ends.

run_tool  Runs the tool in this process. A tool that ends with a text writes it
          to the errors and gives 1, as Python does.
refused_file
          A file that the system refuses is no fault of a tool, so the person
          gets its name and the reason.
output_read
          A program can stop reading the output, as head does. The rest of it
          then goes nowhere, and the command ends with 1.
"""
import importlib
import os
import sys

from core.folders import SOURCE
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
