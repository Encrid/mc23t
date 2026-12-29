# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import hashlib
import io
import json
import subprocess
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1] / 'shared'))
import rules

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

TOOL, SHARED, CHECK, TEST = ('.toolchain/tools/%s.py' % name for name in ('reasons', 'shared', 'check', 'test'))
PROJECT, MORE, OWN = '.toolchain/project.toml', '.toolchain/config/m\u00f6re.toml', '.toolchain/tests/settings.toml'
HEAD = '[project]\nname = "p"\ntargets = ["x86_64-linux-gnu"]\n'
KINDS = ('message', 'format', 'wire', 'code', 'whole')
LISTED = 'message, format, wire, code, whole'
CLASSES = ('flag', 'matches', 'twin', 'bare', 'other', 'word', 'zero', 'plain')
BY_SEEDS = ('flag', 'matches', 'twin')
WRONG = ('rule', 'seeded', 'other', '', True, 3, ['message'])
TEXTS = (None, '', '  ', 3, 'a fault of 2 parts', 'a lost frame')
STATED = ('none', 'none-left', 'equal', 'fewer', 'more', 'left-0', 'zero', 'below', 'text', 'true')
SHOWS = ('line', 'has', 'matches', 'order')
GOOD, SEEDED, NO_TEXT = '<rule>', '<seeded>', '<no text>'
SAYS = {'no_reason': (None, 'are written by hand with no reason', 'make the new rows rules',
                      'is written by hand with no reason: make it a rule, or state its kind: ' + LISTED),
        'no_inputs': (SEEDED, 'are rules that do not claim their inputs', 'claim the inputs of the new rows',
                      'is a rule that does not claim its inputs: write inputs = true in its claims')}
