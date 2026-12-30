# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tool_commands starts other programs and other tools.

tool_command  A tool runs in a process of its own, so it reads its own options.
compiler_env  On Windows, each start of clang looks for gcc in each folder of
              PATH. With 27 folders, that is half of its time. So it gets the
              folder of the system only.
whole_path    Gives a step of the build the PATH of the user again.
status        Windows gives a crash as a large number. Its hexadecimal form is
              the one that its documents name.
run           Ends the tool with the full command and its output, if the
              command fails. Windows starts no command of 32,768 characters.
"""
import os
import subprocess
import sys

from core.folders import HERE
from core.report import die


def status(code):
    return '%d (0x%08X)' % (code, code & 0xFFFFFFFF)


WHOLE_PATH = 'C23_WHOLE_PATH'


def compiler_env():
    env = dict(os.environ)
    if os.name == 'nt':
        env.setdefault(WHOLE_PATH, env.get('PATH', ''))
        env['PATH'] = os.path.join(env.get('SYSTEMROOT', ''), 'System32')
    return env


def whole_path():
    if WHOLE_PATH in os.environ:
        os.environ['PATH'] = os.environ.pop(WHOLE_PATH)


def tool_command(tool):
    return [sys.executable, str(HERE / 'project.py'), tool]


def run(argv, root, env=None):
    try:
        done = subprocess.run(argv, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    except OSError as error:
        die('%s did not start, with %d characters of arguments: %s' % (argv[0], len(' '.join(argv)), error))
    said = done.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
    if done.returncode:
        die('%s\n  ended with %s\n%s' % (' '.join(argv), status(done.returncode), said))
    sys.stdout.write(said)
