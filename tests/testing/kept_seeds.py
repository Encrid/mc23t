# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""kept_seeds: a seed that failed is named, fails again when it runs alone, is
kept, and runs first until it passes.

The rule makes a project whose case has seeds. Its program writes each list of
seeds that it gets, and fails for some of them. So the rule knows which seeds
must fail, also those that `test --seeds` adds.

PROGRAM  Fails for each seed with a drawn rest, until good.txt is there. It gives
         an answer to each row of a table.
CASES    A case with no rows, and a table. The first run gives each copy of both
         a failed seed of its own.
APART    A seed can fail only with --debug. So a run without it cannot say that
         the seed passes, and the other way round.
last_run The seeds of the last run, in their order. 2 copies share them, so each
         one has every second seed. Each copy writes a file of its own: 2 programs
         that write into 1 file can lose a line.
"""
import re

from projects.claims import claim
from projects.small_projects import draw_project
from projects.toml_text import toml_text

FIRST, AGAIN, GONE = 'a failed seed runs first', 'each failed seed runs again', 'a seed that passed runs no more'
NAMED = 'a red run names its failed seeds'
APART, NOTHING = 'a run with --debug removes no seed that failed without it', 'a claim that holds nothing is refused'
CLAIMS = (FIRST, AGAIN, GONE, NAMED, APART, NOTHING, 'a run has the stated seeds and so many more',
          'a run that passes shows each new seed')
FAULTS = {
    'a seed that failed does not run first': (
        'testing/case_seeds.py', "failed_before(values, group, case) + case['seeds'] +",
        "case['seeds'] + failed_before(values, group, case) +", FIRST),
    'only the seeds of the last run are kept': (
        'testing/case_seeds.py', "dict.fromkeys(failed_before(values, group, case) + failed)",
        'dict.fromkeys(failed[:1])',
        AGAIN),
    'a red table names the seeds of 1 copy': (
        'testing/table_runs.py', 'said_by_all([ends for ends, *_ in failed or runs])', '(failed or runs)[0][0]', NAMED),
    'a red case names the seeds of 1 copy': (
        'testing/test_runner.py', 'said_by_all([ends for _, _, ends in bad])', 'bad[0][2]', NAMED),
    'each kind of run has the same failed seeds': (
        'testing/case_seeds.py', "Path(values['dist']).name", "'all'", APART),
    'a claim can hold nothing': (
        'core/stated_claims.py', '        if value is False or value == [] or value == {}:', '        if False:', NOTHING),
    'a seed that passes stays': (
        'testing/case_seeds.py', '    cleared(failed_file(values, group, case))\n', '', GONE)}
PROGRAM = '''"""seeds fails for some seeds."""
import hashlib
import sys
import time
from pathlib import Path

given = Path(sys.argv[1]).read_text(encoding='utf-8').split()
log = Path(sys.argv[2])
log.mkdir(parents=True, exist_ok=True)
log.joinpath('%%d.%%s' %% (time.time_ns(), Path(sys.argv[1]).name)).write_text(' '.join(given), encoding='utf-8')
failed = [seed for seed in given if int(seed) %% %d == %d and not log.with_name('good.txt').is_file()]
rows = [] if sys.stdin.isatty() else sys.stdin.read().splitlines()
if rows:
    print('row 1:\\n' + rows[0])
for seed in failed:
    print('seed %%s: it has the wrong rest' %% seed)
print('inputs: ' + ' '.join(hashlib.sha256(seed.encode()).hexdigest()[:16] for seed in given))
if rows:
    print('row 1 done')
sys.exit(bool(failed) or len(sys.argv) > 3)
'''
PLACE, CASES = 'tests/seeds.py', ('the seeds hold', 'the seeds hold in a table')
MOST, COPIES = 40, 2


def last_run(root, name):
    last = sorted((root / 'build' / 'log' / name).iterdir(), key=lambda path: int(path.name.partition('.')[0]))
    shares = [list(map(int, path.read_text(encoding='utf-8').split()))
              for path in sorted(last[-COPIES:], key=lambda path: path.name.partition('.')[2])]
    return [share[at] for at in range(len(shares[0])) for share in shares if at < len(share)]


def named(said, name, seeds, what):
    line = next((line for line in said.lines() if line.startswith(name + ': ')), '')
    told = 'the seeds that fail are %s' % ', '.join(map(str, seeds))
    claim(said.status and re.search(re.escape(told) + r'\b(?!, )', line),
          '%s: not %s of %s, the seeds %s: %s' % (NAMED, what, name, seeds, said.text[-2000:]))


def case_of(name, seeds):
    run = ['{python}', '{root}/' + PLACE, '{seeds}', '{build}/log/%s' % name]
    if name == CASES[0]:
        return {'name': name, 'run': run, 'seeds': seeds, 'claims': {'status': 0, 'inputs': True},
                'false': {'run': [*run, 'false'], 'breaks': 'status'}}
    return {'name': name, 'run': run, 'seeds': seeds, 'claims': {'status': 0}, 'rows': [
        {'name': name, 'in': 'good', 'claims': {'line': ['good'], 'inputs': True},
         'false': {'in': 'bad', 'breaks': 'line'}}]}


def empty_claims(draw, world, root):
    path = root / 'tests' / 'cases' / 'seeds.toml'
    for claims in ({'line': []}, {'inputs': False}, {'status': 0, 'order': []}, {'status': 0, 'files': {}}):
        case = {**case_of(CASES[0], [1]), 'name': draw.word(), 'claims': claims}
        path.write_text(toml_text({'case': [case]}), encoding='utf-8')
        said = world.run(root, 'case_files')
        claim(said.status == 1 and case['name'] in said.text and 'claims nothing' in said.text, '%s: %s: %d: %s' % (
            NOTHING, claims, said.status, said.text[-900:]))


def holds(draw, world):
    parts = 2 + draw.below(2)
    rest, numbers = draw.below(parts), draw.order(range(1, 60))
    good = [one for one in numbers if one % parts != rest]
    bad = [one for one in numbers if one % parts == rest]
    stated = [good[0], *draw.pick(((bad[0], bad[1], good[1]), (good[1], bad[0], bad[1])))]
    root = world.folder('project', draw_project(draw.inner('project')).changed(more=(
        ('tests/cases/seeds.toml', toml_text({'case': [case_of(name, stated) for name in CASES]})),
        (PLACE, PROGRAM % (parts, rest)))))
    words, count = ('test', '--group', 'seeds'), MOST + draw.below(MOST)
    said, failed = world.run(root, *words, '--seeds', str(count)), {}
    for name in CASES:
        first = last_run(root, name)
        failed[name] = [seed for seed in first if seed % parts == rest]
        claim(len(first) == len(stated) + count and first[:len(stated)] == stated,
              'a run has the stated seeds and so many more: %s' % first)
        named(said, name, failed[name], 'the first run')
    for how in draw.order(((), ('-k', CASES[0]))):
        again = world.run(root, *words, *how)
        for name, seeds in failed.items():
            last = last_run(root, name)
            claim(set(seeds) <= set(last), '%s: %s, and not %s' % (AGAIN, last, seeds))
            claim(last[:len(seeds)] == seeds, '%s: %s, and not %s' % (FIRST, last, seeds))
            named(again, name, seeds, 'a run after it')
    (root / 'build' / 'log' / 'good.txt').write_text('good', encoding='utf-8')
    world.good(root, *words, '--debug')
    for name in CASES:
        claim(last_run(root, name) == stated, '%s: --debug ran %s' % (APART, last_run(root, name)))
    said = world.good(root, *words)
    for name, seeds in failed.items():
        claim(last_run(root, name) != stated, '%s: the next run has %s' % (APART, last_run(root, name)))
        new = [seed for seed in seeds if seed not in stated]
        shown = next((line for line in said.lines() if 'the case %s: seeds = ' % name in line), '')
        claim(last_run(root, name)[:len(seeds)] == seeds, '%s: not in the run that passes' % FIRST)
        claim(all(re.search(r'\b%d\b' % seed, shown) for seed in new),
              'a run that passes shows each new seed: not %s: %s' % (new, said.text[-1000:]))
    world.good(root, *words)
    for name in CASES:
        claim(last_run(root, name) == stated, '%s: %s' % (GONE, last_run(root, name)))
    empty_claims(draw.inner('empty'), world, root)
    return repr((parts, rest, stated))
