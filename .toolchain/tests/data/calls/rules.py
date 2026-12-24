# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import fnmatch
import functools
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
ROOT = 'D:/w/p'
NAMES = ('walk', 'grow', 'pick', 'turn', 'fill', 'seek', 'make', 'drop')
JUMPS = ('setjmp', 'longjmp', '_setjmpex', '__builtin_longjmp')
ALLOCATES = ('malloc', 'calloc', 'realloc', 'free', 'strdup')
SOURCES = ('src/a.c', 'src/b.c', 'src/c.c')
HEADER = 'include/g.h'
FORCED = (['src/a.c', 'src/b.c'], [('src/a.c', 'make', False, ['grow']), ('src/a.c', 'grow', False, ['malloc']),
                                    ('src/b.c', 'walk', False, ['make', 'grow', 'free'])], ['src/a.c'])
GLOBS = ([], ['src/a.c'], ['src/[ab].c'], ['src/*'], [HEADER], ['src/b.c', HEADER])
CUTS = {'no-self': ('calls.py', 'if len(group) > 1 or any(callee == key for', 'if len(group) > 1 or any(False for'),
        'no-mutual': ('calls.py', 'if len(group) > 1 or any(', 'if any('),
        'no-static': ('calls.py', "return '%s:%s' % (path, name) if static else name", 'return name'),
        'no-jumps': ('calls.py', 'if called in JUMPS:', 'if False:'),
        'no-direct': ('calls.py', 'elif not started and called in ALLOCATES:', 'elif False:'),
        'no-indirect': ('calls.py', 'elif not started and callee in reach and', 'elif False and'),
        'no-depth': ('calls.py', 'while grown:', 'while False:'),
        'no-init': ('calls.py', 'started = any(fnmatch.fnmatch(path, glob) for glob in init)', 'started = False'),
        'no-expansion': ('calls.py', "(begin.get('expansionLoc') or begin)", 'begin'),
        'no-body': ('calls.py', ' or not has_body(node):', ':'),
        'no-tops': ('calls.py', "rewrite.project_path(node.get('loc', {}), root)",
                    "rewrite.project_path(node.get('loc', {}), root, None)"),
        'line-from-0': ('calls.py', "count(b'\\n', 0, at) + 1", "count(b'\\n', 0, at)"),
        'no-unmade': ('rewrite.py', 'if file not in outputs:', 'if False:'),
        'open-cycle': ('rewrite.py', 'path[path.index(index):] + [index]', 'path[path.index(index):]'),
        'no-transitive': ('rewrite.py', 'stack += [(index, True)] + [(after, False) for after in edges[index]]',
                          'stack += [(index, True)]'),
        'no-stopped': ('rewrite.py', 'except SystemExit:', 'except ZeroDivisionError:'),
        'no-set': ('calls.py', 'return sorted(set(found))', 'return sorted(found)'),
        'no-direct-makers': ('rewrite.py', 'for start in {index for artifact in needing for index in edges[',
                             'for start in {index for artifact in [] for index in edges['),
        'all-makers': ('rewrite.py', 'return [rows[index] for index in sorted(chosen)]', 'return rows')}


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


class Text:
    def __init__(self, data):
        self.data = data

    def read_bytes(self):
        return self.data


class Root:
    def __init__(self, texts):
        self.texts = texts

    def as_posix(self):
        return ROOT

    def __truediv__(self, path):
        return Text(self.texts[path])


class Made(str):
    def resolve(self):
        return self

    def as_posix(self):
        return str(self)


def project(draw):
    files = list(SOURCES[:1 + next(draw) % 3]) + ([HEADER] if next(draw) % 2 else [])
    taken, functions = set(), []
    for path in files:
        for name in sorted(sorted({pick(draw, NAMES) for _ in range(1 + next(draw) % 3)}), key=lambda _: next(draw)):
            static = path == HEADER or name in taken or next(draw) % 3 == 0
            taken |= set() if static else {name}
            functions.append((path, name, static))
    known = [name for _, name, _ in functions]
    callees = [[pick(draw, (pick(draw, known),) * 6 + (pick(draw, JUMPS), pick(draw, ALLOCATES), 'printf'))
                for _ in range(next(draw) % 4)] for _ in functions]
    for calls in callees:
        calls += calls[-1:] if next(draw) % 3 == 0 else []
    return files, [row + (calls,) for row, calls in zip(functions, callees)], pick(draw, GLOBS)


def ranged(draw, at, kinds):
    if next(draw) % 4:
        return {'begin': {'offset': at}}
    kinds.add('macro')
    return {'begin': {'offset': 7 + next(draw) % 50, 'expansionLoc': {'offset': at}}}


def spelled(draw, path):
    return pick(draw, (ROOT + '/' + path, ROOT.lower() + '/' + path, './' + path,
                       (ROOT + '/' + path).replace('/', '\\'), path))


