# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import hashlib
import io
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'shared'))

import rules
import digests
import guard

REWRITE = '.toolchain/tools/rewrite.py'
NAMES = ('open_it', 'close_it', 'read_it', 'write_it', 'told')
MOVES = ('nothing', 'nothing', 'the names', 'the callbacks', 'the source', 'the tool', 'the shared tool', 'a cut result', 'a result in use', 'a full disk',
         'no trees')
UNSCANNED = '#define H "b.h"\n#define N H\n#include N'
KEY = "folder / ('%s.%s.json' % (key, mark))"
CUTS = {'any-mark': (REWRITE, KEY, "folder / ('%s.%s.json' % (key, 'one'))"),
        'any-key': (REWRITE, KEY, "folder / ('one.%s.json' % mark)"),
        'no-callbacks': (REWRITE, '[SHARED, sorted(names), sorted(callbacks)]', '[SHARED, sorted(names)]'),
        'no-names': (REWRITE, '[SHARED, sorted(names), sorted(callbacks)]', '[SHARED, sorted(callbacks)]'),
        'no-shared': (REWRITE, '[SHARED, sorted(names), sorted(callbacks)]', '[sorted(names), sorted(callbacks)]'),
        'cut-stops': (REWRITE, 'except (FileNotFoundError, ValueError):', 'except FileNotFoundError:'),
        'write-outside': (REWRITE, '    try:\n        with out:\n            json.dump(value, out)\n',
                          '    with out:\n        json.dump(value, out)\n    try:\n'),
        'no-keep': (REWRITE, '                stored_at(path, stored)', '                pass'),
        'keeps-unscanned': (REWRITE, "    path, stored = folder / ('%s.%s.json' % (key, mark)), None\n",
                            "    key = key.removeprefix(UNSCANNED)\n"
                            "    path, stored = folder / ('%s.%s.json' % (key, mark)), None\n"),
        'read-stops': (REWRITE, '    with contextlib.suppress(OSError):\n        stored = read_tree(path, key)',
                       '    with contextlib.suppress(KeyError):\n        stored = read_tree(path, key)'),
        'write-stops': (REWRITE, '            with contextlib.suppress(OSError):\n                stored_at',
                        '            with contextlib.suppress(KeyError):\n                stored_at'),
        'part-stays': (REWRITE, '        os.unlink(out.name)\n        raise', '        raise'),
        'raw': (REWRITE, 'json.loads(json.dumps(use(root, job[0], kept_tree(root, folder, key, job[1]))))',
                'use(root, job[0], kept_tree(root, folder, key, job[1]))')}
rules.CUTS = CUTS


def some(draw, items):
    return [one for one in items if next(draw) % 2]


def source_of(draw):
    lines = ['// %d' % (next(draw) % 1000)] + [UNSCANNED] * (next(draw) % 5 == 0)
    return '\n'.join(lines + ['// %s %s' % (rules.pick(draw, ('use', 'def', 'dec')), rules.pick(draw, NAMES))
                              for _ in range(next(draw) % 7)]) + '\n'


def scene(draw):
    first = {'names': some(draw, NAMES), 'callbacks': some(draw, NAMES), 'source': source_of(draw)}
    steps = []
    for _ in range(3 + next(draw) % 5):
        move = rules.pick(draw, MOVES)
        value = {'the names': some(draw, NAMES), 'a full disk': some(draw, NAMES), 'the callbacks': some(draw, NAMES),
                 'the source': source_of(draw)}.get(move)
        steps.append([move, value])
    return {'first': first, 'steps': steps}


def node_of(line, at):
    kind, name = line.split()[1:]
    place = {'_file': 'src/a.c', 'offset': at}
    if kind == 'use':
        return {'kind': 'DeclRefExpr', 'range': {'begin': place},
                'referencedDecl': {'kind': 'FunctionDecl', 'name': name}}
    inner = [{'kind': 'ParmVarDecl', 'type': {'qualType': 'int'}}] + [{'kind': 'CompoundStmt'}] * (kind == 'def')
    return {'kind': 'FunctionDecl', 'name': name, 'type': {'qualType': 'int (int)'}, 'loc': place,
            'range': {'end': place}, 'inner': inner}


def tree_of(text):
    lines = [line for line in text.splitlines() if line.startswith('// ') and len(line.split()) == 3]
    return {'kind': 'TranslationUnitDecl', 'inner': [node_of(line, at) for at, line in enumerate(lines)]}


class Disk:
    # The files of the kept results: a result can be in use by a different run, or the disk can be full.
    def __init__(self):
        self.held, self.full, self.read, self.replace, self.dump = False, False, Path.read_text, os.replace, json.dump

    def __enter__(self):
        Path.read_text = lambda path, **more: self.reads(path, **more)
        os.replace, json.dump = self.replaces, self.dumps
        return self

    def __exit__(self, *failed):
        Path.read_text, os.replace, json.dump = self.read, self.replace, self.dump

    def is_result(self, path):
        return Path(path).name.count('.') == 2 and Path(path).suffix == '.json'

    def reads(self, path, **more):
        if self.held and self.is_result(path):
            raise PermissionError(13, 'Permission denied', str(path))
        return self.read(path, **more)

    def replaces(self, old, new):
        if self.held and self.is_result(new):
            raise PermissionError(13, 'Permission denied', str(new))
        return self.replace(old, new)

    def dumps(self, value, out):
        if self.full and not isinstance(value, dict):
            out.write('[')
            raise OSError(28, 'No space left on device')
        return self.dump(value, out)


