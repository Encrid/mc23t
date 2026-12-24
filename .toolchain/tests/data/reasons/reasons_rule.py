# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import io
import json
import subprocess
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1] / 'shared'))
import rules

TOOL, SHARED, CHECK = ('.toolchain/tools/%s.py' % name for name in ('reasons', 'shared', 'check'))
PROJECT, MORE = '.toolchain/project.toml', '.toolchain/config/more.toml'
HEAD = '[project]\nname = "p"\ntargets = ["x86_64-linux-gnu"]\n'
KINDS = ('message', 'format', 'wire', 'code', 'whole')
LISTED = 'message, format, wire, code, whole'
CLASSES = ('flag', 'matches', 'twin', 'bare', 'other', 'word', 'zero', 'plain')
BY_RULE = ('flag', 'matches', 'twin')
WRONG = ('rule', 'other', '', True, 3, ['message'])
TEXTS = (None, '', '  ', 3, 'a fault of 2 parts', 'a lost frame')
STATED = ('none', 'none-left', 'equal', 'fewer', 'more', 'left-0', 'zero', 'below', 'text', 'true')
CUTS = {'no-seeds': (TOOL, "ruled = 'seeds' in case or names", 'ruled = names'),
        'no-flag': (TOOL, ' or names_seeds(given, claims)', ''),
        'no-claim': (TOOL, '    count = flag and', '    return bool(flag)\n    count = flag and'),
        'no-count': (TOOL, ' and count.search(text)', ''),
        'part-count': (TOOL, "r'(?<![0-9])%s(?![0-9])'", "r'%s'"),
        'no-word': (TOOL, r"re.search(r'\bseeds?\b', text) and ", ''),
        'zero-count': (TOOL, '--seeds ([1-9][0-9]*)', '--seeds ([0-9]+)'),
        'no-twin': (TOOL, "if one.get('in') == row.get('in')]", 'if one is row]'),
        'no-run': (TOOL, "' '.join([*case['run'], row.get('in', '')])", "row.get('in', '')"),
        'no-table-kind': (TOOL, 'row.get(key, case.get(key))', "row.get(key, case.get(key) if key != 'kind' else None)"),
        'no-row-kind': (TOOL, 'row.get(key, case.get(key))', "(case if key == 'kind' else row).get(key, case.get(key))"),
        'no-wrong': (TOOL, 'if kind not in (None, RULE, BARE, *KINDS)]', 'if False]'),
        'rule-text': (TOOL, "RULE = ('rule',)", "RULE = 'rule'"),
        'no-catches': (TOOL, "bare = kind == 'whole' and", 'bare = False and'),
        'blank': (TOOL, ' and text.strip())', ')'),
        'no-text': (TOOL, 'isinstance(text, str) and text.strip()', 'text and str(text).strip()'),
        'no-table-catches': (TOOL, 'row.get(key, case.get(key))', "row.get(key, case.get(key) if key == 'kind' else None)"),
        'no-reason': (TOOL, 'for path, name, _ in left]', 'for path, name, _ in left[:0]]'),
        'no-more': (TOOL, 'if len(left) > stated:', 'if len(left) > stated + 1:'),
        'no-fewer': (TOOL, 'elif len(left) < stated:', 'elif len(left) < stated - 1:'),
        'no-zero': (TOOL, ' or stated < 1:', ':'),
        'no-type': (TOOL, 'if type(stated) is not int or', 'if not isinstance(stated, int) or'),
        'no-largest': (TOOL, 'key=lambda one: (-one[1], one[0])', 'key=lambda one: one[0]'),
        'no-key': (SHARED, "'seeds', 'kind', 'catches'}", "'seeds', 'catches'}"),
        'no-row-key': (SHARED, "'refused', 'kind', 'catches'}", "'refused', 'kind'}"),
        'no-raise': (TOOL, ' and after > before:', ' and after > before + 1:'),
        'no-start': (TOOL, '.returncode:\n        return None', '.returncode:\n        return 0'),
        'no-absent': (TOOL, 'if stated else 0', 'if stated else None'),
        'no-config': (TOOL, ", '.toolchain/config')", ',)'),
        'comments': (TOOL, r"r'^[^#\n]*\bno", r"r'^.*\bno"),
        'no-git': (TOOL, "if not shutil.which('git'):", 'if False:'),
        'no-span': (CHECK, "tool in ('commits', 'reasons')", "tool == 'commits'"),
        'no-tool': (CHECK, "'commits', 'reasons', ", "'commits', ")}
