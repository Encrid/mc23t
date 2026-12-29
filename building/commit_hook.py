# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""commit_hook writes the hook that checks each commit message when git makes the
commit, and not only in the CI.

MARK    The hook with this text is ours. A hook without it is of the user, and
        stays. A changed text makes a stranger of each installed hook.
HOOK    Runs the tools of the worktree that makes the commit. An old branch
        without them passes, with a message.
hooked  Writes no hook into a folder outside the repository. Each repository
        of the machine can use that folder, and would run this code.
"""
import shlex
import subprocess
import sys
from pathlib import Path

from core.git import repository

MARK = 'mc23t: project.py fetch writes this hook'
HOOK = """#!/bin/sh
# %s, which checks the message of each commit.
# -E and -s keep the variables and the site of the user out of Python.
python=%s
project="$(git rev-parse --show-toplevel)/project.py"
if ! grep -q -F -e "'message'" "$project" 2>/dev/null; then
    echo "commit message not checked: the worktree has no project.py with the command message" >&2
    exit 0
fi
if [ ! -f "$python" ]; then
    echo "the Python of fetch is gone: run project.py fetch again" >&2
    exit 1
fi
exec "$python" -E -s "$project" message "$1"
"""


def git_path(root, *more):
    done = subprocess.run(['git', '-C', str(root), 'rev-parse', '--path-format=absolute'] + list(more),
                          capture_output=True, text=True)
    return None if done.returncode else Path(done.stdout.strip()).resolve()


def hooked(root):
    if not repository(root):
        return
    folder, common = git_path(root, '--git-path', 'hooks'), git_path(root, '--git-common-dir')
    if not (folder and common):
        return
    if not folder.is_relative_to(common):
        print('the hook commit-msg is not written: core.hooksPath names a folder outside the repository, and each '
              'repository that uses that folder would run it')
        return
    hook, text = folder / 'commit-msg', HOOK % (MARK, shlex.quote(Path(sys.executable).as_posix()))
    if hook.is_file() and MARK not in hook.read_text(encoding='utf-8', errors='replace'):
        print('the hook commit-msg is not the hook of mc23t: it stays, and git checks no commit message')
        return
    hook.parent.mkdir(parents=True, exist_ok=True)
    if not hook.is_file() or hook.read_text(encoding='utf-8', errors='replace') != text:
        hook.write_text(text, encoding='utf-8', newline='\n')
    hook.chmod(0o755)
    print('the hook commit-msg checks each commit message')
