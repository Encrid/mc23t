# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tool_commands starts other programs and other tools.

COMMANDS      The words that a person types. Each other tool has its own name
              as the command.
tool_command  A tool runs in a process of its own, so it reads its own options.
compiler_env  A compiler gets only the folders of PATH that it needs.
whole_path    Gives a step of the build the PATH of the user again.
status        Windows gives a crash as a large number. Its hexadecimal form is
              the one that its documents name.
ended_with    The number that a command ends with, and what it wrote.
run           Ends the tool with the full command and its output, if the
              command fails. Windows starts no command of 32,768 characters.
"""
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


def tool_path(tool):
    found = SOURCE.rglob(tool + '.py') if re.fullmatch('[a-z0-9_]+', tool) else ()
    return next((path for path in found if '\ndef main(' in path.read_text(encoding='utf-8')), None)


def status(code):
    return '%d (0x%08X)' % (code, code & 0xFFFFFFFF)


WHOLE_PATH = 'C23_WHOLE_PATH'


def compiler_env():
    whole = os.environ.get('PATH', '')
    return {WHOLE_PATH: whole, **os.environ, 'PATH': SYSTEM.compiler_path(whole)}


def whole_path():
    if WHOLE_PATH in os.environ:
        os.environ['PATH'] = os.environ.pop(WHOLE_PATH)


def tool_command(tool):
    return [sys.executable, str(SOURCE / 'commands.py'), tool]


def ended_with(argv, root, env=None, most=None):
    try:
        done = subprocess.run(argv, cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, env=env, timeout=most)
    except subprocess.TimeoutExpired:
        die('%s did not end in %d seconds' % (' '.join(argv), most))
    except OSError as error:
        die('%s did not start, with %d characters of arguments: %s' % (argv[0], len(' '.join(argv)), error))
    return done.returncode, done.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')


def run(argv, root, env=None):
    code, said = ended_with(argv, root, env)
    if code:
        die('%s\n  ended with %s\n%s' % (' '.join(argv), status(code), said))
    sys.stdout.write(said)