KIND = 'row.get(key, case.get(key))'
CUTS = {'no-seeds': (TOOL, "if 'seeds' in case or names", 'if names'),
        'no-flag': (TOOL, ' or names_seeds(given, mine + twins)', ''),
        'no-claim': (TOOL, '    count = flag and', '    return bool(flag)\n    count = flag and'),
        'no-count': (TOOL, ' and count.search(text)', ''),
        'part-count': (TOOL, "r'(?<![0-9])%s(?![0-9])'", "r'%s'"),
        'no-word': (TOOL, r"re.search(r'\bseeds?\b', text) and ", ''),
        'zero-count': (TOOL, '--seeds ([1-9][0-9]*)', '--seeds ([0-9]+)'),
        'no-twin': (TOOL, 'mine + twins', 'mine'),
        'no-run': (TOOL, "' '.join([*case['run'], row.get('in', '')])", "row.get('in', '')"),
        'no-inputs': (TOOL, 'return RULE if shown else SEEDED', 'return RULE'),
        'no-case-inputs': (TOOL, 'is True for claim in mine)', 'is True for claim in mine[1:])'),
        'false-inputs': (TOOL, "claim.get('inputs') is True", "'inputs' in claim"),
        'no-sweep': (TOOL, "if 'sweep' in case and", 'if False and'),
        'bare-sweep': (TOOL, "'sweep' in case and shown and", "'sweep' in case and"),
        'step-sweep': (TOOL, ' and not any(key in claim for claim in mine for key in STEPS)', ''),
        'step-table': (TOOL, 'for claim in mine for key in STEPS', 'for claim in mine[1:] for key in STEPS'),
        'no-table-kind': (TOOL, KIND, "row.get(key, case.get(key) if key != 'kind' else None)"),
        'no-row-kind': (TOOL, KIND, "(case if key == 'kind' else row).get(key, case.get(key))"),
        'no-wrong': (TOOL, 'if kind not in (None, RULE, SEEDED, BARE, *KINDS)]', 'if False]'),
        'rule-text': (TOOL, "RULE, SEEDED, BARE = ('rule',)", "RULE, SEEDED, BARE = 'rule'"),
        'no-catches': (TOOL, "return BARE if kind == 'whole' and", 'return BARE if False and'),
        'blank': (TOOL, ' and text.strip())', ')'),
        'no-text': (TOOL, 'isinstance(text, str) and text.strip()', 'text and str(text).strip()'),
        'no-table-catches': (TOOL, KIND, "row.get(key, case.get(key) if key == 'kind' else None)"),
        'any-count': (TOOL, "return 'seeds' in case and any(map(", 'return any(map('),
        'zero-seeds': (TOOL, r"re.compile(r'\b[1-9][0-9]* seeds\b')", r"re.compile(r'\b[0-9]+ seeds\b')"),
        'no-row-count': (TOOL, 'for one in (case, row) for', 'for one in (case,) for'),
        'no-table-count': (TOOL, 'for one in (case, row) for', 'for one in (row,) for'),
        **{'no-%s-count' % key: (TOOL, "SHOWS = ('line', 'has', 'matches', 'order')", 'SHOWS = %r' % (
            tuple(one for one in ('line', 'has', 'matches', 'order') if one != key),))
           for key in ('line', 'has', 'matches', 'order')},
        'no-reason': (TOOL, 'for path, name, _ in rows]', 'for path, name, _ in rows[:0]]'),
        'no-more': (TOOL, 'if len(rows) == stated:', 'if len(rows) in (stated, stated + 1):'),
        'no-fewer': (TOOL, 'if len(rows) == stated:', 'if len(rows) in (stated, stated - 1):'),
        'no-zero': (TOOL, ' or stated < 1:', ':'),
        'no-type': (TOOL, 'if type(stated) is not int or', 'if not isinstance(stated, int) or'),
        'no-largest': (TOOL, 'key=lambda one: (-one[1], one[0])', 'key=lambda one: one[0]'),
        'no-own': (TOOL, 'if own.parent.is_dir():', 'if False:'),
        'no-own-file': (TOOL, 'if own.parent.is_dir():', 'if own.is_file():'),
        'no-key': (SHARED, "'seeds', 'kind', 'catches'}", "'seeds', 'catches'}"),
        'no-row-key': (SHARED, "'refused', 'kind', 'catches'}", "'refused', 'kind'}"),
        'no-inputs-key': (SHARED, "'output', 'refused', 'inputs'}", "'output', 'refused'}"),
        'no-raise': (TOOL, 'if number > before.get(name, number)]', 'if number > before.get(name, number) + 1]'),
        'no-merge': (TOOL, ", ['--merges', span])", ')'),
        'no-full': (TOOL, "['--full-history', span", '[span'),
        'first-parent': (TOOL, 'one) for one in parents[commit]]', 'one) for one in parents[commit][:1]]'),
        'last-parent': (TOOL, '{name: min(', '{name: max('),
        'no-quote': (TOOL, "'grep', '-z', ", "'grep', "),
        'no-table-text': (TOOL, '            return None\n', '            continue\n'),
        'every-table': (TOOL, "table = tomllib.loads(text).get('test', {})",
                        "table = {key: 98 for key in LEFT if '98' in text} | tomllib.loads(text).get('test', {})"),
        'no-start': (TOOL, 'if key in tool and (not mark or OWN in tool)}', 'if key in tool or not mark}'),
        'no-own-start': (TOOL, ' and (not mark or OWN in tool)}', '}'),
        'no-absent': (TOOL, 'return {(mark, key): numbers.get((mark, key), 0) for',
                      'return {(mark, key): numbers.get((mark, key), 10 ** 9) for'),
        'no-config': (TOOL, ", '.toolchain/config')", ',)'),
        'no-git': (TOOL, "if not shutil.which('git'):", 'if False:'),
        'no-span': (CHECK, "tool in ('commits', 'reasons')", "tool == 'commits'"),
        'no-tool': (CHECK, "'commits', 'reasons', ", "'commits', "),
        'same-inputs': (TEST, 'len(set(line)) > 1 and ', ''),
        'zero-digest': (TEST, r'0+\Z|', ''), 'nothing-sha256': (TEST, r'|e3b0c442', ''),
        'nothing-md5': (TEST, '|d41d8cd9', ''), 'nothing-fnv64': (TEST, '|cbf29ce484222325', ''),
        'nothing-fnv32': (TEST, '|811c9dc5', ''),
        'every-word': (TEST, ' and all(map(DIGEST.fullmatch, line))', ''),
        'short-digest': (TEST, '[0-9a-f]{8,}', '[0-9a-f]+'),
        'no-seeds-count': (TEST, 'count in (None, len(line))', 'True'),
        'no-helper': (TEST, "known(use.get('helper', {}).get('claims', {}), 'claim of a helper', path)", 'pass'),
        'no-false-helper': (TEST, "for use in (case, case.get('false', {})):", 'for use in (case,):'),
        'late-kind': (TOOL, 'if kind not in (None, *KINDS):', "if kind not in (None, *KINDS) and 'seeds' not in case:"),
        'one-line': (TEST, 'bool(lines) and all(', 'bool(lines) and any('),
        'no-line': (TEST, 'bool(lines) and all(', 'all('),
        'false-row': (TEST, 'if held and not broken and any(', 'if held and any('),
        'no-table-claim': (TEST, "[claims[0], rows[at]['claims']], b", "[rows[at]['claims']], b"),
        'no-row-claim': (TEST, "[claims[0], rows[at]['claims']], b", '[claims[0]], b'),
        'no-alone': (TEST, "return varied(held, broken, claims[:1], ends[0][1], mine.get('seeds'))", 'return graded(held, broken)')}
