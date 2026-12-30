# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""git asks git about the repository of a project.

TAG         The tag of a release: v1.2.3, or part-v1.2.3 for 1 part.
repository  False for a folder inside a repository of something else, such as
            a small project in a build folder. False with no git too.
base        The last commit that HEAD shares with the branch on the server,
            or with the branch here if the server has none.
"""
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
