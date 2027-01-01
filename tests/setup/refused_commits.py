# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""refused_commits: a commit with a wrong message and a push with a fault do not
leave the machine, and a right one passes. read_commits has the rule about the
commits that the check reads.

`fetch` writes the hooks into a drawn repository. On Linux, git itself runs them
with its shell, and the repository that gets the push is a folder. The guard of
Windows lets no shell of git start. There the rule reads the hook, and starts
the command of Python that the hook names. Its output says so.

FORMS     How a person gives the message, and what the hook then gets. git keeps
          a line with # if no editor opens, so it is a part of the message.
          A pick or a revert that goes on removes these lines, and so does
          the setting strip.
WRONG     1 fault of the words, so a red check stops git, and 2 of a line with #.
          read_commits has each other fault, since it needs no hook.
settled   The hooks that are there before `fetch`: an older one of ours goes, and
          one of the user stays. A folder of hooks for each repository of the
          machine gets none, and a folder below the top of a repository too.
          A worktree has the hooks of its clone. `fetch` starts git_hooks, so 1
          run of `fetch` is enough, and git_hooks alone does the rest.
holds     A run with a planted fault needs only the messages with its claim. 1
          of 2 seeds draws a project with no releases, so with 1 branch.
stopped   What the hook does if the worktree has no project.py, or an old one,
          and if its Python is gone. Only the real shell shows it.
"""
import platform
import shlex
import shutil

from projects.claims import claim
from projects.drawn_repository import committed, configured, pointed, repository
from projects.put_files import put_copy, put_data, put_text
from projects.small_projects import draw_project, files_of, unreleased
from projects.tools import fresh_variables
from setup.drawn_messages import message_of, table_rules
from setup.git_repository import GIT, git_run, need_git, started

HOOKS, MESSAGES = 'setup/git_hooks.py', 'checks/project/commit_messages.py'
LINUX = platform.system() != 'Windows'
TAKES, REFUSES = 'a message with the fault "%s" is refused', 'a good message in the form "%s" passes'
PUSH, OLDER_GOES = 'a push with a fault does not leave the machine', 'fetch writes over an older hook of ours'
THEIRS_STAYS, FAR = 'fetch leaves the hook of the user', 'fetch writes no hook outside of the repository'
BELOW = 'fetch writes no hook for a folder below the top'
NO_PROJECT, NO_PYTHON = 'the hook says that a worktree has no such command', 'the hook stops if its Python is gone'
FORMS = ('plain', 'editor', 'scissors', 'other sign', 'strip', 'a waiting pick', 'a waiting revert')
WAITS = {'a waiting pick': 'CHERRY_PICK_HEAD', 'a waiting revert': 'REVERT_HEAD'}
QUIET = ('plain', 'strip', *WAITS)
OWN_PYTHON = 'the hook reads no module of the user'
WRONG = ('long', 'kept sign', 'kept by a setting')
GOOD_PUSH, TOLD = 'a good push leaves the machine', 'git tells the end of a push'
WORKTREE = 'the hook runs in a worktree'
CLAIMS = (*(TAKES % one for one in WRONG), *(REFUSES % one for one in FORMS), PUSH, OWN_PYTHON, GOOD_PUSH, OLDER_GOES,
          THEIRS_STAYS, FAR, BELOW, NO_PROJECT, NO_PYTHON, TOLD, WORKTREE, GIT)
SHELL = {
    'the hook ends well after a red command': (
        HOOKS, 'exec "$python" -E -s "$project" {command}{given}',
        '"$python" -E -s "$project" {command}{given} || true', TAKES % 'long'),
    'the hook finds no command in project.py': (
        HOOKS, """-e "'{command}'" -e "def chosen_tools(\"""", '-e "no such text"', TAKES % 'long'),
    'the hook runs with no project.py': (
        HOOKS, '    exit 0\n', '    exit 1\n', NO_PROJECT),
    'the hook passes with no Python': (
        HOOKS, 'run project.py fetch again" >&2\n    exit 1', 'run project.py fetch again" >&2\n    exit 0',
        NO_PYTHON)}
