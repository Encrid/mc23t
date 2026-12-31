# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""judged_cases: a case does each step that it states, and it is green exactly
if its program ran to its end and each claim is true.

The rule draws what a program does, and so it knows what the program writes. It
then draws claims, some true and some false. A model of a few lines gives the
result, and `test` must give the same one for each case and each row.

ACTS     What a program does, with the steps of the script that it needs.
MOST     So many claims for a case at most. For each key, a true value and a false one. A case with steps also claims
         each of its lines, so each step must happen.
REFUSED  Lines that tell of a fault. If no claim names one, the case is red.
ROWS     A crash gives the whole table 1 line. A row that ends the program with
         the right status leaves the rows after it with no answer.
SHAPES   A fault is noticed only in a case where nothing else is wrong. So each seed
         has 1 case of each shape, and a table with 1 row that ends the program.
counted  The run that counts the branches judges the cases too, and ends with the
         same red ones.
stay     A red case keeps its files, and also those of its last red run.
STOPS    Statuses of a program that somebody ended. They count only if a claim
         names the status.
several  A program sees the first file of a step last. So when it is there, the
         others are there too.
others   Cases of another system or target, and 1 that needs what the store of
         this rule lacks. They must not run, and the last lines name each one.
drawn_ones
         A fault breaks 1 claim, so its run has only the cases of that shape.
LIMIT    The seconds of a case in the run of a fault. A fault that makes a program
         wait for ever then costs less.
repeated A case that is right only 1 time in a folder. So 1 of its copies is right,
         and a run of rounds is red in its second round.
held     Windows cannot put a file in the place of one that a program holds. The
         run must then stop and name the file. Linux can.
