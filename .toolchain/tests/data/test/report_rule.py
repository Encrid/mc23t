# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import hashlib
import json
import os
import shutil
import sys
import threading
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import checks
from rules import pick

# Each project has groups of cases, tables and rule cases, and a command line of test.py. main of test.py runs on it.
# Only the start of a command is a stand-in: a program of this file writes into the pipes, and its time is a count.
# The model gives the whole report, the text of said.txt, the folders of the runs and the files of the seeds.

TE, LIMIT = '.toolchain/tools/test.py', 60
ALONE = '    workers = 1\n'
CUTS = {
    # The judge of an end.
    'no-result': (TE, 'why = why or no_result(claims[0], code, len(numbers), rows, order)', 'why = why or None'),
    'no-shell': (TE, '(abnormal(code) or code in KILLED)', '(abnormal(code))'),
    'no-signal': (TE, '(abnormal(code) or code in KILLED)', '(code in KILLED)'),
    'no-last-row': (TE, "rows[order[reached - 1]]['name']", "rows[0]['name']"),
    'no-asked': (TE, 'return bool(asked) and holds(', 'return holds('),
    'case-kill': (TE, '    if killed_by(code) and', '    if False and'),
    'case-shell': (TE, 'code in KILLED or 128 - code', '128 - code'),
    'case-minus': (TE, 'code in KILLED or 128 - code in KILLED', 'code in KILLED'),
    'case-odd': (TE, '128 - code in KILLED', '(128 - code) & 0xFFFFFFFF in KILLED'),
    'case-claim': (TE, ' and not end_claimed(claims[0], code):', ':'),
    'no-crash': (TE, '    crash = crash_of(run)\n', '    crash = None\n'),
    'no-stated': (TE, 'if at == 0 and mine[CRASHES]:', 'if False:'),
    'no-calm': (TE, '            if not crashed(code, said):', '            if False:'),
    'not-stated': (TE, " and claim.get('status') != code\n", ' and not end_claimed(claim, code)\n'),
    'no-shells': (TE, 'code < 0 or code in SHELL_CRASHES or', 'code < 0 or'),
    'no-panic': (TE, 'or code == PANIC_EXIT and bool(PANIC.search(said))', 'or False'),
    'each-three': (TE, 'PANIC_EXIT and bool(PANIC.search(said))', 'PANIC_EXIT'),
    'no-table': (TE, 'why = why or (None if early else crash)', 'why = why or None'),
    'rows-told': (TE, '            if killed else named', '            if False else named'),
    'no-world': (TE, '    if not killed:', '    if True:'),
    'no-other': (TE, '[one for one in named if not one[2].startswith(NONE)]', '[]'),
    'no-limit': (TE, "return None if running['late'].is_set() else code, said", 'return code, said'),
    'one-limit': (TE, '    if rows:\n        paced(running)\n', ''),
    # The report.
    'no-print': (TE, '    if not all(ok for _, ok, _ in named):\n        for whose',
                 '    if False:\n        for whose'),
    'no-byte': (TE, ".decode('utf-8', 'replace').replace('\\r', '')", ".decode('utf-8', 'ignore').replace('\\r', '')"),
    'returns': (TE, ".decode('utf-8', 'replace').replace('\\r', '')", ".decode('utf-8', 'replace')"),
    'no-rule': (TE, "rule['lacks'] for rule in config['test'].get('rule', [])", "rule['lacks'] for rule in []"),
    'no-exempt': (TE, " if group not in rule.get('exempt', [])]", ']'),
    'still-passes': (TE, "        return not held, 'still as written' if held",
                     "        return True, 'still as written' if held"),
    'no-said': (TE, '    if said:\n        (Path', '    if False:\n        (Path'),
    'false-said': (TE, 'own, rounds, failing = not (args.broken or args.toolchain or args.k)',
                   'own, rounds, failing = True'),
    'true-again': (TE, "['false' if flipped_of(broken, at) else 'in']", "['in']"),
    'one-thread': (TE, '    feed = threading.Thread(target=fed, args=(running, text))\n',
                   '    feed = threading.Thread(target=str)\n    fed(running, text)\n'),
    'no-reverse': (TE, '    if broken or counted or len(forward) < 2 or', '    if True or'),
    'last-order': (TE, '    if all(ok for ok, _ in back):\n        return found, ends\n', ''),
    'no-end': (TE, '    if not why and not all(holds(claim, lacks, end, text, mine) for claim',
               '    if False and all(None for claim'),
    'no-spaces': (TE, 'ANSWER.fullmatch(line.strip()), DONE.fullmatch(line.strip())',
                  'ANSWER.fullmatch(line), DONE.fullmatch(line)'),
    'no-environment': (TE, '{**common, **counting, \'C23_FAIL\': plan,', "{**counting, 'C23_FAIL': plan,"),
    'common-last': (TE, "                                   **use.get('env', {})},",
                    "                                   **use.get('env', {}), **common},"),
    'no-buffer': (TE, "dict(os.environ, PYTHONUNBUFFERED='1', C23_TEST='1')", "dict(os.environ, C23_TEST='1')"),
    'no-removal': (TE, '        if value is not False:\n', '        if True:\n'),
    # The copies, the rounds and the workers.
    'one-copy': (TE, "    copies = args.copies or config['test'].get('copies') or", '    copies = 1 or'),
    'no-setting': (TE, "    copies = args.copies or config['test'].get('copies') or",
                   '    copies = args.copies or 1 or'),
    'case-alone': (TE, "    count = 1 if case.get('alone') else copies\n    runs", '    count = copies\n    runs'),
    'table-alone': (TE, "len(case['rows'])))\n    count = 1 if case.get('alone') else copies",
                    "len(case['rows'])))\n    count = copies"),
    'worlds-alone': (TE, "{}\n    count = 1 if case.get('alone') else copies", '{}\n    count = copies'),
    'no-copies-told': (TE, "' in %d of %d copies' % (len(bad), count) if count > 1 else ''", "''"),
    'no-row-copies': (TE, 'several = bad and count > 1', 'several = False'),
    'killed-copy': (TE, '        bad = [one for one in bad if not one[1].startswith(NONE)] or bad\n', ''),
    'copy-0': (TE, '(failed or runs)[0][0], tail', 'runs[0][0], tail'),
    'last-copy': (TE, '    ok, how, ends = bad[0]\n', '    ok, how, ends = bad[-1]\n'),
    'one-round': (TE, 'args.rounds or 1,', '1,'),
    'one-worker': (TE, '    slot = threading.BoundedSemaphore(workers)\n',
                   ALONE + '    slot = threading.BoundedSemaphore(workers)\n'),
    'as-they-end': (TE, '            for (group, _), mine in zip(groups, jobs):\n',
                    '            for (group, _), mine in list(zip(groups, jobs))[::-1]:\n'),
    # The times.
    'no-order': (TE, 'took = sorted(took, key=lambda one: -one[0])', 'took = sorted(took, key=lambda one: one[0])'),
    'each-case': (TE, 'for spent, group, name in took[:10]:', 'for spent, group, name in took:'),
    'no-slow': (TE, '        if spent > slow:\n', '        if False:\n'),
    'slow-itself': (TE, '        if spent > slow:\n', '        if spent >= slow:\n'),
    'group-time': (TE, '        spent += seconds\n', '        spent = seconds\n'),
    # The reasons of the cases with no rows.
    'no-reason': (TE, "        if 'rows' not in case and 'process' not in case:", '        if False:'),
    'table-reason': (TE, "        if 'rows' in case and 'process' in case:", '        if False:'),
    'no-sweep': (TE, '        if len(names) > 2:', '        if False:'),
    'pair-sweep': (TE, '        if len(names) > 2:', '        if len(names) > 1:'),
    'always-ruled': (TE, "        if config.get('test', {}).get('tables'):", '        if True:'),
    # The seeds and the masks.
    'no-seeds': (TE, '    groups = seeds_added(chosen_groups(config, groups, args), args.seeds)',
                 '    groups = seeds_added(chosen_groups(config, groups, args), None)'),
    'in-the-line': (TE, "return dict(values, seeds=path.as_posix()), path",
                    "return dict(values, seeds=' '.join(map(str, case['seeds']))), path"),
    'seeds-stay': (TE, '    swept(values, [])\n', ''),
    'seeds-go': (TE, '        if wrong:\n            die((',
                 '        if wrong:\n            swept(values, [])\n            die(('),
    'old-seeds': (TE, "'tmp' / 'seeds' / RUN, ignore_errors", "'tmp' / 'seeds', ignore_errors"),
    'no-variety': (TE, ' and not digests_differ(said, seeds):', ' and False:'),
    'no-masks': (TE, "    masks = GIVEN['masks'] or config.get('test', {}).get('masks', 1)",
                 "    masks = config.get('test', {}).get('masks', 1)"),
    'own-masks': (TE, "    masks = GIVEN['masks'] or config.get('test', {}).get('masks', 1)",
                  "    masks = GIVEN['masks'] or 1"),
    'no-pattern': (TE, "    found = config.get('test', {}).get('refusal', '')", "    found = ''"),
    'every-refusal': (TE, "    found = config.get('test', {}).get('refusal', '')", "    found = 'refused: '"),
}
COUNT, LAST, SYSTEM = 24, 30, 'windows' if os.name == 'nt' else 'posix'
PROGRAMS, CLOCK, LOCAL, LOCK = {}, [0.0], threading.local(), threading.Lock()
MET, DECKS = {}, {}
BY_HAND = ('reason', 'reason', 'reason', 'table', 'table', 'swept', 'pair', 'none')
# A code, and what test.py must take it for: a normal end, a crash, or a kill. odd is a code above 255 of a case.
ENDS = ((0, 'calm'), (0, 'calm'), (0, 'calm'), (1, 'calm'), (3, 'calm'), (3, 'panic'), (139, 'crash'), (134, 'crash'),
        (-11, 'crash'), (0xC0000005, 'crash'), (0x40000015, 'crash'), (0xFFFFFFF7, 'odd'), (143, 'kill'), (137, 'kill'),
        (130, 'kill'), (-9, 'kill'), (-15, 'kill'), (-1, 'kill'))