def written(draw, path, functions, kinds, lines_of):
    lines, placed, ending = ['#include "g.h"', ''], [], pick(draw, ('\n', '\r\n'))
    for row in functions:
        if row[0] == path:
            head, calls = len(lines), []
            lines += ['%sint %s(int n)' % ('static ' if row[2] else '', row[1]), '{']
            for callee in row[3]:
                if calls and calls[-1][0] == callee and next(draw) % 2:
                    kinds |= {'same-line'} if callee in JUMPS + ALLOCATES else set()
                    calls.append((callee, len(lines) - 1, len(lines[-1]) + 1))
                    lines[-1] += ' %s(n);' % callee
                    continue
                lines += [''] * (next(draw) % 3)
                calls.append((callee, len(lines), 4 + next(draw) % 3))
                lines.append(' ' * calls[-1][2] + '%s(n);' % callee)
            lines.append('}')
            placed.append((row, head, calls))
    starts, total = [], 0
    for line in lines:
        starts.append(total)
        total += len(line) + len(ending)
    nodes = []
    for row, head, calls in placed:
        lines_of[row[0], row[1]] = (head + 1, [line + 1 for _, line, _ in calls])
        refs = [{'kind': 'CallExpr', 'inner': [{'kind': 'ImplicitCastExpr', 'inner': [
            {'kind': 'DeclRefExpr', 'referencedDecl': {'kind': 'FunctionDecl', 'name': callee},
             'range': ranged(draw, starts[line] + column, kinds)}]},
            {'kind': 'DeclRefExpr', 'referencedDecl': {'kind': 'ParmVarDecl', 'name': 'n'}}]}
            for callee, line, column in calls]
        node = {'kind': 'FunctionDecl', 'name': row[1], 'loc': {'_file': spelled(draw, path)},
                'range': ranged(draw, starts[head], kinds),
                'inner': [{'kind': 'ParmVarDecl', 'name': 'n'}, {'kind': 'CompoundStmt', 'inner': refs}]}
        node.update({'storageClass': 'static'} if row[2] else {})
        nodes.append(node)
    return ending.join(lines).encode(), nodes


def noise(draw, kinds):
    made = [{'kind': 'TypedefDecl', 'name': 'size_t'}]
    if next(draw) % 2:
        kinds.add('prototype')
        made.append({'kind': 'FunctionDecl', 'name': pick(draw, NAMES), 'loc': {'_file': ROOT + '/src/a.c'},
                     'range': {'begin': {'offset': 0}}, 'inner': [
                         {'kind': 'ParmVarDecl', 'name': 'n'},
                         {'kind': 'DeclRefExpr', 'referencedDecl': {'kind': 'FunctionDecl', 'name': 'malloc'}}]})
    if next(draw) % 2:
        kinds.add('outside')
        call = {'kind': 'DeclRefExpr', 'referencedDecl': {'kind': 'FunctionDecl', 'name': pick(draw, ALLOCATES)},
                'range': {'begin': {'offset': 3}}}
        made.append({'kind': 'FunctionDecl', 'name': 'sys_%d' % (next(draw) % 9),
                     'loc': {'_file': pick(draw, ('lib/x.c', ROOT + '/tests/t.c'))},
                     'range': {'begin': {'offset': 0}}, 'inner': [{'kind': 'CompoundStmt', 'inner': [call]}]})
    return made


def graph_input(draw, forced=None):
    files, functions, init = forced or project(draw)
    kinds, lines_of, texts, trees = set(), {}, {'lib/x.c': b'x\n' * 9, 'tests/t.c': b'x\n' * 9}, []
    header = []
    if HEADER in files:
        texts[HEADER], header = written(draw, HEADER, functions, kinds, lines_of)
    for path in files:
        if path != HEADER:
            texts[path], nodes = written(draw, path, functions, kinds, lines_of)
            trees.append({'kind': 'TranslationUnitDecl', 'inner': noise(draw, kinds) + nodes})
    for tree in trees[:1 + next(draw) % len(trees)]:
        tree['inner'] = header + tree['inner']
    kinds |= {'header'} if header else set()
    names = [name for _, name, _, _ in functions]
    kinds |= {'static-twin'} if len(set(names)) < len(names) else set()
    return 'the graph', kinds, (Root(texts), trees, init), graph_wanted(functions, init, lines_of, kinds)


def started(path, init):
    return any(fnmatch.fnmatch(path, glob) for glob in init)


def reached_of(key, keys, edges):
    seen, waiting = set(), [key]
    while waiting:
        for callee, _ in edges[waiting.pop()]:
            if callee in keys and callee not in seen:
                seen.add(callee)
                waiting.append(callee)
    return seen


