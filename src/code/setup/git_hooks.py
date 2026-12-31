# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""git_hooks writes the hooks that check a commit message when git makes the
commit, and the project before git pushes it. The CI is not the first to see
a fault.

MARK    The hook with this text is ours. A hook without it is of the user, and
        stays. A changed text makes a stranger of each installed hook.
HOOKS   For each hook of git: the command of project.py that it runs, and the
        arguments that the command gets.
SCRIPT  Runs the tools of the worktree that makes the commit. An old branch
        without them passes, with a message. The project.py of a project with a
        pin has chosen_tools, and an older one names each command itself.
main    project.py runs it after each fetch.
hooked  Writes no hook into a folder outside the repository. Each repository
        of the machine can use that folder, and would run this code.
"""
import shlex
import subprocess
import sys
from pathlib import Path

from core.arguments import arguments
from core.git import repository

MARK = 'mc23t: project.py fetch writes this hook'
HOOKS = {'commit-msg': ('message', ' "$1"'), 'pre-push': ('check', '')}
SCRIPT = """#!/bin/sh
# {mark}, which runs {command}.
# -E and -s keep the variables and the site of the user out of Python.
python={python}
project="$(git rev-parse --show-toplevel)/project.py"
if ! grep -q -F -e "'{command}'" -e "def chosen_tools(" "$project" 2>/dev/null; then
    echo "{command} did not run: the worktree has no project.py with this command" >&2
    exit 0
fi
if [ ! -f "$python" ]; then
    echo "the Python of fetch is gone: run project.py fetch again" >&2
    exit 1
fi
exec "$python" -E -s "$project" {command}{given}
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
        print('no hook is written: core.hooksPath names a folder outside the repository, and each '
              'repository that uses that folder would run it')
        return
    for name, (command, given) in HOOKS.items():
        installed(folder / name, SCRIPT.format(mark=MARK, command=command, given=given,
                                               python=shlex.quote(Path(sys.executable).as_posix())), command)


def installed(hook, text, command):
    if hook.is_file() and MARK not in hook.read_text(encoding='utf-8', errors='replace'):
        print('the hook %s is not ours: it stays, and git does not run %s' % (hook.name, command))
        return
    hook.parent.mkdir(parents=True, exist_ok=True)
    if not hook.is_file() or hook.read_text(encoding='utf-8', errors='replace') != text:
        hook.write_text(text, encoding='utf-8', newline='\n')
    hook.chmod(0o755)
    print('the hook %s runs %s' % (hook.name, command))


def main():
    hooked(arguments().root)
