# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shared_runs: the shares of a run have each case together exactly 1 time.

The rule draws groups of cases with a drawn cost. It runs them all in 1 run and
then in shares, and compares the lines of the results. It does the same with the
false variants.

TIME    The lines that no 2 runs have in the same way: the times, and the sums of
        a group, whose cases can be in 2 shares.
EVEN    The share with the most work gets its last case when it has the least. So
        it is never more than that case ahead of any other share.
theirs  1 case is only for the other system. It has a place in a share too, since
        each machine makes the same list. It costs little, so no share has it
        alone.
FAR     The cases do nothing, so each takes about the same time. The cost of 1
        group says much more. TELLS then gives drawn times to the same function,
        for a slow and a fast machine.
NONE    1 case for the other system has the highest cost, so share 1 has no
        other one. To be good, a run must test something.
THERE   The same case reads the files of each target. So this machine runs it for
        the targets of the other system, from its share and from its group.
theirs_read
        2 cases read the files of each other target too. 1 of them is for the
        other system, so this machine runs it only for the targets there.
WRONG   Words that name no share.
BESIDE  Words that no share takes. A measure of 1 share would name each branch of
        the others as not run.
OWN     The matrix of the tools themselves. For each target, its rows must have
        each of their own cases 1 time, and each cost is there.