FAULTS = ('none', 'none', 'none', 'none', 'ends', 'crashes', 'dies', 'more', 'numbers', 'unended', 'spaces', 'status',
          'state', 'late', 'slow', 'long', 'last-crash', 'last-kill')
DIGESTS = 'differs: its line inputs: must give a digest of the inputs of each seed, and 2 must differ'


# The programs that the cases run.

def digest(seed):
    return hashlib.sha256(str(seed).encode()).hexdigest()[:16]


def case_steps(spec, lines, env, argv):
    said = [(spec['cost'], 'got ' + spec['word'])]
    said += [(0, 'forbidden')] * spec['forbidden'] + [(0, 'tool: refused: it')] * spec['refuses']
    said += [(0, 'thread 7 panic: division by zero')] * (spec['kind'] == 'panic')
    said += [(0, '%s=%s' % (name, env.get(name))) for name in ('AA', 'BB', 'PYTHONUNBUFFERED') if spec['shows']]
    return said, spec['code']


def rule_steps(spec, lines, env, argv):
    # A path of no file gives no seed.
    path = Path(argv[2])
    seeds = [int(one) for one in (path.read_text(encoding='utf-8') if path.is_file() else '').split()]
    failed = [seed for seed in seeds if spec['mode'] == 'broken' and seed % 2 == 0]
    said = [(0, 'seed %d: a fault' % seed) for seed in failed]
    said += [(0, 'inputs: ' + ' '.join(digest(0 if spec['mode'] == 'same' else seed) for seed in seeds))]
    return said + [(1, '%d seeds, %d fail' % (len(seeds), len(failed) + (spec['mode'] == 'silent')))], 0


def table_steps(spec, lines, env, argv):
    fault, at, said, more = spec['fault'], spec['at'], [], spec['fault'] == 'more'
    for number, word in enumerate(lines + ['more'] * more, 1):
        mark = ' row %d: \t' if fault == 'spaces' else 'row %d:'
        said.append((0, mark % (number + (fault == 'numbers'))))
        if fault in ('ends', 'crashes', 'dies') and number == at + 1 or word == spec['kills']:
            return said, spec['code']
        cost = LIMIT + 1 if fault == 'late' and number == at + 1 else 40 if fault == 'slow' else spec['cost']
        said.append((cost, 'got ' + word + ' first' * (fault == 'state' and number == 1)))
        end = ' row %d done ' if fault == 'spaces' else 'row %d done'
        said += [(0, end % (number + (fault == 'numbers')))] * (fault != 'unended')
    return said, spec['code'] if fault in ('status', 'last-crash', 'last-kill') else 0