FAULTS = {
    'a line with # is never a part of the message': (
        MESSAGES, "('GIT_EDITOR') != ':'", "('GIT_EDITOR') != 'x'", TAKES % 'kept sign'),
    'a line with # is always a part of the message': (
        MESSAGES, "('GIT_EDITOR') != ':'", "('GIT_EDITOR') == 'x'", REFUSES % 'editor'),
    'the setting commit.cleanup is not read': (
        MESSAGES, "if cleanup != 'default':", 'if False:', TAKES % 'kept by a setting'),
    'the setting strip leaves a line with #': (
        MESSAGES, "return cleanup == 'strip'", 'return False', REFUSES % 'strip'),
    'a pick that waits leaves a line with #': (
        MESSAGES, "('CHERRY_PICK_HEAD', 'REVERT_HEAD')", "('REVERT_HEAD',)", REFUSES % 'a waiting pick'),
    'a revert that waits leaves a line with #': (
        MESSAGES, "('CHERRY_PICK_HEAD', 'REVERT_HEAD')", "('CHERRY_PICK_HEAD',)", REFUSES % 'a waiting revert'),
    'the hook reads the variables of the user': (
        HOOKS, 'exec "$python" -E -s "$project"', 'exec "$python" "$project"', OWN_PYTHON),
    'the text below the scissors is a part of the message': (
        MESSAGES, 'lines[:lines.index(char + SCISSORS)] if', 'lines if', REFUSES % 'scissors'),
    'the sign of a comment is always #': (
        MESSAGES, "git_setting(root, 'core.commentChar', '#')", "'#'", REFUSES % 'other sign'),
    'the description can have any length': (
        MESSAGES, "if line and len(line.group(2).split()) > rules['words']:", 'if False:', TAKES % 'long'),
    'the hook does not give the message': (
        HOOKS, "('message', ' \"$1\"')", "('message', '')", REFUSES % 'plain'),
    'a push runs no check': (
        HOOKS, "('check', '')", "('commit_messages', '')", PUSH),
    'an older hook of ours stays': (
        HOOKS,
        "    text_given(hook, text, "
        "hook.read_text(encoding='utf-8', errors='replace') if hook.is_file() else None, 0o755)",
        '    text_given(hook, text, None, 0o755) if not hook.is_file() else None', OLDER_GOES),
    'a hook of the user goes': (
        HOOKS, 'if hook.is_file() and MARK not in', 'if False and MARK not in',
        THEIRS_STAYS),
    'each repository of the machine gets the hook': (
        HOOKS, 'if not folder.is_relative_to(common):', 'if False:', FAR),
    'a folder in a repository gets a hook': (
        HOOKS, 'if not repository(root):', 'if False:', BELOW)}
FAULTS_OF = {'Linux': SHELL}
CUT = ' ------------------------ >8 ------------------------'
OLDER = '#!/bin/sh\n# mc23t: project.py fetch writes this hook\nexit 1\n'
THEIRS = '#!/bin/sh\n# This hook is of the user.\nexit 0\n'
LOCAL = '[toolchain]\nfolder = "%s"\nstore = "%s"\n'


def given(form, text):
    sign = ';' if form == 'other sign' else '#'
    more = '\n%s Please enter the message.\n%s\n%s On branch work\n' % (sign, sign, sign)
    more += '%s%s\n%s Do not change it.\ndiff --git a/a b/a\n+x: y\n' % (sign, CUT, sign) if form == 'scissors' else ''
    return text + ('\n' if form == 'plain' else more)


def hook_words(root, name, *words):
    lines = (root / '.git' / 'hooks' / name).read_text(encoding='utf-8').splitlines()
    python = next(line for line in lines if line.startswith('python=')).partition('=')[2]
    names = {'$python': shlex.split(python)[0], '$project': (root / 'project.py').as_posix(),
             '$1': words[0] if words else ''}
    return [names.get(word, word) for word in shlex.split(lines[-1])[1:]]


def given_to_git(root, form, text, more=()):
    path = root / '.git' / 'COMMIT_EDITMSG'
    put_data(path, given(form, text).encode())
    env = {**fresh_variables(), **dict(more)}
    if not LINUX:
        env.update({'GIT_EDITOR': ':'} if form in QUIET else {})
        return started(hook_words(root, 'commit-msg', '.git/COMMIT_EDITMSG'), root, env)
    draft = root / '.git' / 'draft'
    put_data(draft, path.read_bytes())
    how = ['-F', str(draft), *['--cleanup=strip'] * (form in WAITS)] if form in QUIET else [
        '--edit', '-m', 'x', *['-v'] * (form == 'scissors')]
    env.update({} if form in QUIET else {'GIT_EDITOR': 'cp %s' % shlex.quote(str(draft))})
    return git_run(root, 'commit', '--allow-empty', *how, env=env)


def wrong_messages(draw, world, root, rules, first):
    fixed = {'kept sign': 'plain', 'kept by a setting': 'editor'}
    rows = [(form, '') for form in FORMS] + [(fixed.get(wrong) or draw.pick(FORMS), wrong) for wrong in WRONG]
    for form, wrong in draw.order(rows):
        text, what = message_of(draw, rules, wrong), TAKES % wrong if wrong else REFUSES % form
        if world.aimed not in ('', what):
            continue
        configured(root, core={'commentChar': ';' if form == 'other sign' else '#'}, commit={
            'cleanup': 'whitespace' if wrong == 'kept by a setting' else 'strip' if form == 'strip' else 'default'})
        waits = root / '.git' / WAITS.get(form, 'none')
        if form in WAITS:
            put_text(waits, first + '\n')
        passes, said = given_to_git(root, form, text)
        waits.unlink(missing_ok=True)
        if passes == bool(wrong):
            yield '%s: %s: %s' % (what, ascii(text), said)
    configured(root)
    if world.aimed not in ('', OWN_PYTHON):
        return
    theirs = root / 'build' / 'theirs'
    theirs.mkdir(parents=True, exist_ok=True)
    for name in ('json', 'pathlib', 'tomllib'):
        put_text(theirs / (name + '.py'), 'raise SystemExit("a module of the user")\n')
    passes, said = given_to_git(root, 'plain', message_of(draw, rules, ''), {'PYTHONPATH': str(theirs)})
    if not passes:
        yield '%s: %s' % (OWN_PYTHON, said)


