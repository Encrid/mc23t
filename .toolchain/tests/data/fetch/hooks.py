# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import functools
import io
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

MASK = (1 << 64) - 1
GIT = ['git', '-c', 'user.name=case', '-c', 'user.email=case@example.invalid', '-c', 'commit.gpgsign=false']
OLD = 10 ** 18
SCISSORS = ' ------------------------ >8 ------------------------'
CLEANUPS = ('default', 'default', 'default', 'strip', 'verbatim', 'whitespace', 'scissors')
EDITORS = (None, ':', ':', 'true', 'vim')
CUTS = {
    'fetch.py': {
        'no-own': ('own = top and Path(top).resolve() == shared.HERE.resolve()', 'own = bool(top)'),
        'no-common': ('(Path(common).parent if own else shared.HERE)', '(shared.HERE if own else shared.HERE)'),
        'no-outside': ('if not folder.is_relative_to(common):', 'if False:'),
        'no-foreign': ("if hook.is_file() and MARK not in hook.read_text(encoding='utf-8', errors='replace'):",
                       'if False:'),
        'always-write': ("if not hook.is_file() or hook.read_text(encoding='utf-8', errors='replace') != text:",
                         'if True:'),
        'no-top': ('    if not shared.repository(root):\n        return\n', '    if False:\n        return\n'),
        'no-tool': ('if [ ! -f "$tool" ]; then', 'if false; then'),
        'no-fallback': ('    mode=--message\n', '    mode=--hook\n'),
        'no-message': ('if ! grep -q -e --message "$tool"; then', 'if false; then'),
        'no-python': ('if [ ! -f "$python" ]; then', 'if false; then'),
        'no-flags': ('exec "$python" -E -s "$tool"', 'exec "$python" "$tool"'),
        'exit-status': ('exec "$python" -E -s "$tool" "$mode" "$1"', '"$python" -E -s "$tool" "$mode" "$1"\nexit 1'),
        'no-write': ("hook.write_text(text, encoding='utf-8', newline='\\n')", 'pass'),
        'grep-text': ('grep -q -F -e "\'--hook\'"', 'grep -q -F -e "\'--hook=\'"'),
    },
    'commits.py': {
        'no-editor': ("if os.environ.get('GIT_EDITOR') != ':':\n        return True", 'if False:\n        return True'),
        'no-steps': ('return bool(folder) and any((folder / name).is_file() for name in STEPS)', 'return False'),
        'no-cleanup': ("if cleanup != 'default':\n        return cleanup == 'strip'",
                       "if False:\n        return cleanup == 'strip'"),
        'strip-all': ("return cleanup == 'strip'", "return cleanup != 'verbatim'"),
        'no-scissors': ('lines = lines[:lines.index(char + SCISSORS)] if char + SCISSORS in lines else lines',
                        'lines = lines'),
        'no-hooked': ('    if not hooked:\n        return char in', '    if False:\n        return char in'),
        'no-note': ('noted = worded and not cleaned_by_git(root, lines, char, hooked)', 'noted = False'),
    },
}
TOOLS = {'folder': 'fetch.py', 'hooked': 'fetch.py', 'script': 'fetch.py', 'messages': 'commits.py'}
SAMPLES = {'folder': 4, 'hooked': 6, 'script': 6, 'messages': 32}
FAKE = '''import sys
# %s
name = sys.argv[2].replace(chr(92), '/').rsplit('/', 1)[-1]
print('ran %%s %%s E=%%d s=%%d' %% (sys.argv[1], name, sys.flags.ignore_environment, sys.flags.no_user_site))
sys.exit(%d)
'''
STATES = ('missing', 'hook', 'decoy', 'message', 'old', 'gone')
MARKS = {'hook': "'--hook' and --message", 'decoy': '"--hook" and --message', 'prose': 'the flag --hook, --message',
         'message': '--message only', 'old': "'--hook' and no other flag"}


class Remembered:
    answers = {}

    @staticmethod
    def run(args, **more):
        key = (tuple(args), str(more.get('cwd')), os.environ['GIT_CONFIG_GLOBAL'])
        if key not in Remembered.answers:
            Remembered.answers[key] = subprocess.run(args, **more)
        return Remembered.answers[key]


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


def git(folder, *more):
    return subprocess.run(GIT + ['-C', str(folder)] + list(more), capture_output=True, text=True, check=True).stdout


def called(function, *args):
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            result = function(*args)
    except SystemExit as error:
        return None, 'a stop: %s' % error.code, out.getvalue()
    except Exception as error:
        return None, 'a stop by %s: %s' % (type(error).__name__, error), out.getvalue()
    return result, None, out.getvalue()


