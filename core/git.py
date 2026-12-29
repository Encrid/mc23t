# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re
import shutil
import subprocess
from pathlib import Path

TAG = re.compile(r'(?:([a-z0-9_]+)-)?v\d+\.\d+\.\d+')


def repository(root):
    if not shutil.which('git'):
        return False
    top = subprocess.run(['git', '-C', str(root), 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    return not top.returncode and Path(top.stdout.strip()).resolve() == Path(root).resolve()


def base(root, branch):
    for name in ('origin/' + branch, branch):
        done = subprocess.run(['git', '-C', str(root), 'merge-base', 'HEAD', name], capture_output=True, text=True)
        if not done.returncode:
            return done.stdout.strip()
    return None
