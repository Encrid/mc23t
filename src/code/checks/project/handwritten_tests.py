# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""handwritten_tests counts the rows of the tests that a person wrote by hand and
that give no reason for it.

A rule finds inputs that nobody thought of. A written row finds only its own.

number_faults  The number can only become smaller. A row more is a fault, and
               so is a number that was not made smaller.
raised         Compares each commit with the ones before it. So a branch cannot
               raise the number and then lower it again.
fixed_count    test --seeds adds seeds. A claim with the count of the seeds is
               false in such a run.
"""
import collections
import functools
import re
import shutil
import subprocess
import tomllib

from core.arguments import arguments
from core.files import files, own_places
from core.report import report
from core.settings import config_of

KINDS = ('message', 'format', 'wire', 'code', 'whole')
RULE, SEEDED, BARE = ('rule',), ('seeded',), ('whole',)
SHOWN = 5
FLAG = re.compile(r'(?:^|\s)--seeds ([1-9][0-9]*)(?=\s|$)')
STEPS = ('order', 'output')
SHOWS = ('line', 'has', 'matches', 'order')
COUNTED = re.compile(r'\b[1-9][0-9]* seeds\b')
TOOL = 'src/code/checks/project/handwritten_tests.py'
TOOLS = (TOOL, 'checks/project/handwritten_tests.py', 'checks/project/reasons.py', '.toolchain/tools/reasons.py')
PLACES = ('.toolchain/project.toml', '.toolchain/config', '.toolchain/tests/settings.toml')
LEFT = {'no_reason': (None, 'are written by hand with no reason', 'make the new rows rules',
                      'is written by hand with no reason: make it a rule, or state its kind: ' + ', '.join(KINDS)),
        'no_inputs': (SEEDED, 'are rules that do not claim their inputs', 'claim the inputs of the new rows',
                      'is a rule that does not claim its inputs: write inputs = true in its claims')}


def names_seeds(given, claims):
    flag = FLAG.search(given)
    count = flag and re.compile(r'(?<![0-9])%s(?![0-9])' % flag.group(1))
    return bool(flag) and any(re.search(r'\bseeds?\b', text) and count.search(text)
                              for claim in claims for text in claim.get('line', []) + claim.get('matches', []))


def reason_of(case, row, rows):
    kind, text = (row.get(key, case.get(key)) for key in ('kind', 'catches'))
    if kind not in (None, *KINDS):
        return kind
    mine = [case.get('claims', {}), row.get('claims', {})]
    shown = any(claim.get('inputs') is True for claim in mine)
    if 'sweep' in case and shown and not any(key in claim for claim in mine for key in STEPS):
        return RULE
    given = ' '.join([*case['run'], row.get('in', '')])
    twins = [one.get('claims', {}) for one in rows if one.get('in') == row.get('in')]
    if 'seeds' in case or names_seeds(given, mine + twins):
        return RULE if shown else SEEDED
    return BARE if kind == 'whole' and not (isinstance(text, str) and text.strip()) else kind


def fixed_count(case, row):
    lines = [text for one in (case, row) for key in SHOWS for text in one.get('claims', {}).get(key, [])]
    return 'seeds' in case and any(map(COUNTED.search, lines))


def largest(rows):
    count = collections.Counter(path for path, _, _ in rows)
    first = sorted(count.items(), key=lambda one: (-one[1], one[0]))[:SHOWN]
    return ', '.join('%s %d' % one for one in first)


def number_faults(rows, key, stated):
    _, many, more, one = LEFT[key]
    if stated is None:
        return ['%s: the row %s %s' % (path, name, one) for path, name, _ in rows]
    if type(stated) is not int or stated < 1:
        return ['[test] %s is %s, and it is a whole number of 1 or more: at 0, remove the key' % (key, stated)]
    if len(rows) == stated:
        return []
    step = more if len(rows) > stated else 'write %d' % len(rows) if rows else 'remove the key'
    return ['%d rows %s, and [test] %s states %d: %s' % (len(rows), many, key, stated, step)
            + ('. The largest files: %s' % largest(rows) if rows else '')]


def row_faults(found, stated):
    faults = ['%s: the row %s states the kind %s, and a kind is %s' % (path, name, kind, ', '.join(KINDS))
              for path, name, kind in found if kind not in (None, RULE, SEEDED, BARE, *KINDS)]
    faults += ['%s: the row %s has the kind whole and no catches: state the fault that it catches and no rule of a '
               'part can see' % (path, name) for path, name, kind in found if kind is BARE]
    for key, (left, *_) in LEFT.items():
        faults += number_faults([row for row in found if row[2] is left], key, stated.get(key))
    return faults


def run_git(root, *words, given=None):
    return subprocess.run(['git', '-C', str(root), *words], capture_output=True, input=given).stdout


@functools.cache
def stated_in(text):
    try:
        table = tomllib.loads(text).get('test', {})
    except ValueError:
        return None
    return {key: table[key] for key in LEFT if isinstance(table, dict) and type(table.get(key)) is int}


def texts_at(root, commits):
    found = run_git(root, 'grep', '-z', '-l', '-E', '|'.join(LEFT), *commits, '--', *TOOLS, *PLACES).decode()
    names = found.split('\0')[:-1]
    said, texts = run_git(root, 'cat-file', '--batch', given=''.join(name + '\n' for name in names).encode()), {}
    for name in names:
        head, _, said = said.partition(b'\n')
        size = int(head.split()[-1])
        commit, _, path = name.partition(':')
        texts.setdefault(commit, {})[path] = said[:size].decode('utf-8', 'replace').replace('\r\n', '\n')
        said = said[size + 1:]
    return texts


def numbers_in(texts):
    tool, numbers = next((texts[path] for path in TOOLS if path in texts), ''), collections.Counter()
    for path in sorted(set(texts) - set(TOOLS)):
        stated = stated_in(texts[path])
        if stated is None:
            return None
        numbers.update(stated)
    return {key: numbers[key] for key in LEFT if key in tool}


def smallest(starts):
    return {name: min(start[name] for start in starts if name in start) for name in set().union(*starts)}


def numbers_of(texts, parents, commit):
    numbers = numbers_in(texts.get(commit, {}))
    if numbers is None:
        return smallest([numbers_of(texts, parents, one) for one in parents.get(commit, ())])
    return numbers


def raised(root, span):
    if not shutil.which('git'):
        return []
    asked = (['--full-history', span, '--', *PLACES], ['--merges', span])
    wanted = set().union(*(run_git(root, 'log', '--format=%h', *words).decode().split() for words in asked))
    lines = [line.split() for line in run_git(root, 'log', '--format=%h %p', span).decode().splitlines()]
    lines = [line for line in lines if line[0] in wanted and len(line) > 1]
    texts, faults = texts_at(root, sorted(set().union(*lines))) if lines else {}, []
    parents = {commit: more for commit, *more in lines}
    for commit in parents:
        before = smallest([numbers_of(texts, parents, one) for one in parents[commit]])
        after = numbers_of(texts, parents, commit)
        faults += ['%s: [test] %s goes from %d to %d, and it may only fall' % (commit, name, before[name], number)
                   for name, number in after.items() if number > before.get(name, number)]
    return faults


def main():
    args = arguments('--commits')
    own_places(args.root, [TOOL])
    stated = config_of(args.root).get('test', {})
    rows = [(path, case, row) for path in files(args.root, [stated.get('cases', 'tests/cases') + '/**/*.toml'])
            for case in tomllib.loads((args.root / path).read_text(encoding='utf-8')).get('case', [])
            for row in case.get('rows', [case])]
    faults = ['%s: the row %s claims the number of its seeds, so --seeds cannot add seeds: write the number '
              'as [0-9]+ in matches' % (path, row['name']) for path, case, row in rows if fixed_count(case, row)]
    faults += row_faults([(path, row['name'], reason_of(case, row, case.get('rows', [case]))) for path, case, row
                          in rows], stated)
    report(faults + (raised(args.root, args.commits) if args.commits else []), len(rows), 'rows')
