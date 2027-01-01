# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shared_runs: the shares of a run have each case together exactly 1 time.

The rule draws groups of cases with a drawn number of faults. It runs them all in
1 run and then in shares, and compares the lines of the results. It does the same
with the false variants.

TIME    The lines that no 2 runs have in the same way.
LONG    The groups with the most faults, 1 for each share. They must not meet in
        1 share. By their names alone, 2 of them would.
theirs  1 group is only for the other system. It has a place in a share too, since
        each machine makes the same list.
WRONG   Words that name no share.
BESIDE  Words that no share takes. A measure of 1 share would name each branch of
        the others as not run.
OWN     The matrix of the tools themselves. For each target, its rows must have
        each group of their own cases 1 time.
"""
import re
import subprocess
import sys

from projects.claims import claim, need_refusal
from projects.small_projects import HERE, draw_project
from projects.toml_text import toml_text

EACH, WHOLE = 'each case runs in exactly 1 share', 'a group has its false variants in its own share'
LONG, REFUSED = 'the groups with the most faults are in different shares', 'a word that names no share is refused'
OWN, SAME = 'the matrix of the tools has each group 1 time', 'a run in shares has the results of the whole run'
BOTH = 'a share takes no word that chooses cases or measures them'
CLAIMS = EACH, WHOLE, LONG, REFUSED, OWN, SAME, BOTH
CASES, SHARES = 'testing/cases.py', 'core/shares.py'
FAULTS = {
    '2 shares begin with the same group': (SHARES, '[at - 1::count]', '[max(at - 2, 0)::count]', EACH),
    'the false variants divide other groups': (
        'testing/test.py', 'groups_shared(config, values, args.share)',
        "groups_shared(config, values, '%d/%s' % (int(args.share[0]) % int(args.share[2:]) + 1, args.share[2:])\n"
        '                                  if args.broken else args.share)', WHOLE),
    'the order takes no notice of the faults': (SHARES, '(-faults_in(every[group]), group)', 'group', LONG),
    'a share past the last one runs all groups': (
        SHARES, 'if at <= count else []', 'if at <= count else things', REFUSED),
    'a share can measure the branches': (
        'testing/test.py', 'or args.k or args.branches or args.leaks)', 'or args.k or args.leaks)', BOTH),
    'the matrix has a share 2 times': (
        '../../.github/workflows/toolchain.yml', 'share: 4\n            of: 4\n', 'share: 3\n            of: 4\n', OWN),
    'a share leaves its last case out': (
        CASES, 'groups = [(group, cases) for group, cases in groups if group in args.group]',
        'groups = [(group, cases[:-1] or cases) for group, cases in groups if group in args.group]', SAME)}
WRONG = '0/2', '3/2', '1/0', '2', 'one', '1/2/3', '-1/2'
BESIDE = ('--branches',), ('--leaks',), ('--part', 'core'), ('-k', 'a')
LISTS = '''import sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from core.settings import config_of
from core.shares import shared_groups
root = Path(sys.argv[2])
config = config_of(root, True)
for target, share in zip(sys.argv[3::2], sys.argv[4::2]):
    print(target, *shared_groups(root, config, share))
'''
ROW = re.compile(r'(?m)^ +- target: (\S+)\n +share: (\d+)\n +of: (\d+)$')
TIME = re.compile(r'(?m)^(?:the build took|.*: its cases took) .*\n')


def drawn_group(draw, count):
    cases = []
    for _ in range(2 if count > 2 else 1 + draw.below(2)):
        name, word = draw.word(), draw.word()
        cases.append({'name': name, 'run': ['{python}', '-c', "print('%s')" % word], 'claims': {'line': [word]},
                      'process': 'command', 'false': [
                          {'name': 'f%d' % at, 'run': ['{python}', '-c', "print('%d')" % at], 'breaks': 'line'}
                          for at in range(count)]})
    return cases


def groups_in(said, groups):
    return {line.partition(': ')[0] for line in said.lines() if line.partition(': ')[0] in groups}


def own_groups(world):
    flow = (world.tools.home / '.github' / 'workflows' / 'toolchain.yml').read_text(encoding='utf-8')
    words = [word for target, share, of in ROW.findall(flow) for word in (target, '%s/%s' % (share, of))]
    done = subprocess.run([sys.executable, '-c', LISTS, str(world.tools.home / 'src' / 'code'), str(HERE), *words],
                          capture_output=True, encoding='utf-8')
    wanted = sorted(path.relative_to(HERE / 'tests' / 'cases').with_suffix('').as_posix()
                    for path in (HERE / 'tests' / 'cases').glob('*/*.toml'))
    found = {}
    for line in done.stdout.splitlines():
        target, *names = line.split()
        found.setdefault(target, []).extend(names)
    wrong = {target: sorted({*wanted} ^ {*names}) or 'a group 2 times' for target, names in found.items()
             if sorted(names) != wanted}
    claim(len(found) == 4 and not wrong, '%s: %s of %d groups, for %s: %s' % (
        OWN, wrong, len(wanted), sorted(found), done.stderr[-2000:]))


def results(said):
    return sorted(TIME.sub('', said.text).partition(' slowest cases:\n')[0].splitlines()[:-1])


def holds(draw, world):
    if world.aimed in ('', OWN):
        own_groups(world)
    if world.aimed == OWN:
        return ''
    count = 2 + draw.below(2)
    names = [draw.word() for _ in range(count + 3 + draw.below(4))]
    order = sorted([*names, 'main'])
    near = draw.pick([pair for pair in zip(order, order[count:]) if 'main' not in pair])
    long = [*near, *(name for name in names if name not in near)][:count]
    texts = {name: drawn_group(draw, 5 if name in long else 1 + draw.below(2)) for name in names}
    theirs = draw.pick([name for name in names if name not in long])
    for case in texts[theirs]:
        case['systems'] = ['posix' if sys.platform == 'win32' else 'windows']
    root = world.folder('project', draw_project(draw.inner('project'), languages=('python',)).changed(more=tuple(
        ('tests/cases/%s.toml' % name, toml_text({'case': cases})) for name, cases in texts.items())))
    shares, seen = ['%d/%d' % (at + 1, count) for at in range(count)], {}
    for words in ((), ('--break',)):
        whole = world.good(root, 'test', *words)
        parts = [world.good(root, 'test', *words, '--share', share) for share in shares]
        seen[words] = [groups_in(said, names) for said in parts]
        every = sorted(name for part in seen[words] for name in part)
        claim(every == sorted({*names} - {theirs}), '%s: %s: %s' % (EACH, words, every))
        together, wanted = sorted(one for said in parts for one in results(said)), results(whole)
        claim(wanted and together == wanted, '%s: %s: %s, not %s' % (SAME, words, together, wanted))
    claim(seen[()] == seen[('--break',)], '%s: %s' % (WHOLE, seen))
    met = [part & {*long} for part in seen[()]]
    claim(all(len(one) == 1 for one in met), '%s: %s' % (LONG, met))
    for word in draw.order(WRONG):
        need_refusal(world.run(root, 'test', '--share=' + word), REFUSED, '--share %s has no case' % word)
    for words in BESIDE + (('--group', names[0]),):
        need_refusal(world.run(root, 'test', '--share', shares[0], *words), BOTH, 'it takes no --group')
    return repr((names, long, theirs, count))