HISTORY = ('no-raise', 'no-start', 'no-own-start', 'no-absent', 'no-config', 'no-merge', 'no-full',
           'first-parent', 'last-parent', 'no-quote', 'no-table-text', 'every-table', 'no-git')
FIXED = (2, 9, 10, None, 1)
rules.CUTS = CUTS


def row_of(draw, kind, number, back):
    count, name = 2 + rules.pick(draw, range(90)), 'r%d' % number
    said = {'flag': '%s: seeds 1 to %d: all pass' % (name, count), 'matches': 'the %d seeds pass' % count,
            'other': 'seeds 1 to 1%d3' % count, 'word': '%d pass' % count, 'zero': 'seeds 0', 'plain': 'seeds 1 to 8'}
    given = '%s --seeds %d' % (name, 0 if kind == 'zero' else count)
    claims = {'matches' if kind == 'matches' else 'line': [said.get(kind, 'done')]}
    if next(draw) % 4 == 0:
        claims[rules.pick(draw, ('order', 'output'))] = ['a'] if 'order' in claims else ['a', 'b']
    return {'name': name, 'in': back or (name if kind == 'plain' else given), 'claims': claims, 'false': 'cut'}


def claimed(draw, claims):
    shown = rules.pick(draw, (True, None, None, False))
    if shown is not None:
        claims['inputs'] = shown


def reasoned(draw, item, reached):
    if next(draw) % 3 == 0:
        reached.append('a wrong kind')
        item['kind'] = rules.pick(draw, WRONG)
    elif next(draw) % 2:
        item['kind'] = rules.pick(draw, KINDS + ('whole',) * 3)
    text = rules.pick(draw, TEXTS)
    if item.get('kind') == 'whole' and text is not None:
        item['catches'] = text


def reason_of(row, case, seeded, reached):
    kind = row['kind'] if 'kind' in row else case.get('kind')
    if kind is not None and kind not in KINDS:
        reached += ['a wrong kind of a rule'] * bool(seeded or 'sweep' in case)
        return kind
    shown = [where for where, claims in (('row', row['claims']), ('case', case['claims']))
             if claims.get('inputs', 0) is True]
    if 'sweep' in case:
        steps = [where for where, claims in (('row', row['claims']), ('case', case['claims']))
                 if {'order', 'output'} & set(claims)]
        reached.append('a sweep %s inputs%s' % ('with' if shown else 'with no', ' and with steps' if steps else ''))
        reached += ['a sweep with the steps of its table'] * bool(shown and steps == ['case'])
        if shown and not steps:
            return GOOD
    if seeded:
        reached.append('a rule with inputs of the %s' % shown[-1] if shown else 'a rule with no inputs')
        return GOOD if shown else SEEDED
    if kind != 'whole':
        return kind
    text = row['catches'] if 'catches' in row else case.get('catches')
    good = text in TEXTS[4:]
    reached.append('whole with a text' if good else 'whole with the text %r' % text)
    reached += ['whole with the text of its table'] * ('catches' not in row and good)
    return 'whole' if good else NO_TEXT