"""
import re
import sys
import tomllib

from projects.claims import claim, need_refusal
from projects.small_projects import HERE, draw_project, files_of
from projects.toml_text import toml_text

EACH, WHOLE = 'each case runs in exactly 1 share', 'a case has its false variants in its own share'
EVEN, REFUSED = 'no share gets a case while another one has less work', 'a word that names no share is refused'
OWN, SAME = 'the matrix of the tools has each case 1 time', 'a run in shares has the results of the whole run'
BOTH = 'a share takes no word that chooses cases or measures them'
STATED, FAR = 'a case with no cost is refused', 'a cost that is far from the time is told, and the run is good'
NONE = 'a share with no case for this machine is a fault'
THERE = 'a case that reads the files of another system runs, also if its run has no other case'
CLAIMS = EACH, WHOLE, EVEN, REFUSED, OWN, SAME, BOTH, STATED, FAR, NONE, THERE
CASES, SHARES = 'testing/cases.py', 'core/shares.py'
RUNS = 'testing/test.py'
CHOSEN = "[case for case in cases if (group, case['at']) in args.shared]"
FAULTS = {
    '2 shares have the same cases': (SHARES, '(least == mine - 1)', '(least == max(mine - 2, 0))', EACH),
    'a share leaves 1 case out': (CASES, 'for group, at, _ in cases}', 'for group, at, _ in cases[1:]}', EACH),
    'each share reads the files of the other targets': (
        'testing/other_targets.py', '    if args.shared is not None:\n', '    if False:\n', EACH),
    'a case for another system is in no share': (
        CASES, 'for group, at, _ in cases}', "for group, at, case in cases if 'systems' not in case}", EACH),
    'the false variants divide other cases': (
        RUNS, 'cases_shared(config, values, args.share)',
        "cases_shared(config, values, '%d/%s' % (int(args.share[0]) % int(args.share[2:]) + 1, args.share[2:])\n"
        '                               if args.broken else args.share)', WHOLE),
    'the case with the lowest cost comes first': (SHARES, "(-sum(one[2]['cost']), ", "(sum(one[2]['cost']), ", EVEN),
    'the work of a share is only the good form': (
        SHARES, "work[least] += sum(case['cost'])", "work[least] += case['cost'][0]", EVEN),
    'a share past the last one runs all cases': (
        SHARES, 'return found or die(', 'return found or every or die(', REFUSED),
    'a share can measure the branches': (
        RUNS, 'or args.k or args.branches or args.leaks)', 'or args.k or args.leaks)', BOTH),
    'the matrix has a share 2 times': (
        '../../.github/workflows/toolchain.yml', 'share: 5\n            of: 5\n', 'share: 4\n            of: 5\n', OWN),
    'a share runs 1 fault of each case': (
        CASES, CHOSEN, "[*{case['at']: case for case in cases if (group, case['at']) in args.shared}.values()]", SAME),
    'a case with no cost is one of a project with no costs': (
        'testing/case_files.py', "case.get('cost', ())) != 2:", "case.get('cost', (1, 1))) != 2:", STATED),
    'a share guesses a cost': (
        SHARES, "        if 'cost' not in case:\n", "        case.setdefault('cost', [1, 1])\n        if False:\n",
        STATED),
    'a share with no case runs all of them': (RUNS, '        if not args.group:\n', '        if False:\n', NONE),
    'a share with no case is good': (RUNS, '    if args.share:\n', '    if False:\n', NONE),
    'a share with no case for this machine reads no files': (
        RUNS, 'if args.built or args.branches or args.leaks else read_elsewhere',
        'if args.built or not args.group else read_elsewhere', THERE),
    'a group with no case for this machine is not one of the run': (
        'testing/other_targets.py', 'if args.named and group not in args.named or',
        'if args.named and group not in (args.group or ()) or', THERE),
    'no run tells of a cost': (RUNS, 'costs=bool(args.shared)', 'costs=False', FAR),
    'the speed of the machine counts as a fault of the cost': (
        SHARES, 'statistics.median(speeds.values()) if speeds else 0', '1', FAR),
    'a group that is too fast is not far off': (SHARES, 'if group in speeds and not middle / 2 <= speeds[group] <=',
                                                'if group in speeds and not speeds[group] <=', FAR)}
WRONG = '0/2', '3/2', '1/0', '2', 'one', '1/2/3', '-1/2', '400/900'
BESIDE = ('--branches',), ('--leaks',), ('--part', 'core'), ('-k', 'a')
LISTS = '''import sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from core.settings import config_of
from core.shares import cases_of_share
root, whole = Path(sys.argv[2]), sys.argv[3] == 'whole'
config = config_of(root, whole)
for target, share in zip(sys.argv[4::2], sys.argv[5::2]):
    for group, at, case in cases_of_share(root, config, share):
        print(target, share, group, at, *case['cost'])
'''
TELLS = '''import sys
sys.path.insert(0, sys.argv[1])
from core.shares import costs_told
costs_told([(name, int(cost), float(spent)) for name, cost, spent in zip(*[iter(sys.argv[2:])] * 3)])
'''
MAIN, SAYS = 'main', 'the time is far from the stated cost: '
ROW = re.compile(r'(?m)^ +- target: (\S+)\n +share: (\d+)\n +of: (\d+)$')
TIME = re.compile(r'(?m)^(?:the build took|.*: its cases took|\S+: \d+ (?:cases|claims made false):) .*\n')


def drawn_group(draw, count):
    cases = []
    for _ in range(count):
        word = draw.word()
        cases.append({'name': draw.word(), 'run': ['{python}', '-c', "print('%s')" % word], 'claims': {'line': [word]},
                      'process': 'command', 'cost': draw.order([10 + draw.below(9), 100 + draw.below(90)]), 'false': [
                          {'name': 'f%d' % at, 'run': ['{python}', '-c', "print('%d')" % at], 'breaks': 'line'}
                          for at in range(2 + draw.below(2))]})
    return cases


def cases_in(said, names):
    found = {re.split(r', |: ', line)[0] for line in said.lines()}
    return found & {*names}


def listed(world, root, whole, words):
    done = world.tools.stand(LISTS, world.tools.home / 'src' / 'code', root, whole, *words)
    found = {}
    for line in done.stdout.splitlines():
        target, share, group, at, good, false = line.split()
        found.setdefault(target, {}).setdefault(share, []).append(((group, int(at)), int(good) + int(false)))
    return found, done.stderr[-2000:]


def own_cases(world):
    flow = (world.tools.home / '.github' / 'workflows' / 'toolchain.yml').read_text(encoding='utf-8')
    found, said = listed(world, HERE, 'whole', [
        word for target, share, of in ROW.findall(flow) for word in (target, '%s/%s' % (share, of))])
    folder = HERE / 'tests' / 'cases'
    wanted = sorted((path.relative_to(folder).with_suffix('').as_posix(), at) for path in folder.glob('*/*.toml')
                    for at, _ in enumerate(tomllib.loads(path.read_text(encoding='utf-8'))['case']))
    wrong = {}
    for target, shares in found.items():
        names = sorted(name for cases in shares.values() for name, _ in cases)
        if names != wanted:
            wrong[target] = sorted({*wanted} ^ {*names}) or 'a case 2 times'
    claim(len(found) == 4 and not wrong, '%s: %s of %d cases, for %s: %s' % (
        OWN, wrong, len(wanted), sorted(found), said))


def even_shares(world, root, shares):
    found, said = listed(world, root, 'part', [word for share in shares for word in ('one', share)])
    work = {share: [cost for _, cost in cases] for share, cases in found.get('one', {}).items()}
    claim(len(work) == len(shares) and all(sum(mine) - min(mine) <= sum(other) for mine in work.values()
                                           for other in work.values()), '%s: %s: %s' % (EVEN, work, said))


def results(said):
    return sorted(TIME.sub('', said.text).partition(' slowest cases:\n')[0].splitlines()[:-1])


def far_costs(draw, world, project, texts):
    long = draw.pick([name for name, cases in sorted(texts.items()) if not any('systems' in case for case in cases)])
    root = world.folder('far', with_cases(project, {
        name: [{**case, 'cost': [9000 if name == long else 20] * 2} for case in cases]
        for name, cases in texts.items()}))
    said = world.good(root, 'test', '--share', '1/1')
    lines = [line for line in said.lines() if line.startswith(SAYS)]
    claim(len(lines) == 1 and long + ' ' in lines[0], '%s: %s: %s' % (FAR, long, said.text[-1500:]))
    speed, rows = draw.pick((0.2, 5)), []
    for at in range(5 + draw.below(4)):
        cost = 100 + draw.below(900)
        rows.append(['g%d' % at, cost, cost * speed * draw.pick((0.8, 1, 1.25))])
    for name, times in (('', 1), *((rows[draw.below(len(rows))][0], times) for times in (4, 0.25))):
        given = [str(word) for row in rows for word in (*row[:2], row[2] * (times if row[0] == name else 1))]
        done = world.tools.stand(TELLS, world.tools.home / 'src' / 'code', *given)
        told = re.findall(r'(g\d+) \d+ s by \d+', done.stdout)
        claim(told == [name] * bool(name) and len(done.stdout.splitlines()) == bool(name), '%s: %s %s: %s %s' % (
            FAR, name, rows, done.stdout, done.stderr[-900:]))


def need_costs(draw, world, project, texts):
    name = draw.pick(sorted(texts))
    for why, groups, words in (
            ('states no cost of 2 numbers', [name], ('test',)),
            ('states none', sorted(texts), ('fetch', '--share', '1/1'))):
        left = {one: [{key: value for key, value in case.items() if key != 'cost' or at and len(groups) == 1}
                      for at, case in enumerate(texts[one])] for one in groups}
        root = world.folder('no_cost_%d' % len(groups), with_cases(project, {**texts, **left}))
        need_refusal(world.run(root, *words), STATED, why)


def left_out(draw, world, project, texts):
    name = draw.pick([name for name in sorted(texts) if name != MAIN])
    away = [{**case, 'systems': ['posix' if sys.platform == 'win32' else 'windows'], 'cost': [9000, 9000]}
            for case in texts[name][:1]]
    root = world.folder('left_out', with_cases(project, {**texts, name: away}))
    said = world.run(root, 'test', '--share', '1/2')
    words = 'has no case for this machine', '1 cases for another system: %s' % away[0]['name']
    claim(said.status and all(word in said.text for word in words) and ': as written' not in said.text, '%s: %s' % (
        NONE, said.text[-900:]))


def read_there(world, project, texts):
    name = next(name for name in sorted(texts) if name != MAIN)
    [case] = [{**case, 'systems': ['posix' if sys.platform == 'win32' else 'windows'], 'cost': [9000, 9000],
               'reads': 'each target'} for case in texts[name][:1]]
    root = world.folder('there', with_cases(project, {**texts, name: [case]}))
    for words in (('--share', '1/2'), ('--group', name), ('--group', name, '--group', MAIN)):
        said = world.run(root, 'test', *words)
        ran = re.findall(r'(?m)^%s, for (\S+): as written' % re.escape(case['name']), said.text)
        claim(not said.status and len(ran) == 2, '%s: %s: %s: %s' % (THERE, words, ran, said.text[-900:]))


def with_cases(project, texts):
    return project.changed(more=tuple(
        ('tests/cases/%s.toml' % name, toml_text({
            **({'code': ['src/*/*']} if name == MAIN else {}), 'case': cases}))
        for name, cases in texts.items()))


def holds(draw, world):
    if world.aimed in ('', OWN):
        own_cases(world)
    if world.aimed == OWN:
        return ''
    count, groups = 2 + draw.below(2), [draw.word() for _ in range(4 + draw.below(3))]
    texts = {name: drawn_group(draw, 1 + draw.below(3)) for name in groups}
    project = draw_project(draw.inner('project'), languages=('python',))
    texts[MAIN] = [{**case, 'cost': [10, 10]} for case in tomllib.loads(
        files_of(project)['tests/cases/%s.toml' % MAIN])['case']]
    theirs = draw.pick(texts[draw.pick(groups)])
    theirs.update(systems=['posix' if sys.platform == 'win32' else 'windows'], cost=[10, 10])
    for more in ({}, {'systems': theirs['systems'], 'cost': [10, 10]}):
        texts[draw.pick(groups)].append({**drawn_group(draw, 1)[0], 'reads': 'each target', **more})
    names = [case['name'] for cases in texts.values() for case in cases]
    root = world.folder('project', with_cases(project, texts))
    shares, seen = ['%d/%d' % (at + 1, count) for at in range(count)], {}
    even_shares(world, root, shares)
    for words in ((), ('--break',)):
        whole = world.good(root, 'test', *words)
        parts = [world.good(root, 'test', *words, '--share', share) for share in shares]
        seen[words] = [cases_in(said, names) for said in parts]
        every = sorted(name for part in seen[words] for name in part)
        claim(every == sorted({*names} - {theirs['name']}), '%s: %s: %s' % (EACH, words, every))
        together, wanted = sorted(one for said in parts for one in results(said)), results(whole)
        claim(wanted and together == wanted, '%s: %s: %s, not %s' % (SAME, words, together, wanted))
    claim(seen[()] == seen[('--break',)], '%s: %s' % (WHOLE, seen))
    for word in draw.order(WRONG):
        need_refusal(world.run(root, 'test', '--share=' + word), REFUSED, '--share %s has no case' % word)
    for words in BESIDE + (('--group', groups[0]),):
        need_refusal(world.run(root, 'test', '--share', shares[0], *words), BOTH, 'it takes no --group')
    need_costs(draw, world, project, texts)
    far_costs(draw, world, project, texts)
    left_out(draw, world, project, texts)
    read_there(world, project, texts)
    return repr((names, theirs['name'], count))
