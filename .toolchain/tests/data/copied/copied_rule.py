# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import hashlib
import io
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'shared'))

import rules
import digests
import guard

TOOL, CHECK = '.toolchain/tools/copied.py', '.toolchain/tools/check.py'
HEAD = '# The header of a copy, year %d\n#\n# Its license.\n'
CHANGED = '%s is not the text that the toolchain tests: take that text back, or bring the change to the toolchain'
GONE = '%s is not there, and [copied] lists it'
WRITE = '[copied] %s: write the hash of the file, or a table with the hash of each name'
KINDS = {'def': 'def {0}(a):\n    kept = a + {1}\n\n    return kept{2}', 'async': 'async def {0}(a):\n    return {1}{2}',
         'wrapped': '@plain\n@plain\ndef {0}(a):\n    return {1}{2}', 'class': 'class {0}:\n    size = {1}{2}\n',
         'constant': '{0} = {1}{2}', 'typed': '{0}: int = {1}{2}', 'pair': '{0}, {0}_twin = {1}{2}, 4',
         'table': '{0} = [\n    {1}{2},\n    7,\n]',
         'guarded': 'if flag:\n    {0} = {1}{2}\nelse:\n    {0} = 5', 'inner': 'if flag:\n    def {0}(a):\n        return {1}{2}'}
TOUCHES = {'adds': '{0} += 1', 'defines': 'if flag:\n    def {0}(a):\n        return 2', 'imports': 'from other import {0}',
           'renames': 'import other as {0}', 'tries': 'try:\n    {0} = 0\nexcept OSError:\n    pass',
           'loops': 'for {0} in ():\n    pass', 'deletes': 'del {0}', 'calls': '{0}.append(3)', 'fills': '{0}[2] = 3',
           'catches': 'try:\n    pass\nexcept OSError as {0}:\n    pass',
           'sets': 'def set_{0}(a):\n    global {0}\n    {0} = set_{0}', 'names': 'late_{0} = ({0} := 3)',
           'matches': 'match flag:\n    case {0}:\n        pass', 'packs': 'import {0}.more'}
BESIDE = {'reads': 'if flag:\n    print(%s)', 'copies': 'beside = %s.size', 'types': 'beside: int = %s.size',
          'hides': 'if flag:\n    def beside(a):\n        %s = a', 'lists': 'if flag:\n    beside = [1 for %s in ()]'}
CHANGES = ('nothing', 'head', 'between', 'order', 'ends', 'listed', 'listed', 'above', 'other', 'part gone', 'file gone',
           'touched', 'touched', 'touched', 'beside', 'beside', 'beside', 'beside')
