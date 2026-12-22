# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Makes a repository with 1 good commit in the folder of the case, then runs commits.py on it.
# With the mode nogit, PATH is the folder of the case, which holds no git. With the mode git, PATH stays.
# The arguments after the mode go to commits.py.


def made(case):
    repo = case / 'repo'
    shutil.rmtree(repo, ignore_errors=True)
    repo.mkdir(parents=True)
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
    done = subprocess.run([sys.executable, str(root / '.toolchain' / 'tools' / 'commits.py'), '--root', str(repo)] + more,
                          env=env)
    sys.exit(done.returncode)


if __name__ == '__main__':
    main()
