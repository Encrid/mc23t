# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tool_runs runs a tool in this process, and reads how it ends.

run_tool  Runs the tool in this process. A tool that ends with a text writes it
          to the errors and gives 1, as Python does.
options_of
          The options that a command takes: its tool tells them when it refuses
          one. So no other place lists them. A program of the build has none.
          An option that is given can change what else the command takes.

refused_file
          A file that the system refuses is no fault of a tool, so the person
          gets its name and the reason.
output_read
          A program can stop reading the output, as head does. The rest of it
          then goes nowhere, and the command ends with 1.
need_turned
          The stream then reads or writes at the place of the handle.
"""
import contextlib
import importlib
import io
import os
import sys

from core.arguments import TELLS
from core.folders import SOURCE
from core.report import die, need_nothing
from core.tool_commands import COMMANDS, tool_path


def run_tool(tool, given, named=False):
    path = tool_path(tool) or sys.exit('project.py: name a command: ' + ' '.join(COMMANDS))
    sys.argv = [str(path)] + given
    try:
        if named:
            print(path.name, flush=True)
        module = importlib.import_module('.'.join(path.relative_to(SOURCE).with_suffix('').parts))
        need_nothing(module.main(), path.name)
    except SystemExit as end:
        if isinstance(end.code, str):
            print(end.code, file=sys.stderr, flush=True)
        return 1 if isinstance(end.code, str) else end.code or 0
    except OSError as error:
        return refused_file(path.name, error)
    return 0


def options_of(command, given=()):
    tool, *first = COMMANDS.get(command, [command])
    before, said = sys.argv, io.StringIO()
    with contextlib.redirect_stderr(said):
        status = run_tool(tool, [*first, '--none', *given])
    sys.argv = before
    return said.getvalue().partition(TELLS)[2].split() if status else []


def refused_file(tool, error):
    if output_read():
        named = error.filename or 'the system'
        print('%s: %s: %s' % (tool, named, error.strerror or error), file=sys.stderr, flush=True)
    return 1


def output_read():
    try:
        sys.stdout.flush()
    except OSError:
        need_turned(os.open(os.devnull, os.O_WRONLY), sys.stdout)
        return False
    return True


def need_turned(handle, stream):
    if os.dup2(handle, stream.fileno()) != stream.fileno():
        die('%s does not go to a different place' % stream.name)