def moved(rewrite, now, disk, trees, move, value):
    disk.held, disk.full = move == 'a result in use', move == 'a full disk'
    if value is not None:
        now['names' if move == 'a full disk' else move.split()[1]] = value
    if move == 'the tool':
        rewrite.OWN = hashlib.sha256(rewrite.OWN).digest()
    if move == 'the shared tool':
        rewrite.SHARED = hashlib.sha256(rewrite.SHARED.encode()).hexdigest()
    if move == 'a cut result':
        for path in trees.glob('*.json'):
            path.write_text('[', encoding='utf-8')
    if move == 'no trees':
        for path in trees.glob('*.json'):
            if path.name.count('.') == 1:
                path.unlink()


def tried(rewrite, base, one):
    (base / 'src').mkdir(parents=True)
    now, trees, calls, faults, kinds = dict(one['first']), base / 'build' / 'trees', [], [], []
    rewrite.dumped = lambda command, root: tree_of((Path(root) / 'src' / 'a.c').read_text(encoding='utf-8'))
    known = set()
    with Disk() as disk:
        for move, value in [['the first run', None]] + one['steps']:
            moved(rewrite, now, disk, trees, move, value)
            (base / 'src' / 'a.c').write_text(now['source'], encoding='utf-8')
            names, callbacks = sorted(now['names']), sorted(now['callbacks'])

            def use(root, path, tree):
                calls.append(path)
                return rewrite.found(root, path, tree, names, callbacks)
            command = ['zig', 'cc', '-fsyntax-only', '-o', 'build/a.dump', 'src/a.c']
            before, unscanned = len(calls), UNSCANNED in now['source']
            said = rules.stopped(lambda: list(rewrite.dumps(base, [('src/a.c', command)], 1, trees, use,
                                                            rewrite.mark_of(names, callbacks))[1].values()))
            tree = tree_of(now['source'])
            want = json.loads(json.dumps(rewrite.found(base, 'src/a.c', tree, names, callbacks)))
            got = said[1][0] if said[0] == 'gives' else said
            if move == 'a cut result':
                known.clear()
            case = (now['source'], rewrite.OWN, rewrite.SHARED, tuple(names), tuple(callbacks))
            asks = case not in known or unscanned or disk.held
            if got != want:
                faults.append('after %s, the result is %s, not %s' % (move, got, want))
            if len(calls) - before != asks:
                faults.append('after %s, the run reads %d trees, not %d' % (move, len(calls) - before, asks))
            if not (unscanned or disk.held or disk.full):
                known.add(case)
            kinds += ['a run after %s' % move] + ['a kept result'] * (not asks) + ['no kept key'] * unscanned
    faults += ['the run leaves %s' % path.name for path in trees.glob('*.part')]
    return kinds, faults


def run_mode(rewrite, made, work, mode):
    reach, failed, own = {}, 0, (rewrite.OWN, rewrite.SHARED)
    for seed, scenes in made:
        digests.at(seed)
        found = []
        for number, one in enumerate(scenes):
            rewrite.OWN, rewrite.SHARED = own
            with contextlib.redirect_stdout(io.StringIO()):
                kinds, faults = tried(rewrite, work / ('%d-%d' % (seed, number)), one)
            rules.counted(reach, kinds)
            found += faults
            if found and mode in CUTS:
                break
        for line in found[:3]:
            print('seed %d: %s' % (seed, line))
        failed += bool(found)
        if found and mode in CUTS:
            break
    print(digests.by_seed([seed for seed, _ in made], made, work))
    for name in sorted(reach):
        print('the reach of %s: %d' % (name, reach[name]))
    print('the kept results: %d seeds, %d fail' % (len(made), failed))


def main():
    root, work = Path(sys.argv[1]), Path(sys.argv[3]).resolve()
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    os.environ.update(MC23T_LOCKS=str(work / 'locks'), MC23T_MACHINE=str(work / 'machine'))
    finder, told, made = rules.Tools(root / '.toolchain' / 'tools'), {}, []
    sys.meta_path.insert(0, finder)
    for seed in seeds:
        draw = rules.drawn(seed)
        made.append((seed, [scene(draw) for _ in range(12)]))
    for number, line in enumerate(sys.stdin, 1):
        mode, out = line.strip(), io.StringIO()
        print('row %d:' % number)
        if mode not in told:
            rules.loaded(root, finder, mode)
            rewrite = __import__('rewrite')
            with contextlib.redirect_stdout(out):
                run_mode(rewrite, made, work / mode, mode)
            told[mode] = out.getvalue()
        print('%srow %d done' % (told[mode], number), flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
