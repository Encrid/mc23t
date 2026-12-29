# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

# The table of the page of project.py states the commands. Each tool of a generated folder writes what it got.

MASK = (1 << 64) - 1
PAGE = '.toolchain/docs/project.py.md'
ROW = re.compile(r'^\| `([a-z]+)[^`]*` \| `([a-z0-9_/]+)\.py([^`]*)` \|', re.M)
TOOL = '''import json
import sys


def main():
    print(json.dumps([%r, sys.argv]))
    if %d:
        sys.exit(%d)
'''
FOLDERS = ('core', 'syntax/c', 'building', 'checks', 'checks/project', 'testing')
WORDS = ('--root', 'a b', '', '-k', '--pack', '--all', 'build', '--set', 'x=1', '../up')
WAYS = ('command', 'command', 'command', 'alone', 'alone', 'unknown', 'outside', 'capital', 'nothing')
CUTS = {'no-options': (' + first + sys.argv[2:]', ' + first'),
        'no-first': (' + first + sys.argv[2:]', ' + sys.argv[2:]'),
        'no-program': ('[str(path)] + first', '[sys.argv[0]] + first'),
        'no-alone': ('COMMANDS.get(command, [command])', "COMMANDS.get(command, [''])"),
        'any-name': (' if named else None', ''),
        'no-file': ('    if not path:\n', '    if not path and not named:\n'),
        'no-status': ("    importlib.import_module('.'.join(path.relative_to(HERE).with_suffix('').parts)).main()\n",
                      "    try:\n        importlib.import_module('.'.join(path.relative_to(HERE).with_suffix('').parts)).main()\n"
                      '    except SystemExit:\n        pass\n')}


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


def world(draw, folder, table):
    # The page states the folder of each command. A tool with no command is in any folder of the tools.
    names = sorted({tool for tool, _ in table.values()})
    names += ['%s/tool_%d' % (pick(draw, FOLDERS), number) for number in {next(draw) % 1000 for _ in range(3)}]
    states = {name: pick(draw, (0, 0, 1, 3)) for name in names}
    for name, status in [*states.items(), ('core/Capital', 0), ('outside', 0)]:
        path = folder / (name + '.py')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(TOOL % (name, status, status), encoding='utf-8')
    return states


def asked(draw, folder, table, states):
    way, words = pick(draw, WAYS), [pick(draw, WORDS) for _ in range(next(draw) % 4)]
    loose = [name for name in states if '/tool_' in name]
    first = {'command': pick(draw, sorted(table)), 'alone': pick(draw, loose).rpartition('/')[2], 'unknown': 'none%d' % (next(draw) % 100),
             'outside': '../outside', 'capital': 'Capital', 'nothing': ''}[way]
    if way not in ('command', 'alone'):
        want = ('project.py: name a command: ' + ' '.join(table), [])
        return way, [first] + words if first or words else [], want
    alone = [name for name in loose if name.endswith('/' + first)]
    tool, more = table[first] if way == 'command' else (alone[0], [])
    program = (folder / (tool + '.py')).as_posix()
    return way, [first] + words, (states[tool] or None, [[tool, [program] + more + words]])


def run(code, folder, words):
    path, argv, modules, out = list(sys.path), sys.argv, set(sys.modules), io.StringIO()
    sys.argv, status = ['project.py'] + words, None
    try:
        with contextlib.redirect_stdout(out):
            space = {'__name__': 'project', '__file__': str(folder / 'project.py')}
            exec(code, space)
            space['main']()
    except SystemExit as error:
        status = error.code
    except Exception as error:
        return 'a stop by %s' % type(error).__name__, []
    finally:
        sys.path[:], sys.argv = path, argv
        for name in set(sys.modules) - modules:
            del sys.modules[name]
    said = [json.loads(line) for line in out.getvalue().splitlines()]
    return digests.gave((status, [[tool, [Path(args[0]).as_posix()] + args[1:]] for tool, args in said]), folder)


def checked(text, page, seeds, work):
    code, reach, failed, given = compile(text, 'project.py', 'exec'), {}, 0, []
    table = {name: (tool, more.split()) for name, tool, more in ROW.findall(page)}
    shutil.rmtree(work, ignore_errors=True)
    for seed in seeds:
        draw, faults, folder = drawn(seed), [], work.resolve() / str(seed)
        states = world(draw, folder, table)
        for _ in range(80):
            way, words, want = asked(draw, folder, table, states)
            digests.seen(way, words, want, folder=folder)
            got = run(code, folder, words)
            for kind in {way} | ({'words'} if len(words) > 1 else set()) | ({'status'} if want[0] in (1, 3) else set()):
                reach[kind] = reach.get(kind, 0) + 1
            if got != want:
                faults.append('%s gives %s, not %s' % (words, got, want))
        given.append(digests.taken(folder))
        failed += bool(faults)
        for line in faults[:2]:
            print('seed %d: %s' % (seed, line))
    print(digests.line_of(given))
    for kind in sorted(reach):
        print('the reach of %s: %d' % (kind, reach[kind]))
    print('the commands: %d in the page, %d seeds, %d fail' % (len(table), len(seeds), failed))


def main():
    # The arguments of the program: the root, the file of the seeds and the folder of the case.
    root, work = Path(sys.argv[1]), Path(sys.argv[3]) / 'work'
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    source, page = ((root / name).read_text(encoding='utf-8') for name in ('project.py', PAGE))
    for number, line in enumerate(sys.stdin, 1):
        old, new = CUTS.get(line.strip(), ('', ''))
        print('row %d:' % number)
        if old and source.count(old) != 1:
            print('the cut %s finds no text of project.py to change' % line.strip())
        checked(source.replace(old, new) if old else source, page, seeds, work)
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