def graph_wanted(functions, init, lines_of, kinds):
    statics = {(path, name) for path, name, static, _ in functions if static}
    keys = {(path + ':' + name if static else name): (path, name) for path, name, static, _ in functions}
    edges = {key: [] for key in keys}
    for path, name, static, calls in functions:
        edges[path + ':' + name if static else name] = [
            (path + ':' + callee if (path, callee) in statics else callee, callee) for callee in calls]
    reached = {key: reached_of(key, keys, edges) for key in keys}
    direct = {key for key in keys if any(name in ALLOCATES for _, name in edges[key])}
    takes = direct | {key for key in keys if reached[key] & direct}
    found = set()
    for key, (path, name) in keys.items():
        head, lines = lines_of[path, name]
        if key in reached[key]:
            others = [keys[one][1] for one in sorted(keys)
                      if one != key and one in reached[key] and key in reached[one]]
            kinds.add('mutual' if others else 'self')
            found.add((path, head, 'C4', "'%s' calls itself through %s" % (name, ', '.join(others)) if others
                       else "'%s' calls itself" % name, name))
        kinds |= {'init'} if started(path, init) and key in direct else set()
        for (callee, called), line in zip(edges[key], lines):
            if called in JUMPS:
                kinds.add('jump')
                found.add((path, line, 'C4', "'%s' calls %s" % (name, called), name))
            elif not started(path, init) and called in ALLOCATES:
                kinds.add('direct')
                found.add((path, line, 'A6', "'%s' calls %s, and its file is not in [check] init" % (name, called),
                           name))
            elif not started(path, init) and callee in takes and started(keys[callee][0], init):
                kinds.add('indirect' if callee in direct else 'deep')
                found.add((path, line, 'A6', "'%s' calls '%s', which takes memory, and its file is not in "
                                             "[check] init" % (name, called), name))
    return sorted(found)


def makers_input(draw, chain=False, stopped=False):
    count = 3 if chain else 2 + next(draw) % 5
    rows = [{'name': 'a%d' % index, 'out': Made('/o/a%d.h' % index)} for index in range(count)]
    for index, row in enumerate(rows):
        row['inputs'] = [rows[index - 1]['out']][:index] if chain else [
            pick(draw, rows if next(draw) % 6 == 0 else rows[:index] or rows)['out'] for _ in range(next(draw) % 3)]
    needing = [rows[-1]] if chain else [row for row in rows if next(draw) % 2] or [rows[0]]
    if not chain and next(draw) % 4 == 0:
        pick(draw, needing)['inputs'].append(Made('/s/plain.h'))
    stop = stopped or next(draw) % 4 == 0 and not chain
    kinds, want = set(), makers_wanted(rows, needing, stop)
    kinds.add('made-' + want[0])
    return 'the made inputs', kinds, (rows, needing, stop), want


def makers_wanted(rows, needing, stop):
    outputs = {row['out']: index for index, row in enumerate(rows)}
    for row in needing:
        for file in row['inputs']:
            if file not in outputs:
                return 'unmade', 'calls.py: the dumps of %s need %s, and no step of the build makes it' % (
                    row['name'], file)
    edges = [[outputs[file] for file in row['inputs'] if file in outputs] for row in rows]
    first = {after for row in needing for after in edges[rows.index(row)]}
    reach, waiting = set(first), list(first)
    while waiting:
        for after in edges[waiting.pop()]:
            if after not in reach:
                reach.add(after)
                waiting.append(after)
    for index in reach:
        seen, waiting = set(), list(edges[index])
        while waiting:
            one = waiting.pop()
            if one not in seen:
                seen.add(one)
                waiting += edges[one]
        if index in seen:
            return 'cycle', {rows[one]['name']: [rows[after]['name'] for after in edges[one]] for one in reach}
    names = [rows[index]['name'] for index in sorted(reach)]
    kind = 'deep' if reach - first else 'direct' if reach else 'none'
    if stop and names:
        return 'stopped', 'the build of a made input of the dumps stopped: %s' % ', '.join(names)
    return kind, names


def ran(call):
    out, err, old = io.StringIO(), io.StringIO(), sys.argv
    sys.argv, status, got = ['calls.py'], 0, None
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            got = call()
    except SystemExit as stop:
        status = stop.code if isinstance(stop.code, int) else 1
        err.write('' if isinstance(stop.code, int) or stop.code is None else str(stop.code))
    except Exception as error:
        status = 'a stop by %s: %s' % (type(error).__name__, error)
    finally:
        sys.argv = old
    if not isinstance(status, str):
        digests.gave((status, got, out.getvalue()))
    return status, got, out.getvalue() + err.getvalue()


