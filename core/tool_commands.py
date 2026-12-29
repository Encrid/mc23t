# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import sys

from core.folders import HERE
from core.report import die


def status(code):
    return '%d (0x%08X)' % (code, code & 0xFFFFFFFF)


def tool_command(tool):
    return [sys.executable, str(HERE / 'project.py'), tool]


def run(argv, root, env=None):
    done = subprocess.run(argv, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    said = done.stdout.decode('utf-8', 'replace').replace('\r\n', '\n')
    if done.returncode:
        die('%s\n  ended with %s\n%s' % (' '.join(argv), status(done.returncode), said))
    sys.stdout.write(said)