HISTORY = ('no-raise', 'no-start', 'no-absent', 'no-config', 'comments', 'no-git')
FIXED = (2, 9, 10, None, 1)
rules.CUTS = CUTS


def row_of(draw, kind, number, back):
    count, name = 2 + rules.pick(draw, range(90)), 'r%d' % number
    said = {'flag': '%s: seeds 1 to %d: all pass' % (name, count), 'matches': 'the %d seeds pass' % count,
            'other': 'seeds 1 to 1%d3' % count, 'word': '%d pass' % count, 'zero': 'seeds 0', 'plain': 'seeds 1 to 8'}
    given = '%s --seeds %d' % (name, 0 if kind == 'zero' else count)
    return {'name': name, 'in': back or (name if kind == 'plain' else given),
            'claims': {'matches' if kind == 'matches' else 'line': [said.get(kind, 'done')]}, 'false': 'cut'}


def reasoned(draw, item, reached):
    if next(draw) % 3 == 0:
        reached.append('a wrong kind')
        item['kind'] = rules.pick(draw, WRONG)
    elif next(draw) % 2:
        item['kind'] = rules.pick(draw, KINDS + ('whole',) * 3)
    text = rules.pick(draw, TEXTS)
    if item.get('kind') == 'whole' and text is not None:
        item['catches'] = text


def reason_of(row, case, reached):
    kind = row['kind'] if 'kind' in row else case.get('kind')
    if kind != 'whole':
        return kind
    text = row['catches'] if 'catches' in row else case.get('catches')
    good = text in TEXTS[4:]
    reached.append('whole with a text' if good else 'whole with the text %r' % text)
    reached += ['whole with the text of its table'] * ('catches' not in row and good)
    return 'whole' if good else ('no text',)


def table_of(draw, case, number, whole, reached):
    case['rows'], found = [], []
    for index in range(1 + next(draw) % 7):
        kind = rules.pick(draw, CLASSES)
        flags = [row['in'] for row, (_, ruled, _) in zip(case['rows'], found) if ruled and '--seeds' in row['in']]
        back = flags[0] if kind == 'twin' and flags else None
        kind = 'flag' if kind == 'twin' and not back else kind
        row = row_of(draw, kind, 100 * number + index, back)
        reached.append(kind)
        if next(draw) % 3 == 0:
            reached.append('a kind of a row')
            reasoned(draw, row, reached)
        case['rows'].append(row)
        found.append((row['name'], whole or kind in BY_RULE, reason_of(row, case, reached)))
    return case, found


def case_of(draw, number, reached):
    case = {'name': 'c%d' % number, 'run': ['p'], 'claims': {'status': 0}}
    shape = rules.pick(draw, ('table', 'table', 'table', 'seeds', 'run', 'alone'))
    reached.append(shape)
    if shape == 'seeds':
        case['seeds'] = [1, 2]
    if shape == 'run' or (shape == 'alone' and next(draw) % 2):
        case['run'] = ['p', '--seeds', '7']
        case['claims']['line'] = ['seeds 1 to 7: 7 pass']
    if next(draw) % 3 == 0:
        reached.append('a kind of a table')
        reasoned(draw, case, reached)
    whole = shape == 'seeds' or len(case['run']) > 1
    if shape == 'alone':
        return case, [(case['name'], whole, reason_of(case, case, reached))]
    return table_of(draw, case, number, whole, reached)


def toml(value):
    if isinstance(value, dict):
        return '{ %s }' % ', '.join('%s = %s' % (json.dumps(key), toml(one)) for key, one in value.items())
    return '[%s]' % ', '.join(map(toml, value)) if isinstance(value, list) else json.dumps(value)


def by_size(rows):
    paths = [path for path, *_ in rows]
    order = sorted(set(paths), key=lambda path: (len(paths) - paths.count(path), path))
    return ', '.join('%s %d' % (path, paths.count(path)) for path in order[:5])