def meeting_steps(spec, lines, env, argv):
    with LOCK:
        gate = MET.setdefault(spec['mark'], threading.Barrier(2))
    try:
        # The other case can start late on a busy machine. After 1 case that was alone, no case waits again.
        gate.wait(MET['wait'])
    except threading.BrokenBarrierError:
        MET['wait'] = 0
        return [(0, 'got alone')], 1
    return [(0, 'got the other')], 0


def copies_steps(spec, lines, env, argv):
    # Each copy has a way of its own. The folder of the copy ends with its number.
    way = spec['ways'][int(argv[2][-1])]
    said, code = STEPS[way['program']](way, lines, env, argv)
    return [(cost, line.replace('got t%d' % way['wrong'], 'got no')) for cost, line in said] if 'wrong' in way else said, code


STEPS = {'copies': copies_steps, 'case': case_steps, 'rule': rule_steps, 'table': table_steps, 'meeting': meeting_steps}


def played(spec, lines, env=None, argv=()):
    # What the command writes until its limit, its status, and the seconds that it takes. The limit of a table starts
    # again at each answer, and the first line of an answer takes no time.
    steps, code = STEPS[spec['program']](spec, lines, env or {}, argv)
    said, spent = [], 0
    for cost, line in steps:
        spent += cost
        if cost > LIMIT:
            return said, None, spent
        said.append(line)
    return said, code, spent


class Output:
    def __init__(self, proc):
        self.proc, self.closed, self.left = proc, False, None

    def begun(self):
        if self.left is None:
            self.proc.fed.wait(20)
            text = b''.join(self.proc.typed)
            if self.proc.feeder is threading.current_thread() and len(text) > 65536:
                raise RuntimeError('the pipe is full, and nobody reads it')
            steps, self.proc.code = STEPS[self.proc.spec['program']](
                self.proc.spec, text.decode('utf-8').split('\n')[:-1], self.proc.env, self.proc.argv)
            end = b'\r\n' if self.proc.spec.get('returns') else b'\n'
            self.left = [(cost, line.encode('latin-1') + end) for cost, line in steps]
        return self.left

    def readline(self):
        if not self.begun():
            return b''
        cost, line = self.left.pop(0)
        with LOCK:
            CLOCK[0] += cost
        self.proc.watch.spent += cost
        if self.proc.watch.spent > self.proc.watch.seconds:
            self.left = []
            self.proc.watch.stop()
            return b''
        return line

    def read(self):
        return b''.join(iter(self.readline, b''))


class Input:
    def __init__(self, proc):
        self.proc = proc

    def write(self, data):
        self.proc.feeder = threading.current_thread()
        self.proc.typed.append(data)

    def flush(self):
        pass

    def close(self):
        self.proc.fed.set()


class Program:
    def __init__(self, argv, root, env, use):
        if sum(map(len, argv)) > 30000:
            raise OSError('the command line is too long')
        self.argv, self.env, self.spec, self.typed = argv, env, PROGRAMS[argv[1]], []
        self.fed, self.feeder, self.code = threading.Event(), None, 0
        self.stdin, self.stdout, LOCAL.proc = Input(self), Output(self), self

    def wait(self):
        self.stdout.read()
        return self.code

    def kill(self):
        pass


class Limit:
    def __init__(self, seconds, stop):
        self.seconds, self.stop, self.spent, LOCAL.proc.watch = seconds, stop, 0, self

    def cancel(self):
        pass


# The projects.


def dealt(draw, name, items):
    # The next item of a mixed deck. So the projects of a seed have each item, and not only the items that a draw hits.
    deck = DECKS.setdefault(name, [])
    if not deck:
        deck += items
    return deck.pop(next(draw) % len(deck))


def toml(value):
    if isinstance(value, dict):
        return '{ %s }' % ', '.join('%s = %s' % (key, toml(one)) for key, one in value.items())
    return '[%s]' % ', '.join(map(toml, value)) if isinstance(value, list) else json.dumps(value)


def named(spec):
    key = 'program%d' % len(PROGRAMS)
    PROGRAMS[key] = spec
    return ['prog', key] + ['{seeds}'] * (spec['program'] == 'rule')


def behaviour(draw, right, deck):
    code, kind = dealt(draw, deck, ENDS)
    return {'program': 'case', 'code': code, 'kind': kind, 'word': 'ada' if right else 'b\xffb',
            'cost': LIMIT + 1 if next(draw) % 12 == 0 else (next(draw) % 12) / 4, 'forbidden': next(draw) % 4 == 0,
            'refuses': next(draw) % 5 == 0, 'shows': next(draw) % 2 == 0, 'returns': next(draw) % 3 == 0}


def made_case(draw, name, broken=False):
    # Only 1 of the 2 variants runs, so it takes its end from a deck of its own.
    true = behaviour(draw, next(draw) % 5 > 0, 'spare' if broken else 'true')
    false = behaviour(draw, next(draw) % 5 == 0, 'false' if broken else 'spare')
    one = pick(draw, (true, false))['code']
    ends = pick(draw, ({}, {'status': 0}, {'status': 0}, {'status': one}, {'status_not': 0}))
    claims = {'line': ['got ada'], **ends, **({'refused': ['refused: it']} if next(draw) % 3 == 0 else {})}
    changed = {'crash': True} if dealt(draw, 'states a crash', (True, False, False)) else {}
    env = {key: value for key, value in (('AA', 'case'), ('BB', False)) if next(draw) % 4 == 0}
    return {'kind': 'case', 'name': name, 'true': true, 'false': false, 'claims': claims, 'crash': bool(changed),
            'env': env, 'table': {'run': named(true), 'claims': claims, **({'env': env} if env else {}),
                                  'false': {'run': named(false), **changed}}}


def made_rule(draw, name, added):
    true = {'program': 'rule', 'mode': pick(draw, ('good', 'good', 'good', 'broken', 'silent', 'same'))}
    false = {'program': 'rule', 'mode': pick(draw, ('broken', 'broken', 'broken', 'good', 'silent'))}
    seeds = list(dict.fromkeys(next(draw) % 1000 for _ in range(2 + next(draw) % 3)))
    seeds = seeds if len(seeds) > 1 else [3, 4]
    claims = {'line': ['%d seeds, 0 fail' % (len(seeds) + added)], 'inputs': True}
    return {'kind': 'rule', 'name': name, 'true': true, 'false': false, 'seeds': seeds, 'table': {
        'run': named(true), 'seeds': seeds, 'claims': claims, 'false': {'run': named(false)}}}