def graph_fault(spaces, data, want):
    root, trees, init = data
    calls = spaces['calls.py']

    def graphed():
        nodes, edges = calls['graph_of']([(calls['defined'](root, tree), []) for tree in trees])
        return calls['faults'](root, nodes, edges, init)
    status, got, said = ran(graphed)
    if status == 0 and got == want:
        return None
    return 'init %s, %d trees: status %s %s, the faults %s, not %s' % (init, len(trees), status, said, got, want)


def makers_fault(spaces, data, want):
    rows, needing, stop = data
    rewrite, asked = spaces['rewrite.py'], []
    names = {row['name']: row for row in rows}

    def graphed(config, values, makers):
        asked.append([row['name'] for row in makers])
        if stop and makers:
            sys.exit(1)
    rewrite['build'] = type('build', (), {'artifacts': staticmethod(lambda config: rows),
                                          'output_of': staticmethod(lambda config, values, row: (row, row['out'])),
                                          'graphed': staticmethod(graphed)})
    rewrite['input_files'] = lambda config, values, row: row['inputs']
    status, _, said = ran(lambda: rewrite['inputs_made']({}, {}, needing))
    kind, text = want
    if kind == 'cycle':
        lead = 'calls.py: the made inputs of the dumps form a cycle: '
        named = said.strip()[len(lead):].split(', ') if said.startswith(lead) else []
        ring = len(named) > 1 and named[0] == named[-1] and all(
            one in text and after in text[one] for one, after in zip(named, named[1:]))
        held = status == 1 and ring and not asked
    elif kind in ('unmade', 'stopped'):
        held = status not in (0, None) and said.strip() == text and (bool(asked) == (kind == 'stopped'))
    else:
        held = status == 0 and not said and asked == [text]
    if held:
        return None
    return '%s with %s needing %s: status %s, %r, built %s, not %s' % (
        kind, {row: names[row]['inputs'] for row in names}, [row['name'] for row in needing], status, said, asked,
        text)


@functools.cache
def compiled(tools, mode):
    texts = {name: (tools / name).read_text(encoding='utf-8') for name in ('calls.py', 'rewrite.py')}
    if mode in CUTS:
        name, old, new = CUTS[mode]
        if old not in texts[name]:
            print('the cut %s finds no text of %s to change' % (mode, name))
        texts[name] = texts[name].replace(old, new)
    spaces = {}
    for name, text in texts.items():
        spaces[name] = {'__name__': name[:-3], '__file__': str(tools / name)}
        exec(compile(text, str(tools / name), 'exec'), spaces[name])
    return spaces


def inputs(seeds):
    made, reach = [], {}
    for seed in seeds:
        draw = drawn(seed)
        made += [(seed,) + graph_input(draw) for _ in range(15)] + [(seed,) + graph_input(draw, FORCED)]
        made += [(seed,) + makers_input(draw) for _ in range(14)] + [(seed,) + makers_input(draw, True, True),
                                                                    (seed,) + makers_input(draw, True)]
    for _, _, kinds, _, _ in made:
        for kind in kinds:
            reach[kind] = reach.get(kind, 0) + 1
    return made, reach


def main():
    root, seeds = Path(sys.argv[1]), Path(sys.argv[2])
    seeds = [int(one) for one in seeds.read_text(encoding='utf-8').split()]
    tools = (root / '.toolchain' / 'tools').resolve()
    sys.path.insert(0, str(tools))
    for name in ('shared', 'build', 'exceptions', 'rewrite'):
        __import__(name)
    made, reach = inputs(seeds)
    answers = {}
    for number, line in enumerate(sys.stdin, 1):
        mode = line.strip()
        if mode not in answers:
            held = io.TextIOWrapper(io.BytesIO(), encoding='utf-8')
            with contextlib.redirect_stdout(held):
                answer(tools, mode, made, reach, seeds)
            held.flush()
            answers[mode] = held.buffer.getvalue().decode('utf-8')
        print('row %d:' % number)
        sys.stdout.write(answers[mode])
        print('row %d done' % number, flush=True)


def answer(tools, mode, made, reach, seeds):
    judges = {'the graph': graph_fault, 'the made inputs': makers_fault}
    spaces = compiled(tools, mode)
    failed = {rule: set() for rule in judges}
    for seed, rule, _, data, want in made:
        digests.at(seed)
        fault = judges[rule](spaces, data, want)
        if fault:
            failed[rule].add(seed)
            print('seed %d: %s: %s' % (seed, rule, fault))
    for kind in sorted(reach):
        print('the reach of %s: %d' % (kind, reach[kind]))
    print(digests.by_seed(seeds, [(one[0], one[1], [getattr(part, 'texts', part) for part in one[3]]) for one in made]))
    for rule, seeds_failed in failed.items():
        print('%s: %d seeds, %d fail' % (rule, len(seeds), len(seeds_failed)))


if __name__ == '__main__':
    guard.guarded()
    main()
