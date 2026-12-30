# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""refused_commits: a commit with a wrong message and a push with a fault do not
leave the machine. A right message passes, and only the commits of the branch
are read. The title and the text of a pull request have rules of the same kind.

`fetch` writes the hooks into a drawn repository. On Linux, git itself runs them
with its shell, and the repository that gets the push is a folder. The guard of
Windows lets no shell of git start. There the rule reads the hook, and starts
the command of Python that the hook names. Its output says so.

FORMS     How a person gives the message, and what the hook then gets. git keeps
          a line with # if no editor opens, so it is a part of the message.
          A pick or a revert that goes on removes these lines, and so does
          the setting strip.
WRONG     What a message has too much or too little.
settled   The hooks that are there before `fetch`: an older one of ours goes, and
          one of the user stays. A folder of hooks for each repository of the
          machine gets none, and a folder below the top of a repository too.
          A worktree has the hooks of its clone.
spans     Each commit of the repository has a wrong message. So the commits that
          the check names are those that it reads.
wrong_parts
          A run with a planted fault needs only the part with its claim,
          and of FORMS, WRONG and spans only the row with it.
stopped   What the hook does if the worktree has no project.py, or an old one,
          and if its Python is gone. Only the real shell shows it.
"""
import platform
import shlex
import shutil
import tomllib

from projects.claims import claim
from projects.small_projects import draw_project, files_of, write
from setup.git_repository import GIT, fresh_variables, git_done, git_run, started
from setup.pull_requests import HEADING, LONGER, MARKED, ORDER, PULLS, SPELLED, TAGGED, TITLE, WITHIN, wrong_pulls

HOOKS, MESSAGES = 'setup/git_hooks.py', 'checks/project/commit_messages.py'
LINUX = platform.system() != 'Windows'
TAKES, REFUSES = 'a message with the fault "%s" is refused', 'a good message in the form "%s" passes'
READS = 'the check reads only the commits of the branch, with %s'
PUSH, OLDER_GOES = 'a push with a fault does not leave the machine', 'fetch writes over an older hook of ours'
THEIRS_STAYS, FAR = 'fetch leaves the hook of the user', 'fetch writes no hook outside of the repository'
BELOW, WHOLE = 'fetch writes no hook for a folder below the top', 'the check reads the whole message of a commit'
OUTER = 'the check reads no commit of a repository around the project'
NO_PROJECT, NO_PYTHON = 'the hook says that a worktree has no such command', 'the hook stops if its Python is gone'
FORMS = ('plain', 'editor', 'scissors', 'other sign', 'strip', 'a waiting pick', 'a waiting revert')
WAITS = {'a waiting pick': 'CHERRY_PICK_HEAD', 'a waiting revert': 'REVERT_HEAD'}
QUIET = ('plain', 'strip', *WAITS)
OWN_PYTHON = 'the hook reads no module of the user'
UNKNOWN, EMPTY = 'a range that git does not know is red', 'a repository with no commit passes'
WRONG = ('no type', 'no scope', 'wide scope', 'other type', 'no verb', 'long', 'second line',
         'no ascii', 'kept sign', 'kept by a setting', 'empty')
SPANS = ('only this clone has the branch', 'a branch from the releases', 'no commit of its own',
         'the server has the branch', 'a stated range', 'no other branch')
GOOD_PUSH, TOLD = 'a good push leaves the machine', 'git tells the end of a push'
WORKTREE = 'the hook runs in a worktree'
CLAIMS = (*(TAKES % one for one in WRONG), *(REFUSES % one for one in FORMS), *(READS % one for one in SPANS), PUSH,
          OUTER, OWN_PYTHON, UNKNOWN, EMPTY,
          GOOD_PUSH, OLDER_GOES, THEIRS_STAYS, FAR, BELOW, WHOLE, NO_PROJECT, NO_PYTHON, TOLD, WORKTREE, GIT, *PULLS)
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
    'a range that git does not know has no commit': (
        MESSAGES, "    if done.returncode:\n        die('git log", "    if False:\n        die('git log", UNKNOWN),
    'a repository with no commit is a fault': (
        MESSAGES, 'if args.commits is None and not (repository(args.root) and head.returncode == 0):',
        'if args.commits is None and not repository(args.root):', EMPTY),
    'the text below the scissors is a part of the message': (
        MESSAGES, 'lines[:lines.index(char + SCISSORS)] if', 'lines if', REFUSES % 'scissors'),
    'the sign of a comment is always #': (
        MESSAGES, "git_setting(root, 'core.commentChar', '#')", "'#'", REFUSES % 'other sign'),
    'a message can have any type': (
        MESSAGES, "elif line.group(1) not in rules['types']:", 'elif False:', TAKES % 'other type'),
    'a message can have any form': (
        MESSAGES, "        found.append('the line is not type(scope): description')", '        pass',
        TAKES % 'no type'),
    'a message can have a text below its line': (
        MESSAGES, "if '\\n' in message else []", 'if False else []', TAKES % 'second line'),
    'a message can have each character': (MESSAGES, 'if ord(char) > 127', 'if False', TAKES % 'no ascii'),
    'the description can have any length': (
        MESSAGES, "if line and len(line.group(2).split()) > rules['words']:", 'if False:', TAKES % 'long'),
    'the description can start with any word': (
        MESSAGES, "if line and first not in rules['verbs']:", 'if False:', TAKES % 'no verb'),
    'the hook does not give the message': (
        HOOKS, "('message', ' \"$1\"')", "('message', '')", REFUSES % 'plain'),
    'a push runs no check': (
        HOOKS, "('check', '')", "('commit_messages', '')", PUSH),
    'an older hook of ours stays': (
        HOOKS, "if not hook.is_file() or hook.read_text(encoding='utf-8', errors='replace') != text:",
        'if not hook.is_file():', OLDER_GOES),
    'a hook of the user goes': (
        HOOKS, 'if hook.is_file() and MARK not in', 'if False and MARK not in',
        THEIRS_STAYS),
    'each repository of the machine gets the hook': (
        HOOKS, 'if not folder.is_relative_to(common):', 'if False:', FAR),
    'a folder in a repository gets a hook': (
        HOOKS, 'if not repository(root):', 'if False:', BELOW),
    'the commits of others are read': (
        MESSAGES, "return ['HEAD', '--not'] + refs if", "return ['HEAD'] if", READS % 'the server has the branch'),
    'only the last commit is read': (
        MESSAGES, "return ['HEAD', '--not'] + refs if", "return ['-1', 'HEAD'] if",
        READS % 'only this clone has the branch'),
    'the commits of the releases are read': (
        MESSAGES, "for branch in (branches['work'], branches['release']):", "for branch in (branches['work'],):",
        READS % 'a branch from the releases'),
    'the branch of this clone comes before that of the server': (
        MESSAGES, "for name in ('origin/' + branch, branch):", "for name in (branch, 'origin/' + branch):",
        READS % 'the server has the branch'),
    'with no other branch, all commits are read': (
        MESSAGES, "    if not refs:\n        return ['-1', 'HEAD']", "    if not refs:\n        return ['HEAD']",
        READS % 'no other branch'),
    'a branch with no commit of its own reads nothing': (
        MESSAGES, "if done.stdout.strip() else ['-1', 'HEAD']", 'if True else []', READS % 'no commit of its own'),
    'a stated range does not count': (
        MESSAGES, '[args.commits] if args.commits is not None else own_span(', 'own_span(', READS % 'a stated range'),
    'a repository around the project counts': (
        MESSAGES, 'if args.commits is None and not (repository(args.root) and head.returncode == 0):',
        'if args.commits is None and head.returncode:', OUTER),
    'the text below the line of a commit is not read': (
        MESSAGES, '--format=%h%n%B', '--format=%h%n%s', WHOLE),
    'a title can have any text': (
        MESSAGES, 'for fault in faults(title.strip(), rules)]', 'for fault in ()]', TITLE),
    'a pull request needs no heading': (
        MESSAGES, 'for head in wanted if head not in heads]', 'for head in ()]', HEADING),
    'the headings can have any order': (
        MESSAGES, '    if not found and [head', '    if False and [head', ORDER),
    'a line of attribution is no fault': (
        MESSAGES, 'for mark in attributed(text, starts, anywhere)[:1]]', 'for mark in ()]', MARKED),
    'a mark counts in the middle of a line': (
        MESSAGES, 'if mark_pattern(mark).match(start)]', 'if mark_pattern(mark).search(start)]', WITHIN),
    'a mark can be a part of a word': (MESSAGES, "r'(?![A-Za-z0-9])' if", "'' if", LONGER),
    'a mark has only 1 form': (MESSAGES, "+ end, re.I)", '+ end)', SPELLED),
    'a tag hides a mark': (
        MESSAGES, r"""|<(?:[^<>"\']|"[^"]*"|\'[^\']*\')*>""", '', TAGGED),
    **(SHELL if LINUX else {})}
CUT = ' ------------------------ >8 ------------------------'
OLDER = '#!/bin/sh\n# mc23t: project.py fetch writes this hook\nexit 1\n'
THEIRS = '#!/bin/sh\n# This hook is of the user.\nexit 0\n'
LOCAL = '[toolchain]\nfolder = "%s"\nstore = "%s"\n'


def message_of(draw, rules, wrong):
    count = draw.pick((2, rules['words'])) if wrong != 'long' else rules['words'] + 1
    verb = 'zephyr' if wrong == 'no verb' else draw.pick(rules['verbs'])
    start = {'no type': 'words', 'no scope': rules['types'][0], 'wide scope': rules['types'][0] + '(a b)',
             'other type': 'words(code)'}.get(
        wrong, '%s(%s)' % (draw.pick(rules['types']), draw.word()))
    text = '%s: %s' % (start, ' '.join([verb] + [draw.word() for _ in range(count - 1)]))
    sign = '\n# %s' % draw.word()
    ends = {'second line': '\n\nMore words.', 'no ascii': ' caf\xe9', 'kept sign': sign, 'kept by a setting': sign}
    return '' if wrong == 'empty' else text + ends.get(wrong, '')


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


def committed(root, form, text, more=()):
    path = root / '.git' / 'COMMIT_EDITMSG'
    path.write_bytes(given(form, text).encode())
    env = {**fresh_variables(), **dict(more)}
    if not LINUX:
        env.update({'GIT_EDITOR': ':'} if form in QUIET else {})
        return started(hook_words(root, 'commit-msg', '.git/COMMIT_EDITMSG'), root, env)
    draft = root / '.git' / 'draft'
    draft.write_bytes(path.read_bytes())
    how = ['-F', str(draft), *['--cleanup=strip'] * (form in WAITS)] if form in QUIET else ['--edit', '-m', 'x', *(['-v'] if form == 'scissors' else [])]
    env.update({} if form in QUIET else {'GIT_EDITOR': 'cp %s' % shlex.quote(str(draft))})
    return git_run(root, 'commit', '--allow-empty', *how, env=env)


def wrong_messages(draw, world, root, rules):
    fixed = {'kept sign': 'plain', 'kept by a setting': 'editor'}
    rows = [(form, '') for form in FORMS] + [(fixed.get(wrong) or draw.pick(FORMS), wrong) for wrong in WRONG]
    for form, wrong in draw.order(rows):
        git_done(root, 'config', 'core.commentChar', ';' if form == 'other sign' else '#')
        git_done(root, 'config', 'commit.cleanup', 'whitespace' if wrong == 'kept by a setting' else
                 'strip' if form == 'strip' else 'default')
        text, what = message_of(draw, rules, wrong), TAKES % wrong if wrong else REFUSES % form
        if world.aimed not in ('', what):
            continue
        waits = root / '.git' / WAITS.get(form, 'none')
        if form in WAITS:
            waits.write_text(git_done(root, 'rev-parse', 'HEAD') + '\n', encoding='utf-8')
        passes, said = committed(root, form, text)
        waits.unlink(missing_ok=True)
        if passes == bool(wrong):
            yield '%s: %s: %s' % (what, ascii(text), said)
    git_done(root, 'config', 'commit.cleanup', 'default')
    git_done(root, 'config', 'core.commentChar', '#')
    theirs = root / 'build' / 'theirs'
    theirs.mkdir(parents=True, exist_ok=True)
    for name in ('json', 'pathlib', 'tomllib'):
        (theirs / (name + '.py')).write_text('raise SystemExit("a module of the user")\n', encoding='utf-8')
    passes, said = committed(root, 'plain', message_of(draw, rules, ''), {'PYTHONPATH': str(theirs)})
    if not passes:
        yield '%s: %s' % (OWN_PYTHON, said)


def pushed(root, far):
    if not LINUX:
        return started(hook_words(root, 'pre-push'), root)
    passes, said = git_run(root, 'push', far.as_posix(), 'HEAD:refs/heads/work')
    there, _ = git_run(far, 'rev-parse', '--verify', '-q', 'refs/heads/work')
    claim(there == passes, '%s: it says %s, and the commit is there: %s' % (TOLD, passes, there))
    return there, said


def recorded(root, text):
    git_done(root, '-c', 'core.hooksPath=none', 'commit', '-q', '--allow-empty', '-m', text)
    return git_done(root, 'rev-parse', '--short', 'HEAD')


def wrong_spans(draw, world, table):
    root, work, release = world.folder('spans', draw_project(draw, languages=('python',))), *table.values()
    git_done(root, 'init', '-q', '-b', release)
    said = world.run(root, 'commit_messages')
    if said.status:
        yield '%s: %s' % (EMPTY, said.text)
    old = [recorded(root, draw.word()) for _ in range(2)]
    git_done(root, 'switch', '-q', '-c', work)
    others = [recorded(root, draw.word()) for _ in range(2)]
    git_done(root, 'switch', '-q', '-c', 'mine')
    mine = [recorded(root, draw.word()) for _ in range(3)]
    git_done(root, 'switch', '-q', '-c', 'repair', release)
    repair = [recorded(root, draw.word()) for _ in range(2)]
    server = 'refs/remotes/origin/' + work
    rows = (('only this clone has the branch', 'mine', (), mine, ()),
            ('a branch from the releases', 'repair', ('branch -f %s %s~1' % (work, release),), repair, ()),
            ('no commit of its own', work, ('branch -f %s %s' % (work, others[1]),), others[1:], ()),
            ('the server has the branch', 'mine', ('update-ref %s %s' % (server, mine[0]),), mine[1:], ()),
            ('a stated range', 'mine', (), mine[:1], ('--commits', '%s..%s' % (others[1], mine[0]))),
            ('no other branch', 'mine', ('update-ref -d ' + server, 'branch -D %s %s' % (work, release)), mine[2:], ()))
    for what, branch, before, wanted, more in rows:
        if world.aimed not in ('', READS % what):
            continue
        git_done(root, 'switch', '-q', '--detach', others[1])
        for line in before:
            git_done(root, *line.split())
        git_done(root, 'switch', '-q', branch)
        said = world.run(root, 'commit_messages', *more)
        named = {line.partition(': ')[0] for line in said.lines()} & {*old, *others, *mine, *repair}
        if named != set(wanted) or not said.status:
            yield '%s: %d and not %d: %s' % (READS % what, len(named), len(wanted), said.text)
    said = world.run(root, 'commit_messages', '--commits', 'gone..HEAD')
    if not said.status or 'gone..HEAD' not in said.text:
        yield '%s: %s' % (UNKNOWN, said.text)
    inner = root / 'inner'
    write(inner, files_of(draw_project(draw.inner('inner'), languages=('python',))))
    said = world.run(inner, 'commit_messages')
    if said.status or any(one in said.text for one in (*old, *others, *mine)):
        yield '%s: %s' % (OUTER, said.text)
    recorded(root, message_of(draw, table_rules(world), 'second line'))
    said = world.run(root, 'commit_messages')
    if 'more than 1 line' not in said.text:
        yield '%s: %s' % (WHOLE, said.text)


def table_rules(world, name='commit_messages'):
    text = (world.tools.home / 'src' / 'code' / 'toolchain.toml').read_text(encoding='utf-8')
    return tomllib.loads(text)[name]


def settled(world, root):
    hooks, far, inner = root / '.git' / 'hooks', world.place / 'hooks_of_all', root / 'inner'
    inner.mkdir()
    hooks.mkdir(exist_ok=True)
    far.mkdir()
    git_done(root, 'config', 'core.hooksPath', far.as_posix())
    world.good(root, 'fetch')
    claim(not any(far.iterdir()), FAR + ': it wrote 1')
    git_done(root, 'config', '--unset', 'core.hooksPath')
    there = {one.name for one in hooks.iterdir()}
    world.good(root, 'git_hooks', '--root', str(inner))
    claim({one.name for one in hooks.iterdir()} == there, BELOW + ': it wrote 1')
    shutil.rmtree(inner)
    (hooks / 'commit-msg').write_text(OLDER, encoding='utf-8', newline='\n')
    (hooks / 'pre-push').write_text(THEIRS, encoding='utf-8', newline='\n')
    world.good(root, 'fetch')
    claim((hooks / 'commit-msg').read_text(encoding='utf-8') != OLDER, OLDER_GOES + ': it stays')
    claim((hooks / 'pre-push').read_text(encoding='utf-8') == THEIRS, THEIRS_STAYS + ': it is gone')
    (hooks / 'pre-push').unlink()
    world.good(root, 'fetch')


def stopped(draw, root, rules):
    side, hook = root.with_name('side'), root / '.git' / 'hooks' / 'commit-msg'
    git_done(root, 'worktree', 'add', '-q', '-b', 'side', str(side))
    good, wrong = message_of(draw, rules, ''), message_of(draw, rules, 'long')
    passes, said = git_run(side, 'commit', '--allow-empty', '-m', wrong)
    claim(not passes, '%s: %s' % (WORKTREE, said))
    for text in (None, 'print("an old one")\n'):
        (side / 'project.py').unlink()
        if text:
            (side / 'project.py').write_text(text, encoding='utf-8')
        passes, said = git_run(side, 'commit', '--allow-empty', '-m', good)
        claim(passes and 'message did not run' in said, '%s: %s' % (NO_PROJECT, said))
        (side / 'project.py').write_bytes((root / 'project.py').read_bytes())
    lines = hook.read_text(encoding='utf-8').splitlines(keepends=True)
    hook.write_text(''.join('python=/gone/python\n' if line.startswith('python=') else line for line in lines),
                    encoding='utf-8')
    passes, said = git_run(side, 'commit', '--allow-empty', '-m', good)
    claim(not passes and 'the Python of fetch is gone' in said, '%s: %s' % (NO_PYTHON, said))


def wrong_parts(draw, world, root, rules, branches):
    title = message_of(draw, rules, '')
    for claims, part in (
            ([*(TAKES % one for one in WRONG), *(REFUSES % one for one in FORMS), OWN_PYTHON],
             lambda: wrong_messages(draw.inner('messages'), world, root, rules)),
            ([*(READS % one for one in SPANS), OUTER, WHOLE, UNKNOWN, EMPTY],
             lambda: wrong_spans(draw.inner('spans'), world, branches)),
            (PULLS, lambda: wrong_pulls(draw.inner('pulls'), world, root, rules, title))):
        if not world.aimed or world.aimed in claims:
            yield from part()


def holds(draw, world):
    rules, branches, far = table_rules(world), table_rules(world, 'branches'), world.place / 'far'
    root = world.folder('project', draw_project(draw, languages=('python',)))
    (root / '.toolchain' / 'config').mkdir(exist_ok=True)
    (root / '.toolchain' / 'config' / 'toolchain.local.toml').write_text(
        LOCAL % (world.tools.home.as_posix(), world.tools.store.as_posix()), encoding='utf-8')
    git_done(root, 'init', '-q', '-b', branches['work'])
    git_done(root, 'init', '-q', '--bare', far.as_posix())
    git_done(root, 'add', '-A')
    settled(world, root)
    first = message_of(draw, rules, '')
    recorded(root, first)
    git_done(root, 'switch', '-q', '-c', 'work')
    wrong = list(wrong_parts(draw, world, root, rules, branches))
    claim(not wrong, *wrong)
    (root / 'event.json').unlink(missing_ok=True)
    page = root / 'docs' / 'usage.md'
    page.parent.mkdir(exist_ok=True)
    for fault in (True, False):
        page.write_text('# Usage\n\n' + ('[More](gone.md)\n' if fault else 'Run it.\n'), encoding='utf-8')
        passes, said = pushed(root, far)
        claim(passes != fault, '%s: %s' % (PUSH if fault else GOOD_PUSH, said[-2000:]))
    if LINUX:
        stopped(draw, root, rules)
    print('git ran the hooks with its shell' if LINUX else
          'the shell did not run on this system: the rule started the command of Python that each hook names')
    return repr([rules['types'], first])