def calm(draw, added):
    # A rule case that holds, so its run passes.
    one = made_rule(draw, 'calm', added)
    one['true']['mode'] = 'good'
    return dict(one, alone=False, system=None, apart=False)


def made_table(draw, name, broken, forced=None):
    faults = ('none', 'none', 'none', 'spaces', 'state', 'slow') if broken else FAULTS
    count, fault = 1 + next(draw) % 5, forced or dealt(draw, faults, faults)
    # The inputs of 4 long rows are longer than a pipe holds.
    count = 4 if fault == 'long' else count
    at, kills = next(draw) % count, broken and next(draw) % 4 == 0
    code = pick(draw, [one for one in ENDS if one[1] == 'kill'] if kills or fault in ('dies', 'last-kill') else [
        (139, 'crash')] if fault in ('crashes', 'last-crash') else [(1, 'calm')] if fault == 'status' else [
            (0, 'calm'), (0, 'calm'), (1, 'calm')])
    pad = 'x' * 20000 * (fault == 'long')
    spec = {'program': 'table', 'fault': fault, 'at': at, 'kills': 'f%d' % at if kills else None, 'code': code[0],
            'cost': (next(draw) % 8) / 4}
    rows = [{'name': '%s, row %d' % (name, one), 'in': 't%d%s' % (one, pad), 'false': 'f%d%s' % (one, pad),
             'good': next(draw) % 8 > 0, 'still': next(draw) % 6 == 0} for one in range(count)]
    for one, row in enumerate(rows):
        word = 't%d%s%s' % (one, pad, ' first' * (fault == 'state' and one == 0))
        row['claims'] = {'line': ['got none']} if not row['good'] else \
            {'matches': ['got [tf]%d%s' % (one, pad)]} if row['still'] else {'line': ['got ' + word]}
    return {'kind': 'table', 'name': name, 'true': spec, 'rows': rows, 'table': {
        'run': named(spec), 'claims': {'status': 0}, 'rows': [
            {key: row[key] for key in ('name', 'in', 'claims', 'false')} for row in rows]}}


def made_groups(draw, broken, added):
    groups, wanted = [], added > 0
    for number in range(1 + next(draw) % 4):
        cases = []
        for at in range(1 + next(draw) % 4):
            name, kind = 'g%d case %d' % (number, at), next(draw) % 5
            one = made_rule(draw, name, added) if wanted or kind == 0 else made_table(draw, name, broken) \
                if kind < 3 else made_case(draw, name, broken)
            wanted = False
            one['alone'] = dealt(draw, one['kind'] + str(broken), (True, False, False))
            one['system'] = pick(draw, (None,) * 6 + ('windows', 'posix'))
            if one['kind'] == 'rule' and added:
                one['system'] = None
            one['apart'] = one['kind'] == 'table' and next(draw) % 4 == 0
            one['table'].update({'alone': True} if one['alone'] else {})
            one['table'].update({'apart': True} if one['apart'] else {})
            one['table'].update({'systems': [one['system']]} if one['system'] else {})
            cases.append(one)
        groups.append(('g%d' % number, cases))
    return groups


def written(cases):
    text = ''
    for one in cases:
        text += '[[case]]\nname = %s\n' % toml(one['name'])
        text += ''.join('%s = %s\n' % (key, toml(value)) for key, value in one['table'].items()) + '\n'
    return text


def project(draw, number):
    if number in (0, 2 + len(BY_HAND)):
        # A project that the tables refuse shows no case, so its cards go back.
        DECKS.clear()
    if number < 2:
        return meeting(draw, number)
    if number >= LAST:
        return rare(draw, number == LAST)
    if number >= COUNT:
        return differing(draw)
    broken = number < COUNT - 1 and dealt(draw, 'broken', (True, True, False, False, False))
    added = 0 if broken else 5000 if number == COUNT - 1 else dealt(draw, 'added', (0, 0, 0, 1, 4))
    groups = made_groups(draw, broken, added)
    if added == 5000:
        groups = [('g0', [calm(draw, added)])]
    # Some projects have a fault of each kind in a group with tables, and some have a rule about lines with an exempt.
    by_hand = ruled(draw, groups, BY_HAND[number - 2]) if number - 2 < len(BY_HAND) else None
    ruling = COUNT - 6 < number < COUNT - 1 and exempted(draw, groups)
    setting = {'timeout': LIMIT, 'copies': 1 + next(draw) % 2}
    slow = dealt(draw, 'slow', (None, 0, 2.5))
    setting.update({} if slow is None else {'slow': slow})
    setting.update({'refusal': '^tool: refused: '} if next(draw) % 2 else {})
    setting.update({'tables': True} if by_hand is not None else {})
    setting.update({'env': {'AA': 'all', 'BB': 'both'}} if next(draw) % 2 else {})
    exempt = [name for name, _ in groups if next(draw) % 2 and name != 'rule'] + ['g0'] * ruling
    setting['rule'] = [{'lacks': 'forbidden', 'exempt': sorted(set(exempt))}] if ruling or next(draw) % 2 else []
    copies, rounds = dealt(draw, 'copies', (None, None, 1, 3)), dealt(draw, 'rounds', (None, None, None, 2))
    masks = dealt(draw, 'masks', (None, None, '2', 'all')) if broken else None
    own = dealt(draw, 'own', (None, 2, 'all'))
    setting.update({'masks': own} if own else {})
    args = ['--workers', '1', '--out', '{root}/out'] + ['--break'] * broken
    for flag, value in (('--copies', copies), ('--rounds', rounds), ('--masks', masks), ('--seeds', added or None)):
        args += [flag, str(value)] if value else []
    run = {'broken': broken, 'copies': copies or setting['copies'], 'rounds': rounds or 1, 'setting': setting,
           'masks': 16 if (masks or own) == 'all' else int(masks or own or 1), 'added': added, 'by_hand': by_hand,
           'reach': []}
    want = report(run, groups)
    return files_of(setting, groups), want, run['reach'], args, {
        'AA': 'os', 'BB': 'os', 'PYTHONUNBUFFERED': 'os'}