def table_of(draw, case, number, whole, reached):
    case['rows'], found, flags = [], [], []
    for index in range(1 + next(draw) % 7):
        kind = rules.pick(draw, CLASSES)
        kind = 'flag' if kind == 'twin' and not flags else kind
        row = row_of(draw, kind, 100 * number + index, flags[0] if kind == 'twin' else None)
        claimed(draw, row['claims'])
        flags += [row['in']] * (kind in ('flag', 'matches'))
        reached.append(kind)
        if next(draw) % 4 == 0:
            key = rules.pick(draw, SHOWS)
            zero = next(draw) % 4 == 0
            row['claims'].setdefault(key, []).append('fails in 0 seeds' if zero else 'the 99 seeds pass')
            reached.append('no seeds in a claim' if zero else 'a number of seeds in %s, %s' % (key, 'a rule' if 'seeds' in case else 'no rule'))
        if next(draw) % 3 == 0:
            reached.append('a kind of a row')
            reasoned(draw, row, reached)
        case['rows'].append(row)
        found.append((row['name'], reason_of(row, case, whole or kind in BY_SEEDS, reached)))
    return case, found


def case_of(draw, number, reached):
    case = {'name': 'c%d' % number, 'run': ['p'], 'claims': {'status': 0}}
    shape = rules.pick(draw, ('table', 'table', 'table', 'seeds', 'run', 'alone', 'sweep', 'sweep'))
    reached.append(shape)
    claimed(draw, case['claims'])
    if shape == 'seeds':
        case['seeds'] = [1, 2]
        if next(draw) % 3 == 0:
            case['claims']['line'] = ['12 seeds, 0 fail']
            reached.append('a number of seeds in a table')
    if shape == 'sweep':
        case['sweep'] = ['malloc']
        case['claims'].update({'order': ['a', 'b']} if next(draw) % 4 == 0 else {})
    if shape == 'run' or (shape == 'alone' and next(draw) % 2):
        case['run'] = ['p', '--seeds', '7']
        case['claims']['line'] = ['seeds 1 to 7: 7 pass']
    if next(draw) % 3 == 0:
        reached.append('a kind of a table')
        reasoned(draw, case, reached)
    whole = shape == 'seeds' or len(case['run']) > 1
    if shape == 'alone':
        return case, [(case['name'], reason_of(case, case, whole, reached))]
    return table_of(draw, case, number, whole, reached)


def toml(value):
    if isinstance(value, dict):
        return '{ %s }' % ', '.join('%s = %s' % (json.dumps(key), toml(one)) for key, one in value.items())
    return '[%s]' % ', '.join(map(toml, value)) if isinstance(value, list) else json.dumps(value)


def fixed_in(path, case):
    # The rows that state how many seeds run. The model takes the 2 texts of the generator, and no pattern.
    if 'seeds' not in case:
        return []
    texts = {'12 seeds, 0 fail', *('the %d seeds pass' % count for count in range(100))}
    return ['%s: the row %s claims the number of its seeds, so --seeds cannot add seeds: write the number as [0-9]+ in '
            'matches' % (path, row['name']) for row in case.get('rows', [case])
            if any(texts & set(claims.get(key, [])) for claims in (case['claims'], row['claims']) for key in SHOWS)]


def by_size(rows):
    paths = [path for path, *_ in rows]
    order = sorted(set(paths), key=lambda path: (len(paths) - paths.count(path), path))
    return ', '.join('%s %d' % (path, paths.count(path)) for path in order[:5])