"""
import dataclasses
import re
import sys
import tomllib

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import HERE, draw_project, files_of
from projects.speaker import SPLIT
from projects.toml_text import toml_text

RIGHT, PORTS = '%s has its right result', 'each run of a case has a port of its own'
OTHERS, HELD = 'the last lines name each case that does not run here', 'a run names the file that a program holds'
SLOWEST = 'a run names its 10 slowest cases in their order'
COUNTS, ROUNDS = 'a red case tells how many of its copies are bad', 'a run of rounds ends at its first red round'
THEIRS, NO_GROUP = 'a group with no case for this machine is told and not red', 'a group that no file has is red'
WINDOWS = sys.platform == 'win32'
FAULTS = {
    'a crash is not seen': ('testing/claims.py', 'elif crashed_unstated(claim, code, said):', 'elif False:',
                            RIGHT % 'a crash'),
    'a program that somebody ended is green': (
        'testing/claims.py', 'return code in KILLED or', 'return False and', RIGHT % 'a stop that no claim names'),
    'the claim of the status of such a program stops the tool': (
        'testing/claims.py', "holds(asked, code, '', {})", "holds(asked, [], code, '', {})",
        RIGHT % 'a stop that a claim names'),
    'a refusal that no claim names is green': (
        'testing/claims.py', "if match and not any(", "if False and not any(",
        RIGHT % 'a refusal that no claim names'),
    'a false order is green': (
        'core/stated_claims.py', 'return all(any(line == one.strip() for one in rest) for line in wanted)',
        'return set(wanted) <= {one.strip() for one in lines}', RIGHT % 'a false order'),
    'a step puts no file': ('testing/test_process.py', "swapped(spare, located(path, values), values['case'])", 'pass',
                            RIGHT % 'a step that puts a file'),
    'a row with no answer is green': ('testing/claims.py', "found = [(False, 'has no answer')] * len(rows)",
                                      "found = [(True, 'as written')] * len(rows)",
                                      RIGHT % 'a table that ends early'),
    'the next run removes the files of a red case': (
        'testing/test_files.py', 'put_whole(folder, kept)', 'cleared(folder)', 'a red case keeps its files'),
    'the first file of a step comes first': (
        'testing/test_process.py', 'for spare, path, _ in reversed(spares):',
        'for spare, path, _ in (time.sleep(number) or one for number, one in enumerate(spares)):',
        RIGHT % 'a step that puts several files'),
    'a case can change the output of the build': (
        'testing/claims.py', 'if mine[WROTE]:', 'if False:', RIGHT % 'a case that writes into a built file'),
    'the output stays open': (
        'testing/test_process.py', "            running['proc'].stdout.close()\n", '            pass\n',
        RIGHT % 'a step that closes the output'),
    'a program keeps its text back': (
        'testing/test_process.py', "PYTHONUNBUFFERED='1'", "PYTHONUNBUFFERED=''", RIGHT % 'a case that flushes nothing'),
    'the input goes in before an answer is read': (
        'testing/test_process.py', '        feed.start()\n', '        feed.run()\n        feed.start()\n',
        RIGHT % 'a case with a long answer'),
    'the count of the bad copies is wrong': (
        'testing/test_runner.py', '% (len(bad), copies) if copies > 1', '% (copies, copies) if copies > 1', COUNTS),
    'a red round does not end the run': (
        'testing/test.py', '        differed(wrong, args.broken)\n        lone_told()\n',
        '        lone_told()\n    differed(wrong, args.broken)\n', ROUNDS),
    'a step makes no pause': (
        'testing/test_process.py', "time.sleep(step['pause'])", 'pass', RIGHT % 'a step that pauses'),
    'the command starts before its helper is ready': (
        'testing/case_runs.py', "waited(beside, expand(helper['wait'], mine))", 'pass', RIGHT % 'a case with a helper'),
    'a script that never ran is green': (
        'testing/case_runs.py', "mine[UNHEARD]['script'] = scripted(", "mine[UNHEARD]['none'] = scripted(",
        RIGHT % 'a step that waits for nothing'),
    'a helper that is never ready is green': (
        'testing/case_runs.py', "mine[UNHEARD]['helper'] = None if", "mine[UNHEARD]['helper'] = None if True or",
        RIGHT % 'a helper that writes nothing'),
    'all runs of a case have 1 port': (
        'testing/case_runs.py', "mine['port'] = free_port()", "mine['port'] = 45123", PORTS),
    'a group of another system is red': (
        'testing/cases.py', 'known = here | {group for group, _ in LEFT_OUT}', 'known = here', THEIRS),
    'a group can have any name': ('testing/cases.py', '        if name not in known:', '        if False:', NO_GROUP),
    'the cases of another system run': (
        'testing/cases.py', "if 'systems' not in case or here & set(case['systems'])]", ']', OTHERS),
    'a step sends no signal': ('testing/test_process.py',
                               "process_signals.CALLS.send_signal(running['proc'], step['signal'])", 'pass',
                               RIGHT % 'a step that sends a signal'),
    'nobody names a case that lacks something': ('testing/cases.py', 'LEFT_OUT[group, 1] = ', 'lost = ', OTHERS),
    'the run that counts the branches hides the red cases': (
        'testing/test.py', 'reports += [left_told, lambda: differed(wrong, False)]', 'reports += [left_told]',
        'the run of the branches ends with the red cases')}
FAULTS |= {
    'a held file stops the tool with its own error': (
        'testing/test_process.py', 'except PermissionError:', 'except KeyError:', HELD)} if WINDOWS else {}
TABLES, ROWS, COPIES, LIMIT = 5, 5, 2, 10
STORES = {'no_llvm': ('archives', 'llvm')}
REFUSED = ('Traceback (most recent call last):', 'runtime error: ', 'Assertion failed: ')
STOPS = (129, 130, 137, 143)
SPEAKER, SETTINGS = 'tests/speaker.py', '.toolchain/project.toml'
WORDS = 'tests/words.txt'
PLACED, PORT, ARTIFACTS = 'placed.txt', 'port.txt', '.toolchain/config/artifacts.toml'
PLACING = '\n[[artifact]]\nname = "%s"\nkind = "file"\nsources = ["%s"]\n' % (PLACED, WORDS)
SYSTEMS = [['windows', 'x86_64-windows-gnu', 'aarch64-windows-gnu'], ['posix', 'x86_64-linux-gnu', 'aarch64-linux-gnu']]


class Case:
    def __init__(self, draw):
        self.draw, self.name = draw, draw.word()
        self.acts, self.lines, self.script, self.files, self.made = [], [], [], {}, {}
        self.crash, self.status, self.signal = False, 0, draw.pick(('interrupt', 'termination'))


def say(case):
    text = '%s %d.%d' % (case.draw.word(), case.draw.below(90), 1 + case.draw.below(9))
    return ['say=' + text], [text], []


def refuse(case):
    text = case.draw.pick(REFUSED) + case.draw.word()
    return ['say=' + text], [text], []


def read(case):
    text = case.draw.word()
    return ['read'], ['read ' + text], [{'type': text}]


def put(case):
    ready, name = case.draw.word(), '{case}/%s.txt' % case.draw.word()
    return (['say=' + ready, 'read', 'show=' + name], [ready, 'read ' + ready, 'shown the words'],
            [{'wait': ready, 'put': {name: WORDS}, 'type': ready}])


def remove(case):
    ready, name = case.draw.word(), '{case}/%s.txt' % case.draw.word()
    case.files[name] = 'old ' + ready
    return (['show=' + name, 'say=' + ready, 'read', 'show=' + name],
            ['shown old ' + ready, ready, 'read ' + ready, 'no file'],
            [{'wait': ready, 'remove': [name], 'type': ready}])


def hear(case):
    ready = case.draw.word()
    return ['hear=' + ready], [ready, 'heard ' + case.signal], [{'wait': ready, 'signal': case.signal}]


def several(case):
    ready, names = case.draw.word(), ['{case}/%s.txt' % case.draw.word() for _ in range(3)]
    return (['say=' + ready, 'meet=' + names[0], 'there=' + '|'.join(names)],
            [ready, 'met', 'there 3'], [{'wait': ready, 'put': dict.fromkeys(names, WORDS)}])


def spoil(case):
    return ['add={case}/held/' + PLACED], [], []


def bind(case):
    if 'bind={port}' in case.acts:
        return say(case)
    return ['bind={port}', 'make={case}/%s_%s=port {port}' % (case.draw.word(), PORT)], ['bound'], []


def make(case):
    name, text = '{case}/%s.txt' % case.draw.word(), case.draw.word()
    case.made[name] = text
    return ['make=%s=%s' % (name, text)], [], []


ACTS = (say, say, say, read, put, several, remove, hear, make, bind, refuse)
ROW_ACTS = (say, say, say, say, refuse)


def far(line, by):
    name, _, number = line.rpartition(' ')
    return {'line': '%s %.2f' % (name, float(number) + by), 'absolute': 0.1}


def claims_of(case):
    lines, status = case.lines, case.status
    one, other = case.draw.pick(lines), case.draw.word()
    numbers = [line for line in lines if re.fullmatch(r'\S+ \d+\.\d', line)]
    two = sorted(case.draw.order(range(len(set(lines))))[:2])
    pair = [list(dict.fromkeys(lines))[at] for at in two] if len(set(lines)) == len(lines) else []
    found = {'line': ([one], [one + ' ' + other]), 'has': ([one[1:]], [other]), 'lacks': ([other], [one[:-1]]),
             'matches': (['(?m)^%s$' % re.escape(one)], [re.escape(other)]), 'matches_not': ([other], [re.escape(one)])}
    if numbers:
        number = case.draw.pick(numbers)
        found['near'] = [far(number, 0.05)], [far(number, 0.25)]
    if len(pair) == 2:
        found['order'] = pair, pair[::-1]
    if status is not None:
        found.update({'status': (status, status + 1), 'status_not': (status + 1, status)})
        if case.made:
            name = case.draw.pick(case.made)
            found['files'] = {name: case.made[name]}, {name: other}
    return found


MOST = 3
AIMED = {'a red case keeps its files': 'a red case with a file',
         'the run of the branches ends with the red cases': 'a red case with a file', PORTS: 'a case with a port',
         OTHERS: 'a crash'}


def broken_by(claims):
    key, value = next(iter(claims.items()))
    one = next(iter(value)) if isinstance(value, (list, dict)) else value
    return key if key == 'order' else '%s %s' % (key, one['line'] if key == 'near' else one)


@dataclasses.dataclass(frozen=True)
class Shape:
    name: str
    act: object = say
    statuses: tuple = (0,)
    claimed: str = ''
    avoided: tuple = ()
    wrong: bool = False
    named: bool = True
    crash: bool = False
    ends: bool = False


SHAPES = (Shape('a crash', crash=True),
          Shape('a stop that no claim names', statuses=STOPS, avoided=('status', 'status_not')),
          Shape('a stop that a claim names', statuses=STOPS, claimed='status'),
          Shape('a refusal that no claim names', refuse, named=False),
          Shape('a false order', claimed='order', wrong=True), Shape('a step that puts a file', put),
          Shape('a step that puts several files', several), Shape('a case with a port', bind),
          Shape('a case that writes into a built file', spoil),
          Shape('a step that removes a file', remove), Shape('a step that sends a signal', hear),
          Shape('a red case with a file', make, wrong=True))
ENDED, WHOLE = Shape('a table that ends early', ends=True), Shape('a table that runs to its end')
STATED = HANGS, IGNORES, CUTS, PAUSES, MUTES, LONG, RAW, HELPS, WAITS, SILENT = (
    'a step that hangs up', 'a case that ignores the interrupt', 'a step that closes the output', 'a step that pauses',
    'a case that flushes nothing', 'a case with a long answer', 'an output that is no text', 'a case with a helper',
    'a step that waits for nothing', 'a helper that writes nothing')
CLAIMS = (*(RIGHT % name for name in STATED), *(RIGHT % shape.name for shape in (ENDED, *SHAPES)),
          RIGHT % 'a drawn table', RIGHT % 'a drawn case', 'a run with a red case ends with 1',
          'the run of the branches ends with the red cases', 'a red case keeps its files',
          PORTS, OTHERS, HELD, SLOWEST, COUNTS, ROUNDS, THEIRS, NO_GROUP)


def keys_of(case, kinds, shape):
    keys = case.draw.order(kinds)
    if shape:
        keys = [key for key in keys if key == shape.claimed] + [
            key for key in keys if key not in (shape.claimed, *shape.avoided)]
    return keys[:1 + case.draw.below(MOST)]


def drawn_claims(case, shape):
    kinds, found, true = claims_of(case), {}, True
    for at, key in enumerate(keys_of(case, kinds, shape)):
        wrong = shape.wrong and not at if shape else case.draw.happens(6)
        found[key], true = kinds[key][wrong], true and not wrong
    refusals = [line for line in case.lines if line.startswith(REFUSED)]
    named = [line for line in refusals if (shape.named if shape else not case.draw.happens(4))]
    if named:
        found['refused'] = named
    if case.script:
        found.setdefault('line', case.lines)
        found.update({'line': case.lines} if shape and not shape.wrong else {})
    return found, true, len(named) == len(refusals)


def drawn_case(draw, first, shape=None):
    case, stdin = Case(draw), []
    for kind in [say, first] + [draw.pick((say,) if shape else ACTS) for _ in range(draw.below(4))]:
        acts, lines, script = kind(case)
        case.acts, case.lines, case.script = case.acts + acts, case.lines + lines, case.script + script
    for _ in range(draw.below(3)):
        stdin.append(draw.word())
        case.acts, case.lines = case.acts + ['read'], case.lines + ['read ' + stdin[-1]]
    case.crash = shape.crash if shape else draw.happens(6)
    statuses = shape.statuses if shape else (0, 0, 0, 1, 3, 77, 255) + STOPS[:1 + draw.below(4)]
    case.status = None if case.crash else draw.pick(statuses)
    claims, true, named = drawn_claims(case, shape)
    ended = not case.crash and (case.status not in STOPS or 'status' in claims or 'status_not' in claims)
    row = {'name': case.name, 'run': ['{python}', '{root}/' + SPEAKER, *case.acts,
                                      'crash' if case.crash else 'end=%d' % case.status, 'say=never'],
           'script': case.script, 'files': case.files, 'stdin': ''.join(line + '\n' for line in stdin),
           'claims': claims, 'process': 'command',
           'false': {'run': ['{python}', '-c', 'print()'], 'breaks': broken_by(claims)}}
    spoils = any(act.startswith('add=') for act in case.acts)
    if spoils:
        row['folders'] = {'{case}/held': [PLACED]}
    return {key: value for key, value in row.items() if value}, {
        case.name: bool(true and named and ended and not spoils)}


def drawn_table(draw, shape=None):
    rows, wanted, whole, lost, crash = [], {}, True, False, False
    last = draw.below(ROWS - 1) if shape and shape.ends else ROWS
    for at in range(ROWS):
        case = Case(draw)
        for kind in [say] + [draw.pick((say,) if shape else ROW_ACTS) for _ in range(draw.below(3))]:
            acts, lines, _ = kind(case)
            case.acts, case.lines = case.acts + acts, case.lines + lines
        case.status = None
        stop = 'end=0' if at == last else '' if shape else draw.pick([''] * 14 + ['crash', 'end=0'])
        claims, true, named = drawn_claims(case, shape)
        refused = any(line.startswith(REFUSED) for line in case.lines)
        whole = whole and (lost or (not refused if stop else named))
        crash, lost = crash or stop == 'crash' and not lost, lost or bool(stop)
        wanted[case.name] = true and not lost
        rows.append({'name': case.name, 'in': SPLIT.join(case.acts + [stop] * bool(stop)), 'claims': claims,
                     'false': {'in': 'say=' + draw.word(), 'breaks': broken_by(claims)}})
    status = draw.pick((0, 0, 1))
    right, name = whole and not crash and (lost or status == 0), draw.word()
    return ({'name': name, 'run': ['{python}', '{root}/' + SPEAKER, 'rows', str(status)],
             'claims': {'status': 0},
             'rows': rows}, {name: False} if crash else {row: right and good for row, good in wanted.items()})


def stated_cases(draw):
    ready, word = draw.word(), draw.word()
    one = {'wait': ready}
    yield HANGS, ['say=' + word, 'hear=' + ready, 'say=never'], {
        'status': 0, 'line': [word, ready, 'heard hang-up'], 'lacks': ['never']}, {
        'script': [{**one, 'signal': 'hang-up'}]}
    yield IGNORES, ['quiet=' + ready], {'line': ['heard nothing']}, {
        'script': [{**one, 'signal': 'interrupt'}], 'ignore': ['interrupt']}
    yield CUTS, ['cut=' + ready], {'status': 3}, {'script': [{**one, 'close': 'output'}]}
    yield PAUSES, ['timed=' + ready], {'line': ['late']}, {'script': [one, {'pause': 2}, {'type': word}]}
    yield MUTES, ['mute=' + ready, 'read'], {'line': [ready, 'read ' + word]}, {'script': [{**one, 'type': word}]}
    yield LONG, ['long=300', 'say=' + word, 'read'], {'line': [word, 'read ' + word]}, {'stdin': word + '\n'}
    yield RAW, ['raw=61ff62'], {'line': ['a\ufffdb']}, {}
    yield HELPS, ['show={case}/made.txt'], {'line': ['shown ' + word]}, {'helper': {
        'run': ['{python}', '{root}/' + SPEAKER, 'nap=1', 'make={case}/made.txt=' + word, 'say=' + ready, 'read'],
        'wait': ready, 'stdin': word + '\n', 'claims': {'status': 0, 'line': ['read ' + word]}}}
    yield WAITS, ['say=' + word], {'status': 0, 'line': [word]}, {'script': [one, {'type': word}]}
    yield SILENT, ['say=' + word], {'status': 0, 'line': [word]}, {'helper': {
        'run': ['{python}', '{root}/' + SPEAKER, 'say=' + word], 'wait': ready}}


def stated_ones(draw):
    for shape, acts, claims, more in stated_cases(draw):
        name = draw.word()
        yield shape, {'name': name, 'run': ['{python}', '{root}/' + SPEAKER, *acts], 'claims': claims, **more,
                      'process': 'command', 'false': {
                          'run': ['{python}', '-c', 'print()'], 'breaks': broken_by(claims)}}, {name: shape not in (WAITS, SILENT)}


def here_or_else(draw, every):
    mine, theirs = SYSTEMS if WINDOWS else SYSTEMS[::-1]
    for _, case, _ in every:
        if draw.happens(4):
            case['systems'] = [mine[0], *draw.some(theirs, 1)]
    others = [drawn_case(draw, say)[0] for _ in range(2)]
    for case, systems in zip(others, (theirs[:1], theirs[1:])):
        case['systems'] = systems
    others.append(dict(drawn_case(draw, say)[0], needs=[draw.pick(('llvm', 'sanitize'))]))
    return others


def ports(root, count):
    found = [path.read_text(encoding='utf-8') for path in (root / 'build').rglob('*_' + PORT)]
    claim(len(set(found)) == len(found) == COPIES * count, '%s: %s' % (PORTS, sorted(found)))


def held(draw, world, root):
    ready, name = draw.word(), draw.word()
    path = '{case}/%s.txt' % name
    case = {'name': name, 'run': ['{python}', '{root}/' + SPEAKER, 'hold=' + path, 'say=' + ready, 'read'],
            'files': {path: 'old'}, 'script': [{'wait': ready, 'put': {path: WORDS}, 'type': ready}],
            'claims': {'line': ['read ' + ready]}, 'process': 'command',
            'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line read ' + ready}}
    (root / 'tests/cases/held.toml').write_text(toml_text({'case': [case]}), encoding='utf-8')
    said = world.run(root, 'test', '--group', 'held')
    words = '/%s.txt, and a program holds that file' % name if WINDOWS else name + ': as written'
    claim(words in said.text and (said.status != 0) == WINDOWS and 'Traceback' not in said.text,
          '%s: %d: %s' % (HELD, said.status, said.text[-2000:]))


def repeated(draw, world, root):
    count, name = 2 + draw.below(4), draw.word()
    for group, claimed, words, wanted in (
            ('copied', COUNTS, ('--copies', count), 'in %d of %d copies' % (count - 1, count)),
            ('rounds', ROUNDS, ('--copies', 1, '--rounds', count + 1), 'round 2 of %d' % (count + 1))):
        if world.aimed not in ('', claimed):
            continue
        case = {'name': name, 'run': ['{python}', '{root}/' + SPEAKER, 'first={root}/%s.txt' % group],
                'claims': {'line': ['first']}, 'process': 'command',
                'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line first'}}
        (root / 'tests' / 'cases' / (group + '.toml')).write_text(toml_text({'case': [case]}), encoding='utf-8')
        said = world.run(root, 'test', '--group', group, *map(str, words))
        claim(said.status != 0 and wanted in said.text and 'round 3 of' not in said.text, '%s: not %s: %d: %s' % (
            claimed, wanted, said.status, said.text[-2000:]))


def elsewhere(draw, world, root):
    theirs, name = (SYSTEMS if WINDOWS else SYSTEMS[::-1])[1], draw.word()
    case = {'name': name, 'run': ['{python}', '-c', "print('here')"], 'claims': {'line': ['here']}, 'process': 'command',
            'systems': theirs[:1], 'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}}
    (root / 'tests' / 'cases' / 'theirs.toml').write_text(toml_text({'case': [case]}), encoding='utf-8')
    for words in ((), ('--break',), ('--leaks', '--branches')) if world.aimed != NO_GROUP else ():
        said = world.run(root, 'test', '--group', 'theirs', *words)
        claim(said.status == 0 and 'did not run: theirs: ' in said.text and name in said.text, '%s: %s: %d: %s' % (
            THEIRS, words, said.status, said.text[-2000:]))
    said = world.run(root, 'test', '--group', 'theirs', '--group', name)
    claim(said.status == 1 and 'no case group ' + name in said.text, '%s: %d: %s' % (
        NO_GROUP, said.status, said.text[-2000:]))


def drawn_ones(draw, aimed):
    every = [(ENDED.name, *drawn_table(draw, ENDED))] + [('a drawn table', *drawn_table(draw)) for _ in range(TABLES)]
    every += [(shape.name, *drawn_case(draw, shape.act, shape)) for shape in SHAPES]
    every += [('a drawn case', *drawn_case(draw, act)) for act in ACTS]
    every += stated_ones(draw)
    shape = AIMED.get(aimed, aimed.removesuffix(RIGHT % ''))
    return [one for one in every if one[0] == shape] or every


def named_ones(others, said):
    names = {case['name'] for case in others}
    tail = said.text.rpartition(' slowest cases:\n')[2]
    told = {name.partition(' (')[0] for line in tail.split('\n') if line.startswith('did not run: ')
            for name in line.rpartition(': ')[2].split(', ')}
    claim(told == names and not names & {line.partition(': ')[0] for line in said.lines()},
          '%s: not %s, and it names %s: %s' % (OTHERS, sorted(names), sorted(told), said.text[-2000:]))
    took = [float(line.split()[0]) for line in said.text.partition(' slowest cases:\n')[2].split('\n')
            if re.match(r'  \d', line)]
    claim(took == sorted(took, reverse=True) and 0 < len(took) <= 10, '%s: %s' % (SLOWEST, took))


def judged(root, said, wanted, shapes):
    results = {name: how for name, _, how in (line.partition(': ') for line in said.lines()) if name in wanted}
    wrong = ['%s: %s must be %s: %s' % (
        RIGHT % shapes[name], name, 'green' if green else 'red', results.get(name, 'no line'))
             for name, green in wanted.items() if name not in results or (results[name] == 'as written') != green]
    claim(not wrong, *wrong[:-1], *('%s\n%s\n%s' % (one, said.text[-6000:], root) for one in wrong[-1:]))
    claim(said.status == (not all(wanted.values())), 'a run with a red case ends with 1: %d: %s' % (
        said.status, said.text[-3000:]))


def holds(draw, world):
    world.tools = world.tools.with_store('no_llvm')
    project, wanted, text = draw_project(draw.inner('project'), languages=draw.some(LANGUAGES, 1)[:1]), {}, ''
    every = drawn_ones(draw, world.aimed)
    shapes, others = {name: shape for shape, _, results in every for name in results}, here_or_else(draw, every)
    for _, case, results in every:
        wanted.update(results)
        text += toml_text({'case': [case]}) + '\n'
    text += toml_text({'case': others})
    speaker = (HERE / 'tests' / 'projects' / 'speaker.py').read_text(encoding='utf-8')
    settings = files_of(project)[SETTINGS].replace('timeout = 60', 'timeout = %d' % (LIMIT if world.aimed else 60))
    root = world.folder('project', project.changed(more=(
        (SETTINGS, settings), ('tests/cases/drawn.toml', text), (SPEAKER, speaker), (WORDS, 'the words'),
        (ARTIFACTS, files_of(project)[ARTIFACTS] + PLACING))))
    keeps, branches = list(AIMED)[:2]
    if world.aimed not in (HELD, COUNTS, ROUNDS, THEIRS, NO_GROUP, branches):
        said = world.run(root, 'test', '--group', 'drawn')
        if world.aimed in ('', PORTS):
            ports(root, sum('bind={port}' in case.get('run', ()) for _, case, _ in every))
        judged(root, said, wanted, shapes)
        named_ones(others, said)
    if world.aimed in ('', keeps):
        stay(root, wanted, world.run(root, 'test', '--group', 'drawn'), text)
    if world.aimed in ('', branches):
        counted(wanted, world.run(root, 'test', '--group', 'drawn', '--branches', '--unmeasured'))
    if world.aimed in ('', COUNTS, ROUNDS):
        repeated(draw, world, root)
    if world.aimed in ('', THEIRS, NO_GROUP):
        elsewhere(draw.inner('theirs'), world, root)
    if world.aimed in ('', HELD):
        held(draw, world, root)
    return repr(sorted(wanted.items()))


def counted(wanted, said):
    named = {name for name in re.findall(r'\w+', said.text.rpartition('not as written: ')[2]) if name in wanted}
    red = {name for name, green in wanted.items() if not green}
    claim(named == red and (said.status or not red), 'the run of the branches ends with the red cases: not %s: %s'
          % (sorted(red ^ named), said.text[-3000:]))


def stay(root, wanted, said, text):
    for case in tomllib.loads(text)['case']:
        for act in [] if wanted.get(case['name'], True) else case['run']:
            name = act.partition('=')[2].partition('=')[0].rpartition('/')[2]
            claim(not act.startswith('make=') or len(list((root / 'build').rglob(name))) == 2 * COPIES,
                  'a red case keeps its files: not %s: %s' % (case['name'], said.text[-2000:]))
