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
"""
import dataclasses
import re
import tomllib

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import HERE, draw_project
from projects.speaker import SPLIT
from projects.toml_text import toml_text

RIGHT = '%s has its right result'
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
        'testing/claims.py', 'return all(any(line == one.strip() for one in rest) for line in wanted)',
        'return set(wanted) <= {one.strip() for one in lines}', RIGHT % 'a false order'),
    'a step puts no file': ('testing/test_process.py', 'SYSTEM.rename_file(spare, located(path, values))', 'pass',
                            RIGHT % 'a step that puts a file'),
    'a row with no answer is green': ('testing/claims.py', "found = [(False, 'has no answer')] * len(rows)",
                                      "found = [(True, 'as written')] * len(rows)",
                                      RIGHT % 'a table that ends early'),
    'the next run removes the files of a red case': (
        'testing/test_files.py', 'os.replace(folder, kept)', 'cleared(folder)', 'a red case keeps its files'),
    'a step sends no signal': ('testing/test_process.py',
                               "process_signals.CALLS.send_signal(running['proc'], step['signal'])", 'pass',
                               RIGHT % 'a step that sends a signal'),
    'the run that counts the branches hides the red cases': (
        'testing/test.py', 'reports += [lambda: differed(wrong, False)]',
        'reports += [lambda: differed(wrong, False)] * args.leaks', 'the run of the branches ends with the red cases')}
TABLES, ROWS, COPIES = 5, 5, 2
REFUSED = ('Traceback (most recent call last):', 'runtime error: ', 'Assertion failed: ')
STOPS = (129, 130, 137, 143)
SPEAKER = 'tests/speaker.py'
WORDS = 'tests/words.txt'


class Case:
    def __init__(self, draw):
        self.draw, self.name = draw, draw.word()
        self.acts, self.lines, self.script, self.files, self.made = [], [], [], {}, {}
        self.crash, self.status, self.texts = False, 0, {}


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
    return ['hear=' + ready], [ready, 'heard 1'], [{'wait': ready, 'signal': 'interrupt'}]


def make(case):
    name, text = '{case}/%s.txt' % case.draw.word(), case.draw.word()
    case.made[name] = text
    return ['make=%s=%s' % (name, text)], [], []


ACTS = (say, say, say, read, put, remove, hear, make, refuse)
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
          Shape('a step that removes a file', remove), Shape('a step that sends a signal', hear),
          Shape('a red case with a file', make, wrong=True))
ENDED, WHOLE = Shape('a table that ends early', ends=True), Shape('a table that runs to its end')
CLAIMS = (*(RIGHT % shape.name for shape in (ENDED, *SHAPES)), RIGHT % 'a drawn table', RIGHT % 'a drawn case',
          'a run with a red case ends with 1', 'the run of the branches ends with the red cases',
          'a red case keeps its files')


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
    return {key: value for key, value in row.items() if value}, {case.name: bool(true and named and ended)}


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


def holds(draw, world):
    project, wanted, text = draw_project(draw.inner('project'), languages=draw.some(LANGUAGES, 1)[:1]), {}, ''
    every = [(ENDED.name, *drawn_table(draw, ENDED))] + [('a drawn table', *drawn_table(draw)) for _ in range(TABLES)]
    every += [(shape.name, *drawn_case(draw, shape.act, shape)) for shape in SHAPES]
    every += [('a drawn case', *drawn_case(draw, act)) for act in ACTS]
    shapes = {name: shape for shape, _, results in every for name in results}
    for _, case, results in every:
        wanted.update(results)
        text += toml_text({'case': [case]}) + '\n'
    speaker = (HERE / 'tests' / 'projects' / 'speaker.py').read_text(encoding='utf-8')
    root = world.folder('project', project.changed(more=(
        ('tests/cases/drawn.toml', text), (SPEAKER, speaker), (WORDS, 'the words'))))
    said = world.run(root, 'test', '--group', 'drawn')
    results = {name: how for name, _, how in (line.partition(': ') for line in said.lines()) if name in wanted}
    wrong = ['%s: %s must be %s: %s' % (
        RIGHT % shapes[name], name, 'green' if green else 'red', results.get(name, 'no line'))
             for name, green in wanted.items() if name not in results or (results[name] == 'as written') != green]
    claim(not wrong, *wrong[:-1], *('%s\n%s\n%s' % (one, said.text[-6000:], root) for one in wrong[-1:]))
    claim(said.status == (not all(wanted.values())), 'a run with a red case ends with 1: %d: %s' % (
        said.status, said.text[-3000:]))
    stay(root, wanted, world.run(root, 'test', '--group', 'drawn'), text)
    counted(wanted, world.run(root, 'test', '--group', 'drawn', '--branches', '--unmeasured'))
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