def number_of(draw, kind, left):
    return {'none': None, 'none-left': None, 'equal': left or None, 'fewer': left - 1 - next(draw) % 2,
            'more': left + 1, 'left-0': 1 + next(draw) % 3, 'zero': 0, 'below': -1, 'text': 'many',
            'true': True}[kind]


def wanted(rows, stated):
    lines = ['%s: the row %s states the kind %s, and a kind is %s' % (path, name, kind, LISTED)
             for path, name, ruled, kind in rows if not ruled and kind not in (None, ('no text',), *KINDS)]
    lines += ['%s: the row %s has the kind whole and no catches: state the fault that it catches and no rule of a part '
              'can see' % (path, name) for path, name, ruled, kind in rows if not ruled and kind == ('no text',)]
    left = [row for row in rows if not row[2] and row[3] is None]
    many = '%d rows are written by hand with no reason, and [test] no_reason states %s: ' % (len(left), stated)
    if stated is None:
        lines += ['%s: the row %s is written by hand with no reason: make it a rule, or state its kind: %s'
                  % (path, name, LISTED) for path, name, *_ in left]
    elif isinstance(stated, (str, bool)) or stated <= 0:
        lines.append('[test] no_reason is %s, and it is a whole number of 1 or more: at 0, remove the key' % stated)
    elif stated != len(left):
        lines.append(many + ('remove the key' if not left else '%s. The largest files: %s' % (
            'make the new rows rules' if stated < len(left) else 'write %d' % len(left), by_size(left))))
    return ended(lines, len(rows))


def ended(lines, count):
    return lines + ['faults: %d' % len(lines)] if lines else ['no fault in %d rows' % count]


def text_of(cases):
    return ''.join('[[case]]\n%s\n' % ''.join('%s = %s\n' % (key, toml(one)) for key, one in case.items())
                   for case in cases)


def project(draw, work, index):
    kind, rows, files = STATED[index % len(STATED)], [], {}
    reached = ['the number ' + kind]
    folder = rules.pick(draw, ('tests/cases', 'tests/shared/cases'))
    for number in range(0 if kind in ('left-0', 'none-left') else 2 + next(draw) % 6):
        path = '%s/%sg%d.toml' % (folder, rules.pick(draw, ('', 'a/', 'a/b/')), number)
        made = [case_of(draw, 10 * number + one, reached) for one in range(1 + next(draw) % 4)]
        files[path] = [case for case, _ in made]
        rows += [(path, *found) for _, one in made for found in one]
    stated = number_of(draw, kind, sum(not ruled and given is None for _, _, ruled, given in rows))
    texts = {name: text_of(cases) for name, cases in files.items()}
    texts[PROJECT] = '%s[test]\ncases = "%s"\n%s' % (HEAD, folder,
                                                    '' if stated is None else 'no_reason = %s\n' % toml(stated))
    order = {path: number for number, path in enumerate(sorted(files, key=Path))}
    rows.sort(key=lambda row: order[row[0]])
    return rules.written(work, texts), [case for cases in files.values() for case in cases], wanted(rows, stated), reached


def commits_made(work, script):
    rules.written(work, {PROJECT: HEAD})
    subprocess.run(['git', 'init', '-q', '-b', 'dev', str(work)], check=True)
    subprocess.run(['git', '-C', str(work), 'fast-import', '--quiet'], input=''.join(script).encode(), check=True)
    return subprocess.run(['git', '-C', str(work), 'log', '--reverse', '--format=%h', 'dev'], capture_output=True,
                          text=True, check=True).stdout.split()


def history(draw, work):
    states, script, reached, lines, tool, number = [], [], [], [], False, None
    for step in range(9):
        tool = step > 0
        number = FIXED[step] if step < len(FIXED) else rules.pick(draw, (None, 1, 5, 6, 7, 40, number and number + 1))
        stated = '# no_reason = 99\n' if next(draw) % 3 == 0 else ''
        stated += '' if number is None else 'no_reason = %d\n' % number
        states.append((tool, number or 0, number is None))
        files = {PROJECT: HEAD, MORE: '# %d\n' % step, TOOL: 'x\n' if tool else ''}
        files[rules.pick(draw, (PROJECT, MORE))] += '[test]\n' + stated
        script.append('commit refs/heads/dev\ncommitter c23 <c23@example.com> %d +0000\ndata 1\nx\n' % (step + 1))
        script += ['M 100644 inline %s\ndata %d\n%s\n' % (path, len(text), text) for path, text in files.items() if text]
    for commit, (before, first, absent), (_, then, _) in zip(commits_made(work, script)[1:], states, states[1:]):
        if then > first:
            reached.append('raised, with no tool before' if not before else 'raised')
            reached += ['raised from no key'] * absent + ['raised by 1'] * (then == first + 1) if before else []
            line = '%s: [test] no_reason goes from %d to %d, and it may only fall' % (commit, first, then)
            lines = [line] * before + lines
    return work, [], ended(lines, 0), reached