def differing(draw):
    # A case and a table with 3 copies, and at least 1 copy of each fails. Each copy writes a text of its own.
    def dealt_ways(good, bad):
        ways = [pick(draw, (good, bad, bad))(at) for at in range(3)]
        ways[next(draw) % 3] = bad(next(draw) % 3)
        return ways

    def plain(word, code, kind='calm'):
        return {'program': 'case', 'code': code, 'kind': kind, 'word': word, 'cost': 0, 'forbidden': False, 'refuses': False,
                'shows': False}

    def table(at, **more):
        return {'program': 'table', 'fault': 'none', 'at': at, 'kills': None, 'code': 0, 'cost': 0, **more}
    ways = [dealt_ways(lambda at: plain('ada', 0), lambda at: plain('b%d' % at, at)), dealt_ways(
        lambda at: table(at), lambda at: table(at, wrong=at) if next(draw) % 2 else table(at, fault='dies', code=137))]
    one = {'kind': 'copies', 'name': 'a case', 'ways': ways[0], 'table': {
        'run': named({'program': 'copies', 'ways': ways[0]}) + ['{case}'], 'claims': {'status': 0, 'line': ['got ada']},
        'false': {'run': ['prog', 'none']}}}
    rows = [{'name': 'row %d' % at, 'in': 't%d' % at, 'false': 'f%d' % at, 'claims': {'line': ['got t%d' % at]}} for at in range(3)]
    two = {'kind': 'copies', 'name': 'a table', 'ways': ways[1], 'rows': rows, 'table': {
        'run': named({'program': 'copies', 'ways': ways[1]}) + ['{case}'], 'claims': {'status': 0}, 'rows': rows}}
    groups = [('g0', [dict(one, alone=False, system=None), dict(two, alone=False, system=None)])]
    setting = {'timeout': LIMIT, 'copies': 3}
    run = {'broken': False, 'copies': 3, 'rounds': 1, 'setting': setting, 'masks': 1, 'added': 0, 'by_hand': None, 'reach': []}
    want = report(run, groups)
    return files_of(setting, groups), want, run['reach'], ['--workers', '1', '--out', '{root}/out'], {}


def fixed(draw, name, broken, crash=False, **ends):
    # A case with no end by chance: the variant that runs holds, but for what the caller changes.
    one = made_case(draw, name, broken)
    one['crash'] = crash
    one['table']['false'].pop('crash', None)
    one['table']['false'].update({'crash': True} if crash else {})
    for claim in ('refused', 'status_not'):
        one['claims'].pop(claim, None)
    one['claims'].update(status=0)
    one['false' if broken else 'true'].update({'code': 0, 'kind': 'calm', 'word': 'ada', 'cost': 0, 'forbidden': False,
                                               'refuses': False, **ends})
    return one


def drawn(make, wanted):
    one = make()
    while not wanted(one):
        one = make()
    return one


def rare_ends(draw):
    cases = [drawn(lambda: made_table(draw, 'both orders', False, 'state'), lambda one: len(one['rows']) > 1)]
    for at, (row, line) in enumerate(zip(cases[0]['rows'], cases[0]['table']['rows'])):
        row.update(good=True, still=True, claims={'matches': ['got [tf]%d' % at]})
        line['claims'] = row['claims']
    cases += [made_table(draw, 'table ' + fault, False, fault) for fault in dict.fromkeys(FAULTS)]
    for mode in ('good', 'broken', 'silent', 'same'):
        cases.append(made_rule(draw, 'rule ' + mode, 0))
        cases[-1]['true']['mode'] = mode
    return cases + [fixed(draw, 'holds', False), fixed(draw, 'differs', False, word='bob'),
                    fixed(draw, 'crashes', False, code=139, kind='crash'),
                    fixed(draw, 'is killed', False, code=137, kind='kill'), fixed(draw, 'too long', False, cost=LIMIT + 1)]


def rare_breaks(draw):
    def table(name, wanted):
        return drawn(lambda: made_table(draw, name, True, 'none'), wanted)
    return [fixed(draw, 'states a crash', True, crash=True, word='bob'), fixed(draw, 'still holds', True),
            fixed(draw, 'only refused', True, word='bob', refuses=True), fixed(draw, 'fails', True, word='bob'),
            table('4 worlds', lambda one: len(one['rows']) == 4 and not one['true']['kills']
                  and all(row['good'] for row in one['rows'])),
            table('a killed world', lambda one: one['true']['kills'])]


def rare(draw, broken):
    # Each end that a row claims. The drawn projects of a seed can miss one of them.
    cases = rare_breaks(draw) if broken else rare_ends(draw)
    groups = [('g0', [dict(one, alone=False, system=None, apart=False) for one in cases])]
    setting = {'timeout': LIMIT, 'copies': 1, 'refusal': '^tool: refused: '}
    run = {'broken': broken, 'copies': 1, 'rounds': 1, 'setting': dict(setting, rule=[]), 'masks': 16 if broken else 1,
           'added': 0, 'by_hand': None, 'reach': []}
    want = report(run, groups)
    args = ['--workers', '1', '--out', '{root}/out'] + ['--break', '--masks', 'all'] * broken
    return files_of(setting, groups), want, run['reach'], args, {
        'AA': 'os', 'BB': 'os', 'PYTHONUNBUFFERED': 'os'}


def files_of(setting, groups):
    text = '[project]\nname = "p"\ntargets = ["x86_64-linux-gnu", "aarch64-linux-gnu", "aarch64-macos", ' \
           '"x86_64-windows-gnu", "aarch64-windows-gnu"]\n\n[test]\n'
    text += ''.join('%s = %s\n' % (key, toml(value)) for key, value in setting.items())
    return {'.toolchain/project.toml': text, **{'tests/cases/%s.toml' % name: written(cases) for name, cases in groups}}


def exempted(draw, groups):
    # A case that writes the forbidden line and holds, in the exempt group g0 and in the group rule.
    groups.append(('rule', []))
    for name, cases in (groups[0], groups[-1]):
        one = made_case(draw, name + ' forbidden')
        one['true'].update(code=0, kind='calm', word='ada', cost=0, forbidden=True)
        one['claims'].pop('refused', None)
        cases.append(dict(one, alone=False, system=None, apart=False))
    return True