def repo(folder, more=()):
    folder.mkdir(parents=True)
    git(folder, 'init', '-q', '-b', 'main')
    for key, value in more:
        git(folder, 'config', key, value)
    git(folder, 'commit', '-q', '--allow-empty', '-m', 'case')
    return folder


@functools.cache
def layouts(work):
    main = repo(work / 'main')
    git(main, 'worktree', 'add', '-q', '--detach', str(work / 'tree'))
    places = {'main': (main, main), 'tree': (work / 'tree', main)}
    for top in ('main', 'tree'):
        inner = work / top / 'a' / 'b' / 'c'
        inner.mkdir(parents=True)
        for depth, folder in enumerate((inner.parent.parent, inner.parent, inner), 1):
            places['%s-inner%d' % (top, depth)] = (folder, folder)
    return places


def folder(space, draw, work, number):
    places = layouts(work / 'layouts')
    name = pick(draw, sorted(places))
    place, base = places[name]
    setting = pick(draw, ('build/archives', 'cache', 'a/b/c'))
    sys.modules['shared'].HERE = place
    got, stop, _ = called(space['archive_folder'], {'archives': setting})
    want = (base / setting).resolve()
    kind = 'own' if name == 'main' else 'worktree' if name == 'tree' else 'inner'
    if stop or got is None or got.resolve() != want:
        return ['%s with %s gives %r and the stop %r, not %s' % (name, setting, got, stop, want)], {kind}
    return [], {kind}


@functools.cache
def repos(work, leaky):
    shared = work / 'shared'
    plain = repo(work / 'plain')
    inside = repo(work / 'inside', [('core.hooksPath', str(work / 'inside' / '.git' / 'kept_hooks'))])
    outside = repo(work / 'outside', [('core.hooksPath', str(shared))])
    for one in (plain, inside, outside):
        (one / 'sub').mkdir()
    return {'plain': (plain, plain / '.git' / 'hooks'), 'inside': (inside, inside / '.git' / 'kept_hooks'),
            'outside': (outside, shared)}


def hook_state(draw, hook, text, kinds):
    state = pick(draw, ('none', 'foreign', 'current', 'older'))
    if hook.exists():
        hook.unlink()
    hook.parent.mkdir(parents=True, exist_ok=True)
    if state != 'none':
        hook.write_text({'foreign': '#!/bin/sh\nexit 0\n', 'current': text,
                         'older': text.replace('exec ', '# an older hook\nexec ')}[state], encoding='utf-8',
                        newline='\n')
        os.utime(hook, ns=(OLD, OLD))
        if os.name != 'nt':
            hook.chmod(0o644)
    return state


def stamp_of(hook):
    return (hook.read_bytes(), hook.stat().st_mtime_ns) if hook.is_file() else None


def hooked_want(name, where, state, text):
    lines = {'outside': 'the hook commit-msg is not written: core.hooksPath names a folder outside the repository, '
                        'and each repository that uses that folder would run it',
             'foreign': 'the hook commit-msg is not the hook of mc23t: it stays, and git checks no commit message',
             'written': 'the hook commit-msg checks each commit message'}
    if where == 'sub':
        return '', 'sub', None
    if name == 'outside':
        return lines['outside'] + '\n', 'outside', None
    if state == 'foreign':
        return lines['foreign'] + '\n', 'foreign', None
    kind = {'none': 'written', 'older': 'rewritten', 'current': 'kept'}[state]
    return lines['written'] + '\n', kind, None if state == 'current' else text


def hooked(space, draw, work, number):
    made = repos(work / 'repos', os.environ['GIT_CONFIG_GLOBAL'].endswith('machine.gitconfig'))
    name, where = pick(draw, sorted(made)), pick(draw, ('top', 'top', 'top', 'sub'))
    root, folder_of = made[name]
    hook = folder_of / 'commit-msg'
    text = space['HOOK'] % (space['MARK'], shlex.quote(Path(sys.executable).as_posix()))
    state = hook_state(draw, hook, text, set())
    before = stamp_of(hook)
    _, stop, out = called(space['hooked'], root if where == 'top' else root / 'sub')
    want, kind, written = hooked_want(name, where, state, text)
    kinds = {kind} | ({'inside'} if name == 'inside' and kind in ('written', 'rewritten') else set())
    faults = [] if (stop, out) == (None, want) else ['%s, %s, %s: it writes %r and stops %r, not %r' % (
        name, where, state, out, stop, want)]
    after = stamp_of(hook)
    if written is None and after != before:
        faults.append('%s, %s, %s: the hook changed' % (name, where, state))
    if written is not None and (after is None or after[0] != written.encode('utf-8')):
        faults.append('%s, %s, %s: the hook is not the hook of fetch' % (name, where, state))
    if written is not None and os.name != 'nt' and hook.stat().st_mode & 0o777 != 0o755:
        faults.append('%s, %s, %s: the hook has the mode %o' % (name, where, state, hook.stat().st_mode & 0o777))
    return faults, kinds


