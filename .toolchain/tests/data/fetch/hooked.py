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

CONFLICTS = ('conflict', 'conflict-whitespace', 'pick-no-edit', 'pick-m', 'merge-no-edit', 'merge-edit')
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
    merged = mode.startswith('merge')
    git(repo, *(['merge', 'side'] if merged else ['cherry-pick', 'side']))
    (repo / 'x.txt').write_text('three\n', encoding='utf-8')
    git(repo, 'add', '-A')
    if merged:
        _, place = git(repo, 'rev-parse', '--absolute-git-dir')
        message = Path(place[0]) / 'MERGE_MSG'
        rest = message.read_text(encoding='utf-8').split('\n', 1)[1]
        message.write_text('fix(test): make the change 3\n' + rest, encoding='utf-8', newline='\n')
    if mode == 'conflict-whitespace':
        git(repo, 'config', 'commit.cleanup', 'whitespace')
    edited = dict(os.environ, GIT_EDITOR='true')
    commands = {'conflict': (['cherry-pick', '--continue'], edited),
                'conflict-whitespace': (['cherry-pick', '--continue'], edited),
                'pick-no-edit': (['cherry-pick', '--continue', '--no-edit'], None),
                'pick-m': (['commit', '-m', 'fix(test): make the change 2', '-m', '# x'], None),
                'merge-no-edit': (['commit', '--no-edit'], None),
                'merge-edit': (['commit'], edited)}
    more, env = commands[mode]
    status, lines = git(repo, *more, env=env)
    said = [line for line in lines if any(text in line for text in SAID)]
    print('the commit after a conflict: %s, and the hook said: %s' % ('refused' if status else 'made',
                                                                      ' | '.join(said) if said else 'nothing'))


def main():
    root, case, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    if mode in ('machine', 'machine-leaky'):
        machine = case / 'machine.gitconfig'
        machine.parent.mkdir(parents=True, exist_ok=True)
        machine.write_text('[core]\n\thooksPath = %s\n' % (case / 'shared').as_posix(), encoding='utf-8')
        os.environ['GIT_CONFIG_GLOBAL'] = str(machine)
    if mode != 'machine-leaky':
        os.environ.update(GIT_CONFIG_GLOBAL=str(case / 'none'), GIT_CONFIG_NOSYSTEM='1')
    repo, other = made(root, case), case / 'other'
    _, hooks = git(repo, 'rev-parse', '--path-format=absolute', '--git-path', 'hooks')
    hook = Path(hooks[0]) / 'commit-msg'
    if mode == 'foreign':
        hook.write_text('#!/bin/sh\nexit 0\n', encoding='utf-8', newline='\n')
    if mode in ('outside', 'inside'):
        folder = case / 'shared' if mode == 'outside' else repo / '.git' / 'kept_hooks'
        git(repo, 'config', 'core.hooksPath', str(folder))
        hook = folder / 'commit-msg'
    if mode in CONFLICTS:
        sides(repo)
    if mode not in ('none', 'good-none', 'bad-none'):
        fetched(root, repo)
    print('the hook after fetch: %s' % ('there' if hook.is_file() else 'missing'))
    if mode in ('machine', 'machine-leaky', 'written', 'none', 'outside', 'inside'):
        return
    if mode in ('foreign', 'foreign-not'):
        committed(repo, 'the checkout', 'let', 1)
        return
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
    if mode in CONFLICTS:
        conflicted(repo, mode)
        return
    if mode in ('strip', 'strip-not'):
        if mode == 'strip':
            git(repo, 'config', 'commit.cleanup', 'strip')
        committed(repo, 'the checkout', 'make', 1, ['-m', '# a note'])
        return
    if mode in ('core-editor', 'core-editor-not'):
        git(repo, 'config', 'core.editor', editor(case, '')['GIT_EDITOR'])
        git(repo, 'config', 'commit.status', 'false')
        unset = {name: value for name, value in os.environ.items() if name != 'GIT_EDITOR'}
        more = ['-m', '# a note'] + (['-e'] if mode == 'core-editor' else [])
        committed(repo, 'the checkout', 'make', 1, more, env=unset)
        return
    if mode in ('verbatim', 'verbatim-not'):
        if mode == 'verbatim':
            git(repo, 'config', 'commit.cleanup', 'verbatim')
        committed(repo, 'the checkout', '', 1, [], env=editor(case, 'fix(test): make the change 1\n#\n# a note\n'))
        return
    if mode in ('scissors', 'scissors-two'):
        lines = 'fix(test): make the change 1\n' + ('and a second line\n' if mode == 'scissors-two' else '')
        committed(repo, 'the checkout', '', 1, ['-v'], env=editor(case, lines))
        return
    git(repo, 'worktree', 'add', '-q', '-b', 'side', str(other))
    if mode in ('old-message', 'old-message-not'):
        if mode == 'old-message':
            tool = other / '.toolchain' / 'tools' / 'commits.py'
            text = tool.read_text(encoding='utf-8').replace("'--hook'", "'--old'").replace('args.hook', 'args.old')
            tool.write_text(text, encoding='utf-8')
        git(other, 'config', 'core.editor', editor(case, '')['GIT_EDITOR'])
        git(other, 'config', 'commit.status', 'false')
        unset = {name: value for name, value in os.environ.items() if name != 'GIT_EDITOR'}
        committed(other, 'a worktree', 'make', 1, ['-m', '# a note', '-e'], env=unset)
        return
    if mode in ('fallback', 'fallback-not'):
        if mode == 'fallback':
            (other / '.toolchain' / 'tools' / 'commits.py').write_text('import sys\n', encoding='utf-8')
        committed(other, 'a worktree', 'let', 1)
        return
    if mode not in ('good', 'good-none', 'bad', 'bad-none'):
        sys.exit('hooked.py: no mode %s' % mode)
    for place, folder in (('the checkout', repo), ('a worktree', other)):
        committed(folder, place, 'make' if mode.startswith('good') else 'let', 1)


if __name__ == '__main__':
    main()