def ruled(draw, groups, fault):
    # A project with tables: each case with no rows states its process. The answer is the first fault of a group.
    group = next(draw) % len(groups)
    for _, cases in groups:
        for one in cases:
            one['table'].update({} if one['kind'] == 'table' else {'process': 'status'})
    name, cases = groups[group]
    file = 'tests/cases/%s.toml: ' % name
    one = pick(draw, [one for one in cases if (one['kind'] == 'table') == (fault == 'table')] or [None])
    if fault == 'reason' and one:
        del one['table']['process']
        return group, file + 'the case %s has its own process and states no reason: write process, or make it a row ' \
            'of a table' % one['name']
    if fault == 'table' and one:
        one['table']['process'] = 'status'
        return group, file + 'the table %s states process, and only a case with no rows has its own process' \
            % one['name']
    if fault in ('swept', 'pair'):
        first = made_case(draw, name + ' by hand 0')
        for at in range(3 if fault == 'swept' else 2):
            one = json.loads(json.dumps(first))
            one['name'] = '%s by hand %d' % (name, at)
            one['table'].update(process='status', fail={'calloc': str(at + 1)})
            cases.append(dict(one, alone=False, system=None, apart=False))
        if fault == 'swept':
            return group, file + '3 cases refuse the calls of calloc one after the other, from the case %s by hand ' \
                '0: write a sweep' % name
    return len(groups), None


# The model of the report.

def status(code):
    return '%d (0x%08X)' % (code, code & 0xFFFFFFFF)


def end_holds(claims, code):
    return ('status' in claims or 'status_not' in claims) and code == claims.get('status', code) \
        and code != claims.get('status_not')


def case_verdict(run, group, case, spec):
    code, kind, claims, broken = spec['code'], spec['kind'], case['claims'], run['broken']
    if spec['cost'] > LIMIT:
        return False, 'did not end in %d seconds' % LIMIT
    if kind == 'kill' and not end_holds(claims, code):
        return False, 'has no result: the command ended with ' + status(code)
    # A status below 0 that no claim states is a crash.
    crashes = kind in ('crash', 'panic') or code < 0
    if broken and case['crash']:
        if not crashes:
            return False, 'states a crash, and the program prog ended with ' + status(code)
    elif crashes and claims.get('status') != code:
        return False, 'crashed: the program prog ended with ' + status(code)
    rules, refuses = run['setting']['rule'], spec['refuses'] and 'refusal' in run['setting']
    held = spec['word'] == 'ada' and (end_holds(claims, code) or not {'status', 'status_not'} & set(claims)) \
        and not (spec['forbidden'] and rules and group not in rules[0]['exempt']) \
        and (spec['refuses'] or 'refused' not in claims)
    if refuses and 'refused' not in claims and not (broken and held):
        return False, ('fails only by a refusal, not by its claim: ' if broken else
                       'refused, and no claim names it: ') + 'tool: refused: it'
    return graded(held, broken)


def graded(held, broken):
    if broken:
        return not held, 'still as written' if held else 'fails, as it must'
    return held, 'as written' if held else 'differs'


def env_of(run, case):
    return {'AA': 'os', 'BB': 'os', 'PYTHONUNBUFFERED': '1', **run['setting'].get('env', {}), **case['env']}


def text_of(said):
    return ''.join(line.replace('\xff', '\ufffd') + '\n' for line in said)


def told_case(run, group, index, case):
    spec = case['false' if run['broken'] else 'true']
    ok, how = case_verdict(run, group, case, spec)
    env = {key: None if value is False else value for key, value in env_of(run, case).items()}
    said, code, spent = played(spec, [], env)
    folders = ['%s/%d' % (group, index)] if case['count'] == 1 else [
        '%s/%d/%d' % (group, index, copy) for copy in range(case['count'])]
    run['reach'].append('a case that ' + ' '.join(how.split(':')[0].split()[:3]))
    return [(case['name'], ok, how + copied(case, ok))], (code, text_of(said)), spent * case['count'], folders


def copied(case, ok):
    return ' in %d of %d copies' % (case['count'], case['count']) if not ok and case['count'] > 1 else ''


def told_rule(run, group, index, case):
    spec, seeds = case['false' if run['broken'] else 'true'], case['seeds'] + case['added']
    failed = [seed for seed in seeds if seed % 2 == 0 and spec['mode'] == 'broken']
    held = not failed and spec['mode'] != 'silent'
    ok, how = (False, DIGESTS) if held and spec['mode'] == 'same' and not run['broken'] else graded(held, run['broken'])
    how += copied(case, ok)
    if not ok:
        how += '' if run['broken'] else ': the seeds that fail are %s: write them in the seeds of the case' % ', '.join(
            map(str, failed)) if failed else ', and no line seed <n>: names the seed of the fault'
        how += '; the seeds of the run are in {root}/out/tmp/seeds/now/%s/%d.txt' % (group, index)
    said = ['seed %d: a fault' % seed for seed in failed] + ['inputs: ' + ' '.join(
        digest(0 if spec['mode'] == 'same' else seed) for seed in seeds)]
    said += ['%d seeds, %d fail' % (len(seeds), len(failed) + (spec['mode'] == 'silent'))]
    run['files'].append('%s/%d.txt %d' % (group, index, len(seeds)))
    run['reach'].append('a rule case %s' % (spec['mode'] if not run['broken'] else 'made false'))
    folders = ['%s/%d' % (group, index)] if case['count'] == 1 else [
        '%s/%d/%d' % (group, index, copy) for copy in range(case['count'])]
    return [(case['name'], ok, how)], (0, text_of(said)), case['count'], folders


def rows_told(case):
    # The verdict of each row in the order of the table: the model of 1 run with no false input.
    spec, rows, count = case['true'], case['rows'], len(case['rows'])
    fault, at, code = spec['fault'], spec['at'], spec['code']
    each = {'late': 'did not end in %d seconds' % LIMIT, 'status': 'is in a run that differs',
            'more': 'is one of %d rows, and the command gave %d answers' % (count, count + 1),
            'numbers': 'is in a run whose answers are not row 1: to row %d: in order' % count,
            'last-crash': 'crashed: the program prog ended with ' + status(code)}
    if fault in ('dies', 'last-kill'):
        last = at if fault == 'dies' else count - 1
        return [(False, 'has no result: the command ended with %s at row %d of %d, %s' % (
            status(code), last + 1, count, rows[last]['name']))] * count
    if fault in each or fault == 'ends' and code:
        return [(False, each.get(fault, each['status']))] * count
    found = [graded(row['good'], False) for row in rows]
    if fault in ('ends', 'crashes', 'unended'):
        at = 0 if fault == 'unended' else at
        why = 'crashed: the program prog ended with ' + status(code) if fault == 'crashes' else \
            'the command ended at this row'
        found = found[:at] + [(False, 'has no answer: ' + why)] + [(False, 'has no answer')] * (count - at - 1)
    return found


