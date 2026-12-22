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

SAID = ('the description starts with', 'no fault in', 'not checked', 'is gone', 'may be kept', 'more than 1 line')


def git(repo, *more, env=None):
    done = subprocess.run(['git', '-C', str(repo)] + list(more), capture_output=True, text=True, env=env)
    return done.returncode, [line.strip() for line in (done.stdout + done.stderr).splitlines() if line.strip()]


def committed(repo, place, verb, count, more=(), env=None):
    (repo / ('%s.txt' % count)).write_text('change %d\n' % count, encoding='utf-8')
    git(repo, 'add', '-A')
    message = ['-m', 'fix(test): %s the change %d' % (verb, count)] if verb else []
    status, lines = git(repo, 'commit', '-q', *message, *more, env=env)
    said = [line for line in lines if any(text in line for text in SAID)]
    print('%s: the verb %s: %s, and the hook said: %s' % (place, verb or 'of the editor', 'refused' if status else 'made',
                                                          ' | '.join(said) if said else 'nothing'))


def fetched(root, repo):
    done = subprocess.run([sys.executable, str(root / '.toolchain' / 'tools' / 'fetch.py'), '--root', str(repo)],
                          capture_output=True, text=True)
    print('fetch ended with %d' % done.returncode)
    for line in (done.stdout + done.stderr).splitlines():
        if 'hook' in line or done.returncode:
            print(line)


def stamp(path):
    return (path.stat().st_mtime_ns, path.stat().st_ino) if path.is_file() else None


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


def editor(case, lines):
    script = case / 'editor.py'
    script.write_text('import sys\nfrom pathlib import Path\npath = Path(sys.argv[1])\n'
                      'path.write_text(%r + path.read_text(encoding="utf-8"), encoding="utf-8")\n' % lines,
                      encoding='utf-8')
    return dict(os.environ, GIT_EDITOR='"%s" "%s"' % (Path(sys.executable).as_posix(), script.as_posix()))


def main():
    root, case, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    repo, other = made(root, case), case / 'other'
    _, hooks = git(repo, 'rev-parse', '--path-format=absolute', '--git-path', 'hooks')
    hook = Path(hooks[0]) / 'commit-msg'
    if mode == 'foreign':
        hook.write_text('#!/bin/sh\nexit 0\n', encoding='utf-8', newline='\n')
    if mode in ('outside', 'inside'):
        folder = case / 'shared' if mode == 'outside' else repo / '.git' / 'kept_hooks'
        git(repo, 'config', 'core.hooksPath', str(folder))
        hook = folder / 'commit-msg'
    if mode != 'none':
        fetched(root, repo)
    print('the hook after fetch: %s' % ('there' if hook.is_file() else 'missing'))
    if mode in ('again', 'again-edited'):
        before = stamp(hook)
        if mode == 'again-edited':
            hook.write_text(hook.read_text(encoding='utf-8') + '# edited\n', encoding='utf-8', newline='\n')
        fetched(root, repo)
        print('the hook after a second fetch: %s' % ('unchanged' if stamp(hook) == before else 'written again'))
        return
    if mode in ('gone', 'gone-not'):
        text = hook.read_text(encoding='utf-8')
        start = text.index('python=') + len('python=')
        end = text.index('\n', start)
        if mode == 'gone':
            hook.write_text(text[:start] + "'%s'" % (case / 'nowhere' / 'python').as_posix() + text[end:],
                            encoding='utf-8', newline='\n')
        committed(repo, 'the checkout', 'make', 1)
        return
    if mode in ('note', 'note-not'):
        committed(repo, 'the checkout', 'make', 1, ['-m', '# a note'] if mode == 'note' else [])
        return
    if mode in ('scissors', 'scissors-two'):
        lines = 'fix(test): make the change 1\n' + ('and a second line\n' if mode == 'scissors-two' else '')
        committed(repo, 'the checkout', '', 1, ['-v'], env=editor(case, lines))
        return
    git(repo, 'worktree', 'add', '-q', '-b', 'side', str(other))
    if mode in ('fallback', 'fallback-not'):
        if mode == 'fallback':
            (other / '.toolchain' / 'tools' / 'commits.py').write_text('import sys\n', encoding='utf-8')
        committed(other, 'a worktree', 'let', 1)
        return
    for place, folder in (('the checkout', repo), ('a worktree', other)):
        committed(folder, place, 'let', 1)
        committed(folder, place, 'make', 2)


if __name__ == '__main__':
    main()