def number_of(draw, kind, left):
    return {'none': None, 'none-left': None, 'equal': left or None, 'fewer': left - 1,
            'more': left + 1, 'left-0': 1 + next(draw) % 3, 'zero': 0, 'below': -1, 'text': 'many',
            'true': True}[kind]


def key_lines(rows, key, stated, mark):
    reason, many, more, one = SAYS[key]
    left = [row for row in rows if row[2] == reason]
    if stated is None:
        return ['%s: the row %s %s' % (path, name, one) for path, name, _ in left]
    if isinstance(stated, (str, bool)) or stated <= 0:
        return ['%s[test] %s is %s, and it is a whole number of 1 or more: at 0, remove the key' % (mark, key, stated)]
    if stated == len(left):
        return []
    tail = 'remove the key' if not left else '%s. The largest files: %s' % (
        more if stated < len(left) else 'write %d' % len(left), by_size(left))
    return ['%d rows %s, and %s[test] %s states %d: %s' % (len(left), many, mark, key, stated, tail)]


def wanted(rows, numbers, mark):
    known = (None, GOOD, SEEDED, NO_TEXT, *KINDS)
    lines = ['%s: the row %s states the kind %s, and a kind is %s' % (path, name, kind, LISTED)
             for path, name, kind in rows if kind not in known]
    lines += ['%s: the row %s has the kind whole and no catches: state the fault that it catches and no rule of a part '
              'can see' % (path, name) for path, name, kind in rows if kind == NO_TEXT]
    return lines + [line for key, stated in numbers.items() for line in key_lines(rows, key, stated, mark)]


def ended(lines, count):
    return lines + ['faults: %d' % len(lines)] if lines else ['no fault in %d rows' % count]


def text_of(cases):
    return ''.join('[[case]]\n%s\n' % ''.join('%s = %s\n' % (key, toml(one)) for key, one in case.items())
                   for case in cases)


def group_of(draw, folder, kinds, reached):
    rows, files = [], {}
    for number in range(0 if kinds[0] in ('left-0', 'none-left') else 2 + next(draw) % 6):
        path = '%s/%sg%d.toml' % (folder, rules.pick(draw, ('', 'a/', 'a/b/')), number)
        made = [case_of(draw, 10 * number + one, reached) for one in range(1 + next(draw) % 4)]
        files[path] = [case for case, _ in made]
        rows += [(path, *found) for _, one in made for found in one]
    order = {path: number for number, path in enumerate(sorted(files, key=Path))}
    rows.sort(key=lambda row: order[row[0]])
    numbers = {key: number_of(draw, kind, sum(row[2] == SAYS[key][0] for row in rows))
               for key, kind in zip(SAYS, kinds)}
    reached += ['the number %s of %s' % (kind, key) for key, kind in zip(SAYS, kinds)]
    text = '[test]\n' + ''.join('%s = %s\n' % (key, toml(one)) for key, one in numbers.items() if one is not None)
    return rows, files, numbers, text