def told_table(run, group, index, case):
    spec, rows, count = case['true'], case['rows'], case['count']
    run['reach'].append('a table with the fault ' + spec['fault'])
    found = [(ok, how + copied(case, ok)) for ok, how in rows_told(case)]
    said, code, spent = played(spec, [row['in'] for row in rows])
    where = '%s/%d' % (group, index)
    folders = [where] if count == 1 else ['%s/%d' % (where, copy) for copy in range(count)]
    spent *= count
    if len(rows) > 1 and not case['apart'] and all(ok for ok, _ in found):
        back = played(spec, [row['in'] for row in rows[::-1]])
        folders, spent = [one for one in folders if one != where] + [where + '/reverse'], spent + back[2]
        if spec['fault'] == 'state':
            found = [(False, 'differs in the reverse order') if at in (0, len(rows) - 1) else one
                     for at, one in enumerate(found)]
        # A row that states its state holds in each order.
        found = [(True, 'as written') if case['rows'][at]['still'] and case['rows'][at]['good'] else one
                 for at, one in enumerate(found)] if spec['fault'] == 'state' else found
        # If each row holds in both orders, the report keeps the text of the first order.
        if not all(ok for ok, _ in found):
            said, code = back[:2]
        elif spec['fault'] == 'state':
            run['reach'].append('a table that holds in both orders with 2 texts')
    return ended(case, found), (code, text_of(said)), spent, folders


def ended(case, found):
    killed = [how for _, how in found if how.startswith('has no result')]
    rows = [(row['name'], ok, how) for row, (ok, how) in zip(case['rows'], found)]
    return [(case['name'], False, killed[0])] + [one for one in rows if one[2] not in killed] if killed else rows


