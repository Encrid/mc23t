# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_cases draws what the program of a case does, so it knows what the
program writes. It then draws claims, some true and some false.

ACTS     What a program does, with the steps of the script that it needs.
MOST     So many claims for a case at most. For each key, a true value and a
         false one. A case with steps also claims each of its lines, so each
         step must happen.
REFUSED  Lines that tell of a fault. If no claim names one, the case is red.
ROWS     A crash gives the whole table 1 line. A row that ends the program with
         the right status leaves the rows after it with no answer.
STOPS    Statuses of a program that somebody ended. They count only if a claim
         names the status.
several  A program sees the first file of a step last. So when it is there, the
         others are there too. COUNTED is beside the first file when the program
         has counted them.
Shape    What a case must have, so that 1 thing alone is wrong in it.
"""
import dataclasses
import re

from projects.speaker import SPLIT

ROWS = 5
REFUSED = ('Traceback (most recent call last):', 'runtime error: ', 'Assertion failed: ')
STOPS = (129, 130, 137, 143)
SPEAKER, WORDS = 'tests/speaker.py', 'tests/words.txt'
PLACED, PORT, COUNTED = 'placed.txt', 'port.txt', '.counted'


class Case:
    def __init__(self, draw):
        self.draw, self.name = draw, draw.word()
        self.acts, self.lines, self.script, self.files, self.made = [], [], [], {}, {}
        self.crash, self.status, self.signal = False, 0, draw.pick(('interrupt', 'termination'))


def line_said(case):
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
    return (['say=' + ready, 'meet=' + names[0], 'there=' + '|'.join(names), 'make=%s%s=' % (names[0], COUNTED)],
            [ready, 'met', 'there 3'], [{'wait': ready, 'put': dict.fromkeys(names, WORDS)}])


def spoil(case):
    return ['add={case}/held/' + PLACED], [], []


def bind(case):
    if 'bind={port}' in case.acts:
        return line_said(case)
    return ['bind={port}', 'make={case}/%s_%s=port {port}' % (case.draw.word(), PORT)], ['bound'], []


def make(case):
    name, text = '{case}/%s.txt' % case.draw.word(), case.draw.word()
    case.made[name] = text
    return ['make=%s=%s' % (name, text)], [], []


ACTS = (line_said, line_said, line_said, read, put, several, remove, hear, make, bind, refuse)
ROW_ACTS = (line_said, line_said, line_said, line_said, refuse)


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
    act: object = line_said
    statuses: tuple = (0,)
    claimed: str = ''
    avoided: tuple = ()
    wrong: bool = False
    named: bool = True
    crash: bool = False
    ends: bool = False


WHOLE = Shape('a table that runs to its end')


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
        found.update({'line': case.lines} if 'line' not in found or shape and not shape.wrong else {})
    return found, true, len(named) == len(refusals)


def drawn_case(draw, first, shape=None):
    case, stdin = Case(draw), []
    for kind in [line_said, first] + [draw.pick((line_said,) if shape else ACTS) for _ in range(draw.below(4))]:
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
        for kind in [line_said] + [draw.pick((line_said,) if shape else ROW_ACTS) for _ in range(draw.below(3))]:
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