def said_by(tool, *words):
    out, old = io.StringIO(), sys.argv
    sys.argv = ['reasons.py', *map(str, words)]
    try:
        with contextlib.redirect_stdout(out):
            tool.main()
    except SystemExit:
        pass
    finally:
        sys.argv = old
    return out.getvalue().splitlines()


def keys_refused(shared, cases):
    for case in cases:
        for what, item in [('case', case)] + [('row', row) for row in case.get('rows', [])]:
            verdict, said = rules.stopped(shared.known, item, what, 'x')
            if verdict != 'gives':
                yield said


def spans(check, draw):
    asked, span = [], 'x%d..HEAD' % (next(draw) % 1000)
    done = types.SimpleNamespace(returncode=0)
    check.subprocess = types.SimpleNamespace(run=lambda words: asked.append(words) or done)
    check.scope = lambda *given: True
    for words, want in (([], []), (['--commits', span], ['commits.py', 'reasons.py'])):
        asked.clear()
        said_by(check, '--root', HERE.parents[4], *words)
        given = [Path(one[1]).name for one in asked if '--commits' in one and one[-1] == span]
        ran = [Path(one[1]).name for one in asked].count('reasons.py')
        if given != want or ran != 1:
            yield 'check %s gives the span to %s, not %s, and runs reasons.py %d times' % (words, given, want, ran)


def judged(tool, shared, item, more):
    root, cases, want, _ = item
    got = said_by(tool, '--root', root, *more)
    faults = ['the line %r, not %r' % pair for pair in zip(got + [None] * len(want), want + [None] * len(got))
              if pair[0] != pair[1]]
    return faults[:1] + list(keys_refused(shared, cases))[:1]


def no_git(tool, past):
    real, tool.shutil = tool.shutil, types.SimpleNamespace(which=lambda name: None)
    try:
        got = said_by(tool, '--root', past[0], '--commits', 'dev')
    finally:
        tool.shutil = real
    return [] if got == ended([], 0) else ['with no git: %s' % got[0]]


def run_mode(tool, shared, check, mode, made):
    reach, failed = {}, 0
    for seed, projects, past in made:
        found = [line for item in projects if mode not in HISTORY for line in judged(tool, shared, item, [])]
        if mode in HISTORY + ('kept',):
            found += judged(tool, shared, past, ['--commits', 'dev'])
            found += no_git(tool, past)
        found += spans(check, rules.drawn(seed))
        for line in found[:3]:
            print('seed %d: %s' % (seed, line))
        failed += bool(found)
        for item in projects + [past]:
            rules.counted(reach, item[3])
    for name in sorted(reach):
        print('the reach of %s: %d' % (name, reach[name]))
    print('the reasons: %d seeds, %d fail' % (len(made), failed))


def main():
    root, work = Path(sys.argv[1]), Path(sys.argv[3])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    finder, told, made = rules.Tools(root / '.toolchain' / 'tools'), {}, []
    sys.meta_path.insert(0, finder)
    for seed in seeds:
        draw = rules.drawn(seed)
        made.append((seed, [project(draw, work / ('%d-%d' % (seed, one)), one) for one in range(10)],
                     history(draw, work / ('%d-git' % seed))))
    for number, line in enumerate(sys.stdin, 1):
        mode, out = line.strip(), io.StringIO()
        print('row %d:' % number)
        if mode not in told:
            rules.loaded(root, finder, mode)
            tools = [__import__(name) for name in ('reasons', 'shared', 'check')]
            with contextlib.redirect_stdout(out):
                run_mode(*tools, mode, made)
            told[mode] = out.getvalue()
        print('%srow %d done' % (told[mode], number), flush=True)


if __name__ == '__main__':
    main()
