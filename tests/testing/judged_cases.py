# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""judged_cases: a case does each step that it states, and it is green exactly
if its program ran to its end and each claim is true.

The rule draws what a program does, and so it knows what the program writes. It
then draws claims, some true and some false. A model of a few lines gives the
result, and `test` must give the same one for each case and each row.

ACTS     What a program does, with the steps of the script that it needs.
CLAIMS   For each key, a true value and a false one. A case with steps also claims
         each of its lines, so each step must happen.
REFUSED  Lines that tell of a fault. If no claim names one, the case is red.
ROWS     A crash gives the whole table 1 line. A row that ends the program with
         the right status leaves the rows after it with no answer.
counted  The run that counts the branches judges the cases too, and ends with the
         same red ones.
stay     A red case keeps its files, and also those of its last red run.
STOPS    Statuses of a program that somebody ended. They count only if a claim
         names the status.
"""
import re
import tomllib

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import HERE, draw_project
from projects.speaker import SPLIT
from projects.toml_text import toml_text

GREEN, RED = 'must be red: as written', 'must be green: '
FAULTS = {
    'a crash is not seen': ('testing/claims.py', 'elif crashed_unstated(claim, code, said):', 'elif False:', GREEN),
    'a program that somebody ended is green': (
        'testing/claims.py', 'return code in KILLED or', 'return False and', GREEN),
    'the claim of the status of such a program stops the tool': (
        'testing/claims.py', "holds(asked, code, '', {})", "holds(asked, [], code, '', {})", 'no line'),
    'a refusal that no claim names is green': (
        'testing/claims.py', "if match and not any(", "if False and not any(", GREEN),
    'a false order is green': (
        'testing/claims.py', 'return all(any(line == one.strip() for one in rest) for line in wanted)',
        'return set(wanted) <= {one.strip() for one in lines}', GREEN),
    'a step puts no file': ('testing/test_process.py', 'SYSTEM.rename_file(spare, located(path, values))', 'pass', RED),
    'a row with no answer is green': ('testing/claims.py', "found = [(False, 'has no answer')] * len(rows)",
                                      "found = [(True, 'as written')] * len(rows)", GREEN),
    'the next run removes the files of a red case': (
        'testing/test_files.py', 'os.replace(folder, kept)', 'cleared(folder)', 'are gone'),
    'a step sends no signal': ('testing/test_process.py',
                               "process_signals.CALLS.send_signal(running['proc'], step['signal'])", 'pass', RED),
    'the run that counts the branches hides the red cases': (
        'testing/test.py', 'reports += [lambda: differed(wrong, False)]',
        'reports += [lambda: differed(wrong, False)] * args.leaks', 'does not end with the red cases')}
CASES, ROWS = 24, 5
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


CLAIMS = 3


def drawn_claims(case):
    kinds, found, true = claims_of(case), {}, True
    for key in case.draw.order(kinds)[:1 + case.draw.below(CLAIMS)]:
        wrong = case.draw.happens(6)
        found[key], true = kinds[key][wrong], true and not wrong
    refusals = [line for line in case.lines if line.startswith(REFUSED)]
    named = [line for line in refusals if not case.draw.happens(4)]
    if named:
        found['refused'] = named
    if case.script:
        found.setdefault('line', case.lines)
    return found, true, len(named) == len(refusals)


def drawn_case(draw, first):
    case, stdin = Case(draw), []
    for kind in [say, first] + [draw.pick(ACTS) for _ in range(draw.below(4))]:
        acts, lines, script = kind(case)
        case.acts, case.lines, case.script = case.acts + acts, case.lines + lines, case.script + script
    for _ in range(draw.below(3)):
        stdin.append(draw.word())
        case.acts, case.lines = case.acts + ['read'], case.lines + ['read ' + stdin[-1]]
    case.crash = draw.happens(6)
    case.status = None if case.crash else draw.pick((0, 0, 0, 1, 3, 77, 255) + STOPS[:1 + draw.below(4)])
    claims, true, named = drawn_claims(case)
    ended = not case.crash and (case.status not in STOPS or 'status' in claims or 'status_not' in claims)
    row = {'name': case.name, 'run': ['{python}', '{root}/' + SPEAKER, *case.acts,
                                      'crash' if case.crash else 'end=%d' % case.status, 'say=never'],
           'script': case.script, 'files': case.files, 'stdin': ''.join(line + '\n' for line in stdin),
           'claims': claims,
           'false': {'run': ['{python}', '-c', 'print()']}}
    return {key: value for key, value in row.items() if value}, {case.name: bool(true and named and ended)}


def drawn_table(draw):
    rows, wanted, whole, lost, crash = [], {}, True, False, False
    for _ in range(ROWS):
        case = Case(draw)
        for kind in [say] + [draw.pick(ROW_ACTS) for _ in range(draw.below(3))]:
            acts, lines, _ = kind(case)
            case.acts, case.lines = case.acts + acts, case.lines + lines
        case.status, stop = None, draw.pick([''] * 14 + ['crash', 'end=0'])
        claims, true, named = drawn_claims(case)
        refused = any(line.startswith(REFUSED) for line in case.lines)
        whole = whole and (lost or (not refused if stop else named))
        crash, lost = crash or stop == 'crash' and not lost, lost or bool(stop)
        wanted[case.name] = true and not lost
        rows.append({'name': case.name, 'in': SPLIT.join(case.acts + [stop] * bool(stop)), 'claims': claims,
                     'false': 'say=' + draw.word()})
    status = draw.pick((0, 0, 1))
    right, name = whole and not crash and (lost or status == 0), draw.word()
    return ({'name': name, 'run': ['{python}', '{root}/' + SPEAKER, 'rows', str(status)],
             'claims': {'status': 0},
             'rows': rows}, {name: False} if crash else {row: right and good for row, good in wanted.items()})


def holds(draw, world):
    project, wanted, text = draw_project(draw.inner('project'), languages=draw.some(LANGUAGES, 1)[:1]), {}, ''
    for number in range(CASES):
        case, results = drawn_table(draw) if number < 6 else drawn_case(draw, ACTS[number % len(ACTS)])
        wanted.update(results)
        text += toml_text({'case': [case]}) + '\n'
    speaker = (HERE / 'tests' / 'projects' / 'speaker.py').read_text(encoding='utf-8')
    root = world.folder('project', project.changed(more=(
        ('tests/cases/drawn.toml', text), (SPEAKER, speaker), (WORDS, 'the words'))))
    said = world.run(root, 'test', '--group', 'drawn')
    results = {name: how for name, _, how in (line.partition(': ') for line in said.lines()) if name in wanted}
    wrong = ['%s must be %s: %s' % (name, 'green' if green else 'red', results.get(name, 'no line'))
             for name, green in wanted.items() if name not in results or (results[name] == 'as written') != green]
    claim(not wrong, '%s\n%s\n%s' % (' / '.join(wrong), said.text[-6000:], root))
    claim(said.status == (not all(wanted.values())), 'the run ended with %d: %s' % (said.status, said.text[-3000:]))
    stay(root, wanted, world.run(root, 'test', '--group', 'drawn'), text)
    counted(wanted, world.run(root, 'test', '--group', 'drawn', '--branches', '--unmeasured'))
    return repr(sorted(wanted.items()))


def counted(wanted, said):
    named = {name for name in re.findall(r'\w+', said.text.rpartition('not as written: ')[2]) if name in wanted}
    red = {name for name, green in wanted.items() if not green}
    claim(named == red and (said.status or not red), 'the run of the branches does not end with the red cases %s: %s'
          % (sorted(red ^ named), said.text[-3000:]))


def stay(root, wanted, said, text):
    for case in tomllib.loads(text)['case']:
        for act in [] if wanted.get(case['name'], True) else case['run']:
            name = act.partition('=')[2].partition('=')[0].rpartition('/')[2]
            claim(not act.startswith('make=') or len(list((root / 'build').rglob(name))) == 2,
                  'the files of the red case %s are gone: %s' % (case['name'], said.text[-2000:]))