def project(draw, work, index):
    reached, texts, cases, lines, count = [], {OWN.replace('settings', 'other'): ''} if index % 2 else {}, [], [], 0
    folder = rules.pick(draw, ('tests/cases', 'tests/shared/cases'))
    for mark, place, turn in (('', folder, index), (OWN + ': ', '.toolchain/tests/cases', index // 2))[:1 + index % 2]:
        kinds = STATED[turn], rules.pick(draw, STATED[:1] + STATED[2:5] + STATED[6:]) if turn else 'none'
        rows, files, numbers, text = group_of(draw, place, kinds, reached)
        texts.update({name: text_of(made) for name, made in files.items()})
        if mark and not any(one is not None for one in numbers.values()):
            reached.append('no settings of the toolchain')
        else:
            texts[OWN if mark else PROJECT] = text if mark else '%s%scases = "%s"\n' % (HEAD, text, folder)
        reached.append('the cases of the toolchain' if mark else 'the cases of the project')
        cases += [case for made in files.values() for case in made]
        fixed = [line for path in sorted(files, key=Path) for case in files[path] for line in fixed_in(path, case)]
        lines, count = lines + fixed + wanted(rows, numbers, mark), count + len(rows)
    return rules.written(work, texts), cases, ended(lines, count), reached


def commits_made(work, script):
    rules.written(work, {PROJECT: HEAD})
    subprocess.run(['git', 'init', '-q', '-b', 'dev', str(work)], check=True)
    subprocess.run(['git', '-C', str(work), 'fast-import', '--quiet'], input=''.join(script).encode(), check=True)
    return subprocess.run(['git', '-C', str(work), 'log', '--reverse', '--format=%h', 'dev'], capture_output=True,
                          text=True, check=True).stdout.split()


def number_text(draw, number):
    return rules.pick(draw, ('%d', '+%d', '0x%x', '0o%o')) % number if number < 10 else '_'.join(str(number))


def table_text(draw, stated, inline):
    lines = ['%s = %s' % (key if next(draw) % 2 else '"%s"' % key, number_text(draw, one)) for key, one in stated.items()]
    if not inline:
        return '[test]\n' + ''.join(line + '\n' for line in lines)
    return 'test = { %s }\n' % ', '.join(lines) if next(draw) % 2 else ''.join('test.%s\n' % line for line in lines)


def files_of(draw, step, numbers, support):
    files = {PROJECT: HEAD, MORE: '# %d\n' % step, OWN: '# %d\n' % step,
             TOOL: ''.join('%s\n' % ' '.join(name) for name in support)}
    for mark in ('', OWN):
        stated = {key: one for (where, key), one in numbers.items() if where == mark and one}
        name = mark or rules.pick(draw, (PROJECT, MORE))
        files[name] += table_text(draw, stated, name != PROJECT and next(draw) % 2)
        files[name] += ''.join(rules.pick(draw, ('# %s = 99\n', '[more.%s]\nx = "%s = 98"\n')).replace('%s', key)
                               for key in SAYS if next(draw) % 3 == 0)
    return files


def commit_text(step, files, parents):
    head = 'commit refs/heads/%s\nmark :%d\ncommitter c23 <c23@example.com> %d +0000\ndata 1\nx\n' % (
        'dev' if step < 9 or (step - 9) % 3 else 'side', step + 1, step + 1)
    head += ''.join('%s :%d\n' % (word, parent + 1) for word, parent in zip(('from', 'merge'), parents)) + 'deleteall\n'
    return head + ''.join('M 100644 inline %s\ndata %d\n%s\n' % (path, len(text), text)
                          for path, text in files.items() if text)


def line_of(draw, names):
    numbers = before = dict.fromkeys(names)
    for step in range(9):
        numbers = {name: FIXED[step] if step < len(FIXED) else
                   rules.pick(draw, (None, 1, 5, 6, 7, 40, one and one + 1)) for name, one in numbers.items()}
        support, broken = names[:(0, 1)[step]] if step < 2 else names, step in (5, 7)
        numbers = dict(before) if broken else numbers
        files = files_of(draw, step, numbers, support)
        files[rules.pick(draw, (PROJECT, MORE, OWN))] += '[test\n# no_reason' * broken
        before = numbers
        yield numbers, support, files, [step - 1] * bool(step), 'line after a broken text' if step in (6, 8) else 'line'


def states_of(draw, names):
    states = list(line_of(draw, names))
    for merge, kind in enumerate(('second', 'first', 'mixed')):
        last, step = len(states) - 1, len(states)
        up = {name: rules.pick(draw, (6, 8, 41)) for name in names}
        states.append((up, names, files_of(draw, step, up, names), [last], 'side'))
        down = {name: rules.pick(draw, (one - 1, one, None)) for name, one in up.items()}
        states.append((down, names, files_of(draw, step + 1, down, names), [last], 'line'))
        mixed = {name: rules.pick(draw, (up[name], down[name], 42)) for name in names}
        numbers, files = {'second': (up, states[step][2]), 'first': (down, states[step + 1][2]),
                          'mixed': (mixed, files_of(draw, step + 2, mixed, names))}[kind]
        states.append((numbers, names, files, [step + 1, step][::rules.pick(draw, (1, -1))], 'merge ' + kind))
    return states


def history(draw, work):
    names = [(mark, key) for mark in ('', OWN) for key in SAYS]
    states, reached, lines = states_of(draw, names), [], []
    commits = commits_made(work, [commit_text(step, files, parents) for step, (_, _, files, parents, _) in
                                  enumerate(states)])
    for commit, (then, _, _, parents, kind) in zip(commits, states):
        first, before = {}, [name for name in names if any(name in states[one][1] for one in parents)]
        for name in names:
            first[name] = min((states[one][0][name] or 0 for one in parents if name in states[one][1]), default=0)
        up = [name for name in names if (then[name] or 0) > first[name] and parents]
        reached += ['raised by a %s' % kind if name in before else 'raised, with no tool before' for name in up]
        reached += ['raised by 1' for name in up if name in before and then[name] == first[name] + 1]
        reached += ['raised from no key' for name in up if name in before and not first[name]]
        lines = ['%s: %s[test] %s goes from %d to %d, and it may only fall' % (
            commit, name[0] and OWN + ': ', name[1], first[name], then[name]) for name in up if name in before
                 ] + lines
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
    return digests.gave(out.getvalue().splitlines())


def keys_refused(shared, cases):
    for case in cases:
        rows = case.get('rows', [])
        for what, item in [('case', case), ('claims', case['claims'])] + [('row', row) for row in rows] \
                + [('claim of a row', row['claims']) for row in rows]:
            verdict, said = rules.stopped(shared.known, item, what, 'x')
            if verdict != 'gives':
                yield said


# The digests of no bytes. FNV-1a gives its start value.
NOTHING = {'SHA-256': hashlib.sha256(b'').hexdigest()[:16], 'MD5': hashlib.md5(b'').hexdigest(),
           'FNV-1a of 64 bits': 'cbf29ce484222325', 'FNV-1a of 32 bits': '811c9dc5'}


def answer_of(draw, seeds, reach):
    lines, good = [], True
    for _ in range(rules.pick(draw, (0, 1, 1, 1, 2))):
        shape = rules.pick(draw, ('digests', 'digests', 'digests', 'one', 'words', 'short', 'mixed', 'fewer',
                                  'zero', 'nothing'))
        line = ['%08x' % (next(draw) % 3 + 0xabcde) for _ in range(seeds - (shape == 'fewer'))]
        line = {'one': [], 'words': ['%d' % seeds, 'seeds'], 'short': ['aa', 'bb'] * seeds, 'mixed': ['seedless']}.get(
            shape, []) + line * (shape not in ('words', 'short'))
        kind = rules.pick(draw, sorted(NOTHING))
        line = {'zero': ['0' * 16], 'nothing': [NOTHING[kind]]}.get(shape, line[:1]) + line[1:]
        line = line[:seeds] if shape == 'mixed' else line[:1] * seeds if shape == 'one' else line
        good = good and shape in ('digests', 'one', 'fewer') and len(set(line)) > 1
        lines.append((line, shape))
        shown = {'zero': ['a digest of zero'], 'nothing': ['a digest of nothing of ' + kind]}.get(shape, [])
        rules.counted(reach, shown * (len(set(line)) > 1))
    held = next(draw) % 4 > 0
    kinds = {shape for _, shape in lines}
    return '\n'.join(['ok' if held else 'no'] + ['inputs: ' + ' '.join(line) for line, _ in lines]), held, \
        (bool(lines) and good, bool(lines) and good and 'fewer' not in kinds)


def grades(test, draw, work, reach):
    for _ in range(48):
        seeds = 2 + next(draw) % 3
        answers = [answer_of(draw, seeds, reach) for _ in range(4)]
        claims = [dict({'line': ['ok']}, **{'inputs': True} if next(draw) % 2 else {}) for _ in answers]
        table = {'status': 0, 'inputs': True} if next(draw) % 3 == 0 else {'status': 0}
        flipped = rules.pick(draw, (False, frozenset([0, 2])))
        said = ''.join('row %d:\n%s\nrow %d done\n\n' % (at, text, at) for at, (text, *_) in enumerate(answers, 1))
        mine = {test.WROTE: [], test.MEANT: {}, test.CRASHES: False, test.RAN: ['p']}
        counted = next(draw) % 2
        if counted:
            mine['seeds'] = rules.written(work, {'seeds%d' % seeds: '%s\n' % '\n'.join('123456789'[:seeds])}) / (
                'seeds%d' % seeds)
        got = test.answered({'test': {'timeout': 1}}, 'g', flipped, ([(0, said)], [table], mine),
                            [{'claims': claim, 'name': 'r'} for claim in claims], list(range(4)))[0]
        want = [grade(held, differ[counted], 'inputs' in claim or 'inputs' in table, bool(flipped) and at in flipped)
                for at, ((_, held, differ), claim) in enumerate(zip(answers, claims))]
        for (text, held, differ), claim in zip(answers, claims):
            got.append(test.judged({'test': {'timeout': 1}}, 'g', bool(flipped),
                                   ([(0, text)], [claim], dict(mine, **{test.MEANT: []})))[:2])
            want.append(grade(held, differ[counted], 'inputs' in claim, bool(flipped)))
        if got != want:
            yield 'the answers %r with %s and %s give %s, not %s' % (said, claims, table, got, want)


def helped(test, draw):
    key = rules.pick(draw, ('line', 'has', 'inputs'))
    helper = {'run': ['h'], 'claims': {key: ['a'], 'inputs': True}} if next(draw) % 2 else {'run': ['h'], 'claims': {'line': ['a']}}
    whole = {'name': 'c', 'run': ['p'], 'claims': {'status': 0}, 'false': {'run': ['q']}}
    for where in (whole, whole['false']):
        where['helper'] = helper
        verdict, said = rules.stopped(test.case_checked, whole, 'x', {})
        del where['helper']
        want = ('stops', 'x: a claim of a helper has no key inputs') if 'inputs' in helper['claims'] else ('gives', None)
        if (verdict, said) != want:
            yield 'the claims %s of a helper: %s %s, not %s' % (helper['claims'], verdict, said, want)


def grade(held, differ, asked, flipped):
    if flipped:
        return not held, 'still as written' if held else 'fails, as it must'
    if held and asked and not differ:
        return False, 'differs: its line inputs: must give a digest of the inputs of each seed, and 2 must differ'
    return held, 'as written' if held else 'differs'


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


def run_mode(tool, shared, check, test, mode, made, work):
    reach, failed = {}, 0
    for seed, projects, past in made:
        digests.at(seed)
        found = [line for item in projects if mode not in HISTORY for line in judged(tool, shared, item, [])]
        if mode in HISTORY + ('kept',):
            found += judged(tool, shared, past, ['--commits', 'dev'])
            found += no_git(tool, past)
        found += [*spans(check, rules.drawn(seed)), *grades(test, rules.drawn(seed), work, reach)]
        found += [line for turn in range(6) for line in helped(test, rules.drawn(seed + turn))]
        for line in found[:3]:
            print('seed %d: %s' % (seed, line))
        failed += bool(found)
        for item in projects + [past]:
            rules.counted(reach, item[3])
    print(digests.by_seed([one[0] for one in made], [(seed, item[1:]) for seed, projects, past in made
                                                    for item in projects + [past]]))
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
            tools = [__import__(name) for name in ('reasons', 'shared', 'check', 'test')]
            with contextlib.redirect_stdout(out):
                run_mode(*tools, mode, made, work)
            told[mode] = out.getvalue()
        print('%srow %d done' % (told[mode], number), flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