@functools.cache
def hook_repo(work):
    return repo(work)


def script_state(draw, top, kinds, number):
    tool = top / '.toolchain' / 'tools' / 'commits.py'
    if number == 0:
        Remembered.start = next(draw)
    state = STATES[(Remembered.start + number) % len(STATES)]
    status = pick(draw, (0, 3))
    if tool.exists():
        tool.unlink()
    if state != 'missing':
        tool.parent.mkdir(parents=True, exist_ok=True)
        mark = pick(draw, ('decoy', 'prose')) if state == 'decoy' else state
        tool.write_text(FAKE % (MARKS.get(mark, MARKS['hook']), status), encoding='utf-8', newline='\n')
    kinds.add(state)
    return state, status


def script_want(state, status):
    if state == 'missing':
        return 0, 'commit message not checked: the worktree has no .toolchain/tools/commits.py'
    if state == 'old':
        return 0, 'commit message not checked: the commits.py of the worktree has no --message'
    if state == 'gone':
        return 1, 'the Python of fetch is gone: run project.py fetch again'
    return status, 'ran %s msg.txt E=1 s=1' % ('--hook' if state == 'hook' else '--message')


def script(space, draw, work, number):
    top, kinds = hook_repo(work / 'hook'), set()
    state, status = script_state(draw, top, kinds, number)
    python = work / 'nowhere' / 'python' if state == 'gone' else Path(sys.executable)
    hook = top / '.git' / 'hooks' / 'commit-msg'
    hook.write_text(space['HOOK'] % (space['MARK'], shlex.quote(python.as_posix())), encoding='utf-8', newline='\n')
    hook.chmod(0o755)
    (top / 'msg.txt').write_text('fix(test): make it\n', encoding='utf-8')
    done = subprocess.run(['git', '-C', str(top), 'hook', 'run', 'commit-msg', '--', str(top / 'msg.txt')],
                          capture_output=True, text=True)
    lines = [line.strip() for line in (done.stdout + done.stderr).splitlines() if line.strip()]
    code, line = script_want(state, status)
    if done.returncode != code or line not in lines:
        return ['%s: the hook ends with %d and writes %r, not %d and %r' % (state, done.returncode, lines, code,
                                                                            line)], kinds
    return [], kinds


def shipped(space, tools):
    text = (tools / 'commits.py').read_text(encoding='utf-8')
    hook = space['HOOK']
    start = hook.index('grep -q -F -e "') + len('grep -q -F -e "')
    wanted = hook[start:hook.index('"', start)]
    return [] if wanted in text else ['the hook looks for %s, and the commits.py of mc23t does not hold it' % wanted]


def message_lines(draw, char, kinds):
    lines = ['fix(test): make it']
    for _ in range(next(draw) % 4):
        lines.append(pick(draw, ('', char + ' a note', char, char + '   ', 'more', char + ' Conflicts:')))
    if next(draw) % 4 == 0:
        kinds.add('scissors')
        lines.append(char + SCISSORS)
        lines += [pick(draw, (char + ' below', 'diff --git a b', '')) for _ in range(1 + next(draw) % 3)]
    return lines


def message_want(lines, char, cleanup, editor, step, hooked):
    if char + SCISSORS in lines:
        lines = lines[:lines.index(char + SCISSORS)]
    worded = any(line.startswith(char) and any(one.isalnum() or one == '_' for one in line[1:]) for line in lines)
    if cleanup != 'default':
        taken = cleanup == 'strip'
    elif not hooked:
        taken = char in [line.rstrip() for line in lines]
    else:
        taken = editor != ':' or step is not None
    kept = '\n'.join(line.rstrip() for line in lines if not line.startswith(char)).strip('\n')
    return kept, ['a line that starts with %s may be kept by git: remove it' % char] if worded and not taken else []


def message_kinds(lines, char, cleanup, editor, step, hooked):
    lines = lines[:lines.index(char + SCISSORS)] if char + SCISSORS in lines else lines
    worded = any(line.startswith(char) and line[1:].strip() for line in lines)
    kinds = {'note'} if worded else set()
    if worded:
        kinds.add('cleanup-' + cleanup if cleanup != 'default' else 'by-hand' if not hooked else
                  'editor-' + ('none' if editor is None else 'colon' if editor == ':' else 'set') + (
                      '-step' if step and editor == ':' else ''))
    return kinds