CUTS = {'no-changed': (TOOL, ' or sum_of(parts[part]) != stated', ''),
        'no-gone': (TOOL, 'if part not in parts or sum_of', 'if part in parts and sum_of'),
        'gone-is-changed': (TOOL, '(CHANGED if part in parts else GONE)', 'CHANGED'),
        'no-file': (TOOL, '        return [GONE % path_of(name)]', '        return []'),
        'no-shape': (TOOL, '        return [WRITE % name]', '        return []'),
        'empty-table': (TOOL, 'if not table or not all', 'if not all'),
        'with-head': (TOOL, "return '\\n'.join(lines[start:])", "return '\\n'.join(lines)"),
        'every-comment': (TOOL, "start = next((at for at, line in enumerate(lines) if not line.startswith('#')), len(lines))",
                          "lines, start = [line for line in lines if not line.startswith('#')], 0"),
        'no-wrapper': (TOOL, "[one.lineno for one in getattr(node, 'decorator_list', [])]", '[]'),
        'first-line': (TOOL, 'lines[first - 1:node.end_lineno]', 'lines[first - 1:first]'),
        'last-part': (TOOL, "parts.setdefault(name, []).append('\\n'.join(lines[first - 1:node.end_lineno]))",
                      "parts[name] = ['\\n'.join(lines[first - 1:node.end_lineno])]"),
        'no-class': (TOOL, 'ast.AsyncFunctionDef, ast.ClassDef)', 'ast.AsyncFunctionDef)'),
        'no-async': (TOOL, 'ast.FunctionDef, ast.AsyncFunctionDef, ', 'ast.FunctionDef, '),
        'no-typed': (TOOL, ' else [\n        node.target] if isinstance(node, ast.AnnAssign)', ''),
        'no-touch': (TOOL, 'names_touched(node) & made', 'names_bound(node) if isinstance(node, (*SHAPES, ast.Assign, ast.AnnAssign)) else ()'),
        'no-import': (TOOL, 'if isinstance(one, ast.alias) or (', 'if False and isinstance(one, ast.alias) or ('),
        'no-base': (TOOL, 'or (isinstance(one, (ast.Attribute, ast.Subscript))', 'or (False'),
        'no-bound': (TOOL, 'in body for name in names_bound(node)}',
                     'in body if isinstance(node, (*SHAPES, ast.Assign, ast.AnnAssign)) for name in names_bound(node)}'),
        'no-handler': (TOOL, '(*SHAPES, ast.ExceptHandler, ast.MatchAs, ast.MatchStar)', 'SHAPES'),
        'no-global': (TOOL, 'if isinstance(one, ast.Global) for', 'if False for'),
        'no-walrus': (TOOL, 'if isinstance(one, ast.NamedExpr)]', 'if False]'),
        'every-scope': (TOOL, '[] if isinstance(node, SCOPES) else ast', 'ast'),
        'every-read': (TOOL, ' and not isinstance(one.ctx, ast.Load)', ''),
        'no-assign': (TOOL, 'node.targets if isinstance(node, ast.Assign) else ', ''),
        'no-pair': (TOOL, 'for one in own_nodes(place)]\n    found += ', 'for one in [place]]\n    found += '),
        'no-closure': (TOOL, 'sorted(closed(reads, wanted))', 'sorted(wanted)'),
        'one-step': (TOOL, ' & set(reads) - found', ' & set(reads) - found if not found - names else set()'),
        'no-lost': (TOOL, '        if lost:', '        if False:'),
        'no-asked-file': (TOOL, "if path.is_file() else die('--of: %s is not there' % path_of(file))",
                          "if path.is_file() else ''"),
        'no-start': (TOOL, 'name if name == START else ', ''),
        'not-in-check': (CHECK, "'reasons', 'copied', ", "'reasons', ")}
rules.CUTS = CUTS


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def module(draw, number):
    parts, names = [], []
    for at in range(2 + next(draw) % 6):
        kind = rules.pick(draw, sorted(KINDS))
        name = 'part_%d_%d' % (number, at)
        used = sorted({rules.pick(draw, names) for _ in range(next(draw) % 3)}) if names else []
        text = KINDS[kind].format(name, next(draw) % 90, ''.join(' + ' + one for one in used)).rstrip('\n')
        parts.append({'names': [name] + ([name + '_twin'] if kind == 'pair' else []), 'text': text, 'uses': used,
                      'kind': kind})
        names += parts[-1]['names']
    if next(draw) % 3 == 0 and parts[0]['kind'] == 'constant':
        parts.append({'names': parts[0]['names'], 'text': '%s = %s + 1' % (parts[0]['names'][0], parts[0]['names'][0]),
                      'uses': [], 'kind': 'again'})
    elif next(draw) % 4 == 0:
        parts.append(dict(touch(draw, rules.pick(draw, names)), kind='again'))
    return parts


def touch(draw, name):
    way = rules.pick(draw, sorted(TOUCHES))
    more = {'sets': ['set_' + name], 'names': ['late_' + name]}.get(way, [])
    return {'names': [name] + more, 'text': TOUCHES[way].format(name), 'uses': [], 'kind': way}


def written(parts, year=2026):
    return HEAD % year + 'import ast\n# A note.\n\n\n' + '\n\n\n'.join(part['text'] for part in parts) + '\n'


def body(parts):
    return written(parts)[len(HEAD % 2026):]