def worlds_of(count, masks):
    bits, worlds = 0, []
    while bits < masks and 1 << bits < count:
        for side in (0, 1):
            worlds.append([at for at in range(count) if at // (1 << bits) % 2 == side])
        bits += 1
    return [one for at, one in enumerate(worlds) if one not in worlds[:at]] or [list(range(count))]


def told_worlds(run, group, index, case):
    spec, rows, count, where = case['true'], case['rows'], case['count'], '%s/%d/world_' % (group, index)
    worlds = worlds_of(len(rows), run['masks'])
    found, shown, killed, spent = [(True, 'fails, as it must')] * len(rows), None, None, 0

    def world(flipped):
        return played(spec, [row['false' if at in flipped else 'in'] for at, row in enumerate(rows)])
    wrong = [at for at, row in enumerate(rows) if not row['good']]
    for flipped in worlds:
        said, code, took = world(flipped)
        spent += took
        if spec['kills'] and spec['at'] in flipped:
            how = 'has no result: the command ended with %s at row %d of %d, %s' % (
                status(code), spec['at'] + 1, len(rows), rows[spec['at']]['name'])
            killed = killed or (how + copied(case, False), (code, text_of(said)))
            continue
        for at, row in enumerate(rows):
            bad = row['good'] and row['still'] if at in flipped else not row['good']
            if bad and found[at][0]:
                shown = shown or (code, text_of(said))
                found[at] = (False, ('still as written' if at in flipped else 'differs') + copied(case, False))
    calm = [flipped for flipped in worlds if not (spec['kills'] and spec['at'] in flipped)]
    many = len(worlds) + any(at not in flipped for flipped in calm for at in wrong)
    spent += world([])[2] if many > len(worlds) else 0
    run['reach'] += ['a table with %d worlds' % many] + ['a world that is killed'] * bool(killed)
    if killed:
        found = [(False, killed[0]) if ok else (ok, how) for ok, how in found]
    first = world(worlds[0])
    shown = shown or (killed[1] if killed else (first[1], text_of(first[0])))
    folders = ['%s%d' % (where, at) for at in range(many)]
    folders = folders if count == 1 else ['%s/%d' % (one, copy) for one in folders for copy in range(count)]
    return ended(case, found), shown, spent * count, folders


def told_copies(run, group, index, case):
    # The first copy that fails gives the text. A row takes the fault of the first copy that has a verdict for it.
    rows, founds, texts = case.get('rows', [case]), [], []
    for way in case['ways']:
        said, code, _ = played(way, [row['in'] for row in rows] if 'rows' in case else [])
        said = [line.replace('got t%d' % way['wrong'], 'got no') for line in said] if 'wrong' in way else said
        texts.append((code, text_of(said)))
        if way['fault' if 'rows' in case else 'kind'] == 'dies':
            founds.append(['has no result: the command ended with %s at row %d of 3, row %d' % (
                status(code), way['at'] + 1, way['at'])] * 3)
        else:
            founds.append(['differs' if way.get('wrong') == at or way.get('word', 'ada') != 'ada' else '' for at in range(len(rows))])
    found = []
    for hows in zip(*founds):
        bad = [how for how in hows if how]
        bad = [how for how in bad if how == 'differs'] or bad
        found.append((not bad, '%s in %d of 3 copies' % (bad[0], len(bad)) if bad else 'as written'))
    first = next(at for at, hows in enumerate(founds) if any(hows))
    run['reach'] += ['copies that differ'] * (len({str(hows) for hows in founds}) > 1)
    verdicts = ended(dict(case, rows=[{'name': row['name']} for row in rows]), found)
    return verdicts, texts[first], 0, ['%s/%d/%d' % (group, index, copy) for copy in range(3)]


def told(run, group, index, case):
    if case['kind'] == 'copies':
        return told_copies(run, group, index, case)
    case['count'] = 1 if case['alone'] else run['copies']
    if case['kind'] == 'table':
        return (told_worlds if run['broken'] else told_table)(run, group, index, case)
    return (told_rule if case['kind'] == 'rule' else told_case)(run, group, index, case)


def others(groups):
    lines = []
    for name, cases in groups:
        left = [one['name'] for one in cases if one['system'] not in (None, SYSTEM)]
        lines += ['%s: %d cases for another system: %s' % (name, len(left), ', '.join(left))] if left else []
    return lines


def report(run, groups):
    if run['by_hand'] and run['by_hand'][1]:
        run['reach'].append('a case that the tables refuse')
        return 'stops', run['by_hand'][1], others(groups[:run['by_hand'][0]]) + after([], None, [])
    lines, mine = others(groups), [(name, [one for one in cases if one['system'] in (None, SYSTEM)])
                                   for name, cases in groups]
    lines = lines + ['the build took 0.0 s'] + lines
    mine = [(name, cases) for name, cases in mine if cases]
    if not mine:
        return 'gives', 'None', lines + ['no case: tests/cases holds no case'] + after([], None, [])
    # The numbers that are added are a stand-in, and each is odd.
    added = iter(range(1001, 1 << 30, 2))
    for case in (case for _, cases in mine for case in cases if case['kind'] == 'rule'):
        case['added'] = [next(added) for _ in range(run['added'])]
    for number in range(run['rounds']):
        lines += ['round %d of %d' % (number + 1, run['rounds'])] if run['rounds'] > 1 else []
        run['files'] = []
        more, wrong, text, folders = round_of(run, mine)
        lines += more
        if wrong:
            break
    run['reach'] += ['a run that ' + ('fails' if wrong else 'passes')]
    end = after(folders, None if run['broken'] else text, run['files'] if wrong else [])
    what = 'still as written with their claims made false: ' if run['broken'] else 'not as written: '
    return ('stops', what + ', '.join(wrong), lines + end) if wrong else ('gives', 'None', lines + end)


def round_of(run, groups):
    lines, wrong, texts, folders, took = [], [], [], [], []
    for group, cases in groups:
        right = count = spent = 0
        for index, case in enumerate(cases):
            verdicts, (code, said), seconds, places = told(run, group, index, case)
            lines += ['%s%s: %s' % (name, ', made false' * run['broken'], how) for name, _, how in verdicts]
            if not all(ok for _, ok, _ in verdicts):
                lines += ['  ended with %s, and printed:' % ('no status' if code is None else status(code))]
                lines += said.rstrip().split('\n')
            wrong += [name for name, ok, _ in verdicts if not ok]
            right, count, spent = right + sum(ok for _, ok, _ in verdicts), count + len(verdicts), spent + seconds
            texts.append(said)
            folders += places
            took.append((seconds, group, case['name']))
        lines.append(('%s: %d claims made false: %d cases failed' if run['broken'] else
                      '%s: %d cases: %d as written') % (group, count, right))
        lines.append('%s: its cases took %.1f s' % (group, spent))
    return lines + slowest(took, run['setting'].get('slow', 10)), wrong, '\n'.join(texts), folders


def slowest(took, slow):
    took = sorted(took, key=lambda one: -one[0])
    return ['the %d slowest cases:' % min(10, len(took))] + ['  %.1f s %s: %s' % one for one in took[:10]] + [
        'a slow case: %s: %s took %.1f s, above [test] slow of %s s' % (group, name, spent, slow)
        for spent, group, name in took if spent > slow] + [
            'the run of the cases took %.1f s' % sum(spent for spent, _, _ in took)]


def after(folders, text, files):
    # What the run leaves.
    return ['the folders: ' + ' '.join(sorted(folders)), 'said.txt: ' + short(text),
            'the seeds: ' + ', '.join(['now/' + one for one in sorted(files)] + ['old/g0/0.txt 1'])]


def short(text):
    return repr(text) if text is None or len(text) < 3000 else hashlib.sha256(text.encode('utf-8')).hexdigest()


def meeting(draw, number):
    # 2 cases that wait for each other, in 1 group or in 2. They run at the same time, and the report keeps its order.
    group, waits = {'program': 'meeting', 'mark': 'm%d' % len(PROGRAMS)}, []
    for at in range(2):
        waits.append({'kind': 'case', 'name': 'waits %d' % at, 'table': {
            'run': named(group), 'claims': {'status': 0}, 'false': {'run': named(group)}}})
    groups = [('g0', waits)] if number else [('g0', waits[:1]), ('g1', waits[1:])]
    lines = ['the build took 0.0 s']
    for name, cases in groups:
        lines += [one['name'] + ': as written' for one in cases]
        lines += ['%s: %d cases: %d as written' % (name, len(cases), len(cases)), name + ': its cases took 0.0 s']
    lines += slowest([(0, name, one['name']) for name, cases in groups for one in cases], 10)
    folders = [name + '/%d' % at for name, cases in groups for at in range(len(cases))]
    want = 'gives', 'None', lines + after(folders, 'got the other\n\ngot the other\n', [])
    setting = {'timeout': LIMIT, 'copies': 1}
    return files_of(setting, groups), want, ['2 cases that meet'], ['--workers', '2', '--out', '{root}/out'], {}


# The run of the tool.

def prepared(test):
    stand, ran = types.SimpleNamespace, test.main
    MET.clear()
    # The cut with 1 worker leaves each case alone, so nothing can come later.
    MET['wait'] = 1 if any(ALONE in text for text in sys.meta_path[0].texts.values()) else 30
    CLOCK[0] = 0.0
    test.time = stand(monotonic=lambda: CLOCK[0], sleep=None)
    odd = iter(range(1001, 1 << 30, 2))
    test.random = stand(SystemRandom=lambda: stand(randrange=lambda top: next(odd)))
    test.signals.started, test.watch.limited = Program, Limit
    test.RUN, test.check_messages, test.failing_of = 'now', lambda *_: None, lambda *_: None
    test.fetch.zig_found = lambda zig: 'zig'
    test.build.tools = lambda *_: {}
    sys.modules['dependencies'].take = lambda *_: {}
    test.build.made = lambda *_: []

    def main():
        nonlocal odd
        odd, out = iter(range(1001, 1 << 30, 2)), Path(sys.argv[sys.argv.index('--out') + 1])
        CLOCK[0] = 0.0
        # The run of a different mode left its outputs. The seeds of an earlier run that failed stay.
        shutil.rmtree(out, ignore_errors=True)
        (out / 'tmp' / 'seeds' / 'old' / 'g0').mkdir(parents=True)
        (out / 'tmp' / 'seeds' / 'old' / 'g0' / '0.txt').write_text('7\n')
        try:
            ran()
        finally:
            left(out)
    test.main = main


def left(out):
    # The build has 1 folder for the target of this machine.
    mine = next((path.parent for path in out.glob('*/*/cases')), out / 'none')
    cases, seeds, said = mine / 'cases', out / 'tmp' / 'seeds', mine / 'said.txt'
    folders = [path for path in cases.rglob('*') if path.is_dir() and not any(path.iterdir())]
    text = said.read_text(encoding='utf-8') if said.is_file() else None
    print('the folders: ' + ' '.join(sorted(path.relative_to(cases).as_posix() for path in folders)))
    print('said.txt: ' + short(text))
    print('the seeds: ' + ', '.join('%s %d' % (path.relative_to(seeds).as_posix(), len(path.read_text().split()))
                                    for path in sorted(seeds.rglob('*.txt'))))


if __name__ == '__main__':
    checks.main('test', project, CUTS, LAST + 2, checked=False, prepared=prepared)
