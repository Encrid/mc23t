# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tool_commands starts other programs and other tools.

COMMANDS      The words that a person types. Each other tool has its own name
              as the command.
is_tool       A text of a file can hold a main too, as the first files of a
              new project do. The main of commands is for all tools.
tool_command  A tool runs in a process of its own, so it reads its own options.
compiler_env  A compiler gets only the folders of PATH that it needs.
whole_path    Gives a step of the build the PATH of the user again.
status        Windows gives a crash as a large number. Its hexadecimal form is
              the one that its documents name.
run           Ends the tool with the full command and its output, if the
              command fails. Windows starts no command of 32,768 characters.
"""
import ast
import os
import re
import subprocess
import sys

from core.folders import SOURCE
from core.machine import SYSTEM
from core.report import die

COMMANDS = {'fetch': ['fetch'], 'build': ['build'], 'pack': ['build', '--pack'], 'join': ['build', '--join'],
            'test': ['test'], 'check': ['check'], 'clean': ['clean'], 'distclean': ['clean', '--all'],
            'cla': ['contributor_agreement'], 'message': ['commit_messages', '--hook']}


def is_tool(path):
    return any(isinstance(one, ast.FunctionDef) and one.name == 'main' and not one.args.args
               for one in ast.parse(path.read_text(encoding='utf-8')).body)


def tool_path(tool):
    found = SOURCE.rglob(tool + '.py') if re.fullmatch('[a-z0-9_]+', tool) else ()
    return next(filter(is_tool, found), None)


def status(code):
    return '%d (0x%08X)' % (code, code & 0xFFFFFFFF)


WHOLE_PATH = 'MTC_WHOLE_PATH'


def compiler_env():
    whole = os.environ.get('PATH', '')
    return {WHOLE_PATH: whole, **os.environ, 'PATH': SYSTEM.compiler_path(whole)}


def whole_path():
    if WHOLE_PATH in os.environ:
        os.environ['PATH'] = os.environ.pop(WHOLE_PATH)


def tool_command(tool):
    return [sys.executable, str(SOURCE / 'commands.py'), tool]


def run(argv, root, env=None):
    try:
        done = subprocess.run(argv, cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, env=env)
    except OSError as error:
        die('%s did not start, with %d characters of arguments: %s' % (argv[0], len(' '.join(argv)), error))
    said = done.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
    if done.returncode:
        die('%s\n  ended with %s\n%s' % (' '.join(argv), status(done.returncode), said))
    print(said, end='')