def text_of(parts, name):
    return '\n'.join(part['text'] for part in parts if name in part['names'])


def changed(draw, parts, listed, change, reached):
    parts = [dict(part) for part in parts]
    mine = [part for part in parts if listed is None or set(part['names']) & set(listed)]
    part = rules.pick(draw, mine if change in ('listed', 'above', 'part gone', 'beside') else
                      [part for part in parts if part not in mine] or parts)
    if change in ('listed', 'other', 'above'):
        lines = part['text'].split('\n')
        at = 0 if change == 'above' else len(lines) - 1
        lines[at] = lines[at] + '  # changed'
        part['text'] = '\n'.join(lines)
    if change == 'part gone':
        parts = [one for one in parts if one['names'] != part['names']]
    if change == 'order' and parts[-1]['kind'] != 'again':
        parts.reverse()
    if change == 'touched':
        parts.append(touch(draw, rules.pick(draw, listed or part['names'])))
    if change == 'beside':
        way = rules.pick(draw, sorted(BESIDE) + ['types'] * 3)
        text = BESIDE[way]
        parts.append({'names': ['beside'], 'text': text % part['names'][0], 'uses': [], 'kind': 'beside'})
        reached.append('a statement that %s beside a part' % way)
    return parts


def fault_lines(path, before, after, listed):
    if listed is None:
        return [CHANGED % path] * (body(before) != body(after))
    names = {name for part in after for name in part['names']}
    return [(CHANGED if name in names else GONE) % ('%s: %s' % (path, name))
            for name in listed if text_of(before, name) != text_of(after, name)]


def placed(name):
    return name if name == 'project.py' else '.toolchain/tools/' + name


def project(draw):
    files, table, want, reached, whole = {}, [], [], [], {}
    for number in range(1 + next(draw) % 4):
        name, parts = 'tool_%d.py' % number if number or next(draw) % 3 else 'project.py', module(draw, number)
        names = sorted({name for part in parts for name in part['names']})
        listed = None if next(draw) % 3 == 0 else sorted({rules.pick(draw, names) for _ in range(1 + next(draw) % 3)})
        change = rules.pick(draw, CHANGES)
        after = changed(draw, parts, listed, change, reached)
        text = written(after, 2027 if change == 'head' else 2026)
        path, whole[name] = placed(name), parts
        reached += ['the file project.py'] * (name == path)
        text = text.replace('\n\n\n', '\n\n# Between 2 parts.\n\n', 2) if change == 'between' else text
        if change != 'file gone':
            files[path] = text.replace('\n', '\r\n') if change == 'ends' else text
        if listed is None:
            table.append('"%s" = "%s"\n' % (name, digest(body(parts))))
        else:
            table.append(('"%s" = { %s }\n' % (name, ', '.join('%s = "%s"' % (one, digest(text_of(parts, one)))
                                                              for one in listed))))
        faults = [GONE % path] if change == 'file gone' else fault_lines(path, parts, after, listed)
        if change == 'between' and listed is None:
            faults = [CHANGED % path]
        want += faults
        reached += ['the change %s of %s' % (change, 'a file' if listed is None else 'parts')]
        reached += ['a statement that %s a part' % after[-1]['kind']] * (change == 'touched' and listed is not None)
        reached += ['the kind %s' % part['kind'] for part in parts if listed and set(part['names']) & set(listed)]
    wrong = rules.pick(draw, ('', '', '', '7', '{}', '{ one = 3 }'))
    if wrong:
        table.append('"wrong.py" = %s\n' % wrong)
        want.append(WRITE % 'wrong.py')
        reached.append('the wrong entry %s' % wrong)
    files['.toolchain/config/copied.toml'] = '[copied]\n' + ''.join(table)
    count = sum(len(one) if isinstance(one, dict) else 1 for one in tomllib.loads(''.join(table)).values())
    return files, want + ['faults: %d' % len(want)] if want else ['no fault in %d copied parts' % count], reached, \
        asked_of(draw, whole, reached)