def messages(space, draw, work, number):
    kinds, char = set(), pick(draw, ('#', '#', ';'))
    lines = message_lines(draw, char, kinds)
    cleanup, editor = pick(draw, CLEANUPS), pick(draw, EDITORS)
    step, hooked_run = pick(draw, (None, None, 'CHERRY_PICK_HEAD', 'REVERT_HEAD')), next(draw) % 4 != 0
    settings = {'commit.cleanup': cleanup if cleanup != 'default' else None,
                'core.commentChar': char if char != '#' else None}
    gitdir = work / 'gitdir'
    gitdir.mkdir(parents=True, exist_ok=True)
    for name in ('CHERRY_PICK_HEAD', 'REVERT_HEAD'):
        (gitdir / name).unlink(missing_ok=True)
    if step:
        (gitdir / step).write_text('0' * 40, encoding='utf-8')
    space['git_setting'] = lambda root, name, default: settings.get(name) or default
    space['subprocess'] = type('Fake', (), {'run': staticmethod(lambda *a, **k: subprocess.CompletedProcess(
        a, 0, str(gitdir) + '\n', ''))})
    path = work / 'message.txt'
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    old = os.environ.pop('GIT_EDITOR', None)
    if editor is not None:
        os.environ['GIT_EDITOR'] = editor
    got, stop, _ = called(space['message_of'], path, work, hooked_run)
    os.environ.pop('GIT_EDITOR', None)
    if old is not None:
        os.environ['GIT_EDITOR'] = old
    want = message_want(lines, char, cleanup, editor, step, hooked_run)
    kinds |= message_kinds(lines, char, cleanup, editor, step, hooked_run)
    if stop or got != want:
        return ['%r with %s, GIT_EDITOR %r, %s, %s gives %r and the stop %r, not %r' % (
            lines, cleanup, editor, step, 'hook' if hooked_run else 'by hand', got, stop, want)], kinds
    return [], kinds


RULES = {'folder': folder, 'hooked': hooked, 'script': script, 'messages': messages}


def checked(space, rule, seeds, work, tools):
    shared, reach, failed = sys.modules['shared'], {}, 0
    here = shared.HERE
    if rule in ('folder', 'hooked'):
        space['subprocess'] = shared.subprocess = Remembered
    for seed in seeds:
        draw, lines = drawn(seed), []
        for number in range(SAMPLES[rule]):
            faults, kinds = RULES[rule](space, draw, work, number)
            for kind in kinds:
                reach[kind] = reach.get(kind, 0) + 1
            lines += ['sample %d: %s' % (number, fault) for fault in faults]
        failed += 1 if lines else 0
        for line in lines:
            print(('seed %d: the %s: %s' % (seed, rule, line)).encode('ascii', 'backslashreplace').decode())
    shared.HERE, shared.subprocess = here, subprocess
    if rule == 'script':
        for line in shipped(space, tools):
            print('the shipped commits.py: %s' % line)
    for kind in sorted(reach):
        print('the reach of %s: %d' % (kind, reach[kind]))
    print('the %s: %d seeds, %d fail' % (rule, len(seeds), failed))


def writable(function, path, _):
    os.chmod(path, 0o700)
    function(path)


def isolated(work, mode):
    machine = work / 'machine.gitconfig'
    machine.write_text('[core]\n\thooksPath = %s\n' % (work / 'machine_hooks').as_posix(), encoding='utf-8')
    os.environ['GIT_CONFIG_GLOBAL'] = str(machine if mode == 'leaky' else work / 'none')
    os.environ['GIT_CONFIG_NOSYSTEM'] = '1'


def main():
    root, seeds_file, work, rule = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]).resolve(), sys.argv[4]
    seeds = [int(one) for one in seeds_file.read_text(encoding='utf-8').split()]
    tools = (root / '.toolchain' / 'tools').resolve()
    sys.path.insert(0, str(tools))
    __import__('shared')
    name = TOOLS[rule]
    source, memo = (tools / name).read_text(encoding='utf-8'), {}
    if work.exists():
        shutil.rmtree(work, onexc=writable)
    work.mkdir(parents=True)
    for number, line in enumerate(sys.stdin, 1):
        mode, text = line.strip(), source
        print('row %d:' % number)
        if mode in CUTS[name]:
            old, new = CUTS[name][mode]
            if old not in text:
                print('the cut %s finds no text of %s to change' % (mode, name))
            text = text.replace(old, new)
        if (mode == 'leaky', text) not in memo:
            isolated(work, mode)
            space, out = {'__name__': name[:-3]}, io.StringIO()
            exec(compile(text, str(tools / name), 'exec'), space)
            with contextlib.redirect_stdout(out):
                checked(space, rule, seeds, work / ('leaky' if mode == 'leaky' else 'kept'), tools)
            memo[mode == 'leaky', text] = out.getvalue()
        print(memo[mode == 'leaky', text], end='')
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    main()
