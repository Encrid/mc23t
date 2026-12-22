# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import shutil
import subprocess
import sys
from pathlib import Path

FAULT = 'the description starts with'


def git(repo, *more):
    done = subprocess.run(['git', '-C', str(repo)] + list(more), capture_output=True, text=True)
    return done.returncode, [line.strip() for line in (done.stdout + done.stderr).splitlines() if line.strip()]


def committed(repo, place, verb, count):
    (repo / ('%s.txt' % count)).write_text('change %d\n' % count, encoding='utf-8')
    git(repo, 'add', '-A')
    status, lines = git(repo, 'commit', '-q', '-m', 'fix(test): %s the change %d' % (verb, count))
    said = [line for line in lines if FAULT in line or line.startswith('no fault in')]
    if status:
        print('%s: the verb %s: refused: %s' % (place, verb, said[0] if said else 'no fault named'))
    else:
        print('%s: the verb %s: made, and the hook said: %s' % (place, verb, said[0] if said else 'nothing'))


def main():
    root, case, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    repo, other = case / 'repo', case / 'other'
    shutil.rmtree(repo, ignore_errors=True)
    shutil.copytree(root / '.toolchain', repo / '.toolchain', ignore=shutil.ignore_patterns('tests', 'docs',
                                                                                             '__pycache__'))
    git(case, 'init', '-q', '-b', 'main', str(repo))
    for key, value in (('user.name', 'hook'), ('user.email', 'hook@example.invalid'), ('core.autocrlf', 'false')):
        git(repo, 'config', key, value)
    git(repo, 'add', '-A')
    git(repo, 'commit', '-q', '-m', 'feat(test): add the toolchain')
    _, hooks = git(repo, 'rev-parse', '--path-format=absolute', '--git-path', 'hooks')
    if mode == 'foreign':
        (Path(hooks[0]) / 'commit-msg').write_text('#!/bin/sh\nexit 0\n', encoding='utf-8', newline='\n')
    if mode in ('fetch', 'foreign'):
        done = subprocess.run([sys.executable, str(root / '.toolchain' / 'tools' / 'fetch.py'), '--root', str(repo)],
                              capture_output=True, text=True)
        print('fetch ended with %d' % done.returncode)
        for line in done.stdout.splitlines():
            if 'hook' in line:
                print(line)
    print('the hook after fetch: %s' % ('there' if hooks and (Path(hooks[0]) / 'commit-msg').is_file() else 'missing'))
    git(repo, 'worktree', 'add', '-q', '-b', 'side', str(other))
    for place, folder in (('the checkout', repo), ('a worktree', other)):
        committed(folder, place, 'let', 1)
        committed(folder, place, 'make', 2)


if __name__ == '__main__':
    main()