def asked_of(draw, whole, reached):
    asked, want = [], {}
    for name, parts in whole.items():
        names = sorted({one for part in parts for one in part['names']})
        if next(draw) % 3 == 0:
            asked.append(name)
            want[name] = digest(body(parts))
            continue
        todo = [rules.pick(draw, names)]
        asked.append('%s:%s' % (name, todo[0]))
        found = set()
        while todo:
            one = todo.pop()
            found.add(one)
            todo += [use for part in parts if one in part['names'] for use in part['uses'] + part['names']
                     if use not in found]
        want[name] = {one: digest(text_of(parts, one)) for one in found}
    first = next(iter(whole))
    lost = rules.pick(draw, ('', '', '', 'gone.py', first + ':gone', 'gone.py:gone'))
    stop = {'': None, first + ':gone': '--of: %s has no gone' % placed(first)}.get(
        lost, '--of: .toolchain/tools/gone.py is not there')
    asked += [lost] * bool(lost)
    reached += ['the asked %s gone' % ('name' if lost == first + ':gone' else 'file')] * bool(lost)
    return {placed(name): written(parts) for name, parts in whole.items()}, asked, want, stop


def said_by(tool, *words):
    out, sys.argv = io.StringIO(), ['copied.py', *map(str, words)]
    with contextlib.redirect_stdout(out):
        verdict, said = rules.stopped(tool.main)
    return verdict, said, out.getvalue()


def judged(tool, root, one):
    want = one[1]
    verdict, said, out = said_by(tool, '--root', root)
    got = (verdict, str(said), out.splitlines())
    must = ('stops', '1', want) if want[-1].startswith('faults: ') else ('gives', 'None', want)
    return [] if got == must else ['%r, not %r' % (got, must)]


def named(tool, root, one):
    _, asked, want, stop = one[3]
    verdict, said, out = said_by(tool, '--root', root, *(word for name in asked for word in ('--of', name)))
    if stop:
        return [] if (verdict, said) == ('stops', stop) else ['--of %s: %s %s, not %s' % (asked, verdict, said, stop)]
    if verdict != 'gives':
        return ['--of %s: %s %s' % (asked, verdict, said)]
    got = tomllib.loads(out)['copied']
    return [] if got == want else ['--of %s gives %r, not %r' % (asked, got, want)]


def run_mode(tool, check, made):
    reach, failed = {}, 0
    for seed, projects in made:
        digests.at(seed)
        found = [line for (root, whole), one in projects for line in judged(tool, root, one) + named(tool, whole, one)]
        found += ['check runs copied.py %d times' % check.TOOLS.count('copied')] * (check.TOOLS.count('copied') != 1)
        for line in found[:3]:
            print('seed %d: %s' % (seed, line))
        failed += bool(found)
        for _, one in projects:
            rules.counted(reach, one[2])
    print(digests.by_seed([one[0] for one in made], [(seed, one) for seed, projects in made for _, one in projects]))
    for name in sorted(reach):
        print('the reach of %s: %d' % (name, reach[name]))
    print('the copied parts: %d seeds, %d fail' % (len(made), failed))


def main():
    root, work = Path(sys.argv[1]), Path(sys.argv[3])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    finder, told, made = rules.Tools(root / '.toolchain' / 'tools'), {}, []
    sys.meta_path.insert(0, finder)
    for seed in seeds:
        draw, projects = rules.drawn(seed), []
        for number in range(48):
            one = project(draw)
            base = work / ('%d-%d' % (seed, number))
            projects.append(((rules.written(base / 'copy', one[0]), rules.written(base / 'whole', one[3][0])), one))
        made.append((seed, projects))
    for number, line in enumerate(sys.stdin, 1):
        mode, out = line.strip(), io.StringIO()
        print('row %d:' % number)
        if mode not in told:
            rules.loaded(root, finder, mode)
            tools = [__import__(name) for name in ('copied', 'check')]
            with contextlib.redirect_stdout(out):
                run_mode(*tools, made)
            told[mode] = out.getvalue()
        print('%srow %d done' % (told[mode], number), flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
