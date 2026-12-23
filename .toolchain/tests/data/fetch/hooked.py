# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

CONFLICTS = ('merge-no-edit', 'merge-edit')
SAID = ('the description starts with', 'no fault in', 'may be kept')


def git(repo, *more, env=None):
    done = subprocess.run(['git', '-C', str(repo)] + list(more), capture_output=True, text=True, env=env)
    return done.returncode, [line.strip() for line in (done.stdout + done.stderr).splitlines() if line.strip()]


def committed(repo, place, verb):
    (repo / 'change.txt').write_text('a change\n', encoding='utf-8')
    git(repo, 'add', '-A')
    status, lines = git(repo, 'commit', '-q', '-m', 'fix(test): %s the change' % verb)
    said = [line for line in lines if any(text in line for text in SAID)]
    print('%s: the verb %s: %s, and the hook said: %s' % (place, verb, 'refused' if status else 'made',
                                                          ' | '.join(said) if said else 'nothing'))


def fetched(root, repo):
    done = subprocess.run([sys.executable, str(root / '.toolchain' / 'tools' / 'fetch.py'), '--root', str(repo)],
                          capture_output=True, text=True)
    print('fetch ended with %d' % done.returncode)
    for line in (done.stdout + done.stderr).splitlines():
        if 'hook' in line or done.returncode:
            print(line)


def made(root, case):
    repo = case / 'repo'
    shutil.rmtree(repo, ignore_errors=True)
    shutil.copytree(root / '.toolchain', repo / '.toolchain', ignore=shutil.ignore_patterns('tests', 'docs',
                                                                                             '__pycache__'))
    targets(root, repo)
    git(case, 'init', '-q', '-b', 'main', str(repo))
    for key, value in (('user.name', 'hook'), ('user.email', 'hook@example.invalid'), ('core.autocrlf', 'false')):
        git(repo, 'config', key, value)
    git(repo, 'add', '-A')
    git(repo, 'commit', '-q', '-m', 'feat(test): add the toolchain')
    return repo


def targets(root, repo):
    project = repo / '.toolchain' / 'project.toml'
    every = tomllib.loads((root / '.toolchain' / 'toolchain.toml').read_text(encoding='utf-8'))['targets']
    text, count = re.subn(r'(?m)^targets = .*$', 'targets = [%s]' % ', '.join('"%s"' % name for name in every),
                          project.read_text(encoding='utf-8'), count=1)
    if count != 1:
        sys.exit('hooked.py: the project.toml of the template has no targets line')
    project.write_text(text, encoding='utf-8', newline='\n')


def sides(repo):
    git(repo, 'branch', 'side')
    (repo / 'x.txt').write_text('one\n', encoding='utf-8')
    git(repo, 'add', '-A')
    git(repo, 'commit', '-q', '-m', 'fix(test): make the change 1')
    git(repo, 'checkout', '-q', 'side')
    (repo / 'x.txt').write_text('two\n', encoding='utf-8')
    git(repo, 'add', '-A')
    git(repo, 'commit', '-q', '-m', 'fix(test): make the change 2')
    git(repo, 'checkout', '-q', 'main')


def conflicted(repo, mode):
    git(repo, 'merge', 'side')
    (repo / 'x.txt').write_text('three\n', encoding='utf-8')
    git(repo, 'add', '-A')
    _, place = git(repo, 'rev-parse', '--absolute-git-dir')
    message = Path(place[0]) / 'MERGE_MSG'
    rest = message.read_text(encoding='utf-8').split('\n', 1)[1]
    message.write_text('fix(test): make the change 3\n' + rest, encoding='utf-8', newline='\n')
    more, env = (['commit', '--no-edit'], None) if mode == 'merge-no-edit' else (['commit'], dict(os.environ,
                                                                                                GIT_EDITOR='true'))
    status, lines = git(repo, *more, env=env)
    said = [line for line in lines if any(text in line for text in SAID)]
    print('the commit after a conflict: %s, and the hook said: %s' % ('refused' if status else 'made',
                                                                      ' | '.join(said) if said else 'nothing'))


def main():
    root, case, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    if mode not in ('bad', 'bad-none') + CONFLICTS:
        sys.exit('hooked.py: no mode %s' % mode)
    os.environ.update(GIT_CONFIG_GLOBAL=str(case / 'none'), GIT_CONFIG_NOSYSTEM='1')
    repo, other = made(root, case), case / 'other'
    if mode in CONFLICTS:
        sides(repo)
    if mode != 'bad-none':
        fetched(root, repo)
    if mode in CONFLICTS:
        conflicted(repo, mode)
        return
    git(repo, 'worktree', 'add', '-q', '-b', 'side', str(other))
    for place, folder in (('the checkout', repo), ('a worktree', other)):
        committed(folder, place, 'let')


if __name__ == '__main__':
    main()
