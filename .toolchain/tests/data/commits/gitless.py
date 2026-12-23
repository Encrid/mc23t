# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import subprocess
import sys
from pathlib import Path


def made(case):
    repo = case / 'repo'
    try:
        repo.mkdir(parents=True)
    except FileExistsError:
        sys.exit('gitless.py: %s exists: give an empty folder' % repo.as_posix())
    env = dict(os.environ, GIT_CONFIG_GLOBAL=str(case / 'none'), GIT_CONFIG_NOSYSTEM='1',
               GIT_AUTHOR_NAME='c23', GIT_AUTHOR_EMAIL='c23@example.com',
               GIT_COMMITTER_NAME='c23', GIT_COMMITTER_EMAIL='c23@example.com')
    for argv in (['init', '-q', '-b', 'side'], ['commit', '-q', '--allow-empty', '-m', 'fix(test): make the change 1']):
        subprocess.run(['git', '-C', str(repo)] + argv, env=env, check=True)
    return repo


def main():
    root, case, mode, more = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4:]
    repo = made(case)
    env = dict(os.environ, PATH=str(case)) if mode == 'nogit' else dict(os.environ)
    tool = root / '.toolchain' / 'tools' / 'commits.py'
    done = subprocess.run([sys.executable, str(tool), '--root', str(repo)] + more, env=env)
    sys.exit(done.returncode)


if __name__ == '__main__':
    main()