def pushed(root, far):
    if not LINUX:
        return started(hook_words(root, 'pre-push'), root)
    passes, said = git_run(root, 'push', far.as_posix(), 'HEAD:refs/heads/work')
    there, _ = git_run(far, 'rev-parse', '--verify', '-q', 'refs/heads/work')
    claim(there == passes, '%s: it says %s, and the commit is there: %s' % (TOLD, passes, there))
    return there, said


def settled(world, root):
    hooks, far, inner = root / '.git' / 'hooks', world.place / 'hooks_of_all', root / 'inner'
    (inner / '.toolchain').mkdir(parents=True)
    put_copy(root / '.toolchain' / 'project.toml', inner / '.toolchain' / 'project.toml')
    hooks.mkdir(exist_ok=True)
    far.mkdir()
    configured(root, core={'hooksPath': far.as_posix()})
    world.need_good(root, 'git_hooks')
    claim(not any(far.iterdir()), FAR + ': it wrote 1')
    configured(root)
    there = {one.name for one in hooks.iterdir()}
    world.need_good(root, 'git_hooks', '--root', str(inner))
    claim({one.name for one in hooks.iterdir()} == there, BELOW + ': it wrote 1')
    shutil.rmtree(inner)
    put_text(hooks / 'commit-msg', OLDER)
    put_text(hooks / 'pre-push', THEIRS)
    world.need_good(root, 'fetch')
    claim((hooks / 'commit-msg').read_text(encoding='utf-8') != OLDER, OLDER_GOES + ': it stays')
    claim((hooks / 'pre-push').read_text(encoding='utf-8') == THEIRS, THEIRS_STAYS + ': it is gone')
    (hooks / 'pre-push').unlink()
    world.need_good(root, 'git_hooks')


def stopped(draw, root, rules):
    side, hook = root.with_name('side'), root / '.git' / 'hooks' / 'commit-msg'
    need_git(root, 'worktree', 'add', '-q', '-b', 'side', str(side))
    good, wrong = message_of(draw, rules, ''), message_of(draw, rules, 'long')
    passes, said = git_run(side, 'commit', '--allow-empty', '-m', wrong)
    claim(not passes and 'the description has' in said, '%s: %s' % (WORKTREE, said))
    for text in (None, 'print("an old one")\n'):
        (side / 'project.py').unlink()
        if text:
            put_text(side / 'project.py', text)
        passes, said = git_run(side, 'commit', '--allow-empty', '-m', good)
        claim(passes and 'message did not run' in said, '%s: %s' % (NO_PROJECT, said))
        put_data(side / 'project.py', (root / 'project.py').read_bytes())
    lines = hook.read_text(encoding='utf-8').splitlines(keepends=True)
    put_text(hook, ''.join('python=/gone/python\n' if line.startswith('python=') else line for line in lines))
    passes, said = git_run(side, 'commit', '--allow-empty', '-m', good)
    claim(not passes and 'the Python of fetch is gone' in said, '%s: %s' % (NO_PYTHON, said))


def holds(draw, world):
    rules, far = table_rules(world), world.place / 'far'
    project, side = draw_project(draw, languages=('python',)), ('work', 'release')[int(draw.seed) % 2]
    project, branch = unreleased(project) if side == 'release' else project, table_rules(world, 'branches')[side]
    root, first = world.folder('project', project), message_of(draw, rules, '')
    (root / '.toolchain' / 'config').mkdir(exist_ok=True)
    put_text(root / '.toolchain' / 'config' / 'toolchain.local.toml', 
        LOCAL % (world.tools.home.as_posix(), world.tools.store.as_posix()))
    repository(root)
    repository(far)
    commit = committed(root, first, texts=files_of(project))
    pointed(root, 'work', {'heads/' + branch: commit, 'heads/work': commit})
    need_git(root, 'read-tree', 'HEAD')
    settled(world, root)
    if world.aimed in ('', OWN_PYTHON, *(TAKES % one for one in WRONG), *(REFUSES % one for one in FORMS)):
        wrong = list(wrong_messages(draw.inner('messages'), world, root, rules, commit))
        claim(not wrong, *wrong)
    page = root / 'docs' / 'usage.md'
    page.parent.mkdir(exist_ok=True)
    for fault in (True, False):
        put_text(page, '# Usage\n\n' + ('[More](gone.md)\n' if fault else 'Run it.\n'))
        passes, said = pushed(root, far)
        claim(passes != fault, '%s: %s' % (PUSH if fault else GOOD_PUSH, said[-2000:]))
    if LINUX:
        stopped(draw, root, rules)
    print('git ran the hooks with its shell' if LINUX else
          'the shell did not run on this system: the rule started the command of Python that each hook names')
    return repr([rules['types'], first, side])
