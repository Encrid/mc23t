# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import argparse
import contextlib
import fnmatch
import io
import re
import sys
from pathlib import Path

MASK = (1 << 64) - 1
INPUTS = 12
TAKES = ('malloc', 'calloc', 'aligned_alloc', 'strdup', 'strndup')
NAMES = ('f0', 'f1', 'f2', 'f3', 'malloc', 'free')
KINDS = ('k0', 'k1', 'k2', 'f1')
FIELDS = ('part', 'pad')
BASES = ('char', 'struct sheet', 'void', 'int', 'const char')
QUALIFIERS = ('', ' const', ' restrict', ' __restrict', ' const volatile', ' __restrict__')
PLAIN = ('int', 'struct sheet', 'long long', 'const int', 'unsigned')
ENTRY_PATHS = ('tests/cases/a.toml', 'tests/cases/*.toml', '*', 'tests/other.toml')
FLAGS = '--leaks runs each case one time: it takes no --break, --toolchain, --copies, --rounds or --branches'
STATEMENT = (r'(?:typeof\(.*\) r = |r = )?\((\w+)\)\(([^)]*)\);', r'typeof\(.*\) r;', r'return \(r\);')
CUTS = {
    'pair-give': ('leaks', [("[('give', take, '1', True)]", "[('give', take, 'result', True)]")]),
    'no-repeat': ('leaks', [('if (act, kind, place, False) not in effects:', 'if True:')]),
    'no-memory': ('leaks', [("for take in table.get('memory', []):", 'for take in []:')]),
    'with-gone': ('shared', [("if not path.is_file():\n            die('[%s] with",
                              "if False:\n            die('[%s] with")]),
    'take-zero': ('leaks', [(r'\*?[1-9][0-9]*|\*[1-9]', r'\*?[0-9]+|\*[1-9]')]),
    'give-field': ('leaks', [("'give': re.compile(r'result|", "'give': re.compile(r'result(\\.[A-Za-z_]\\w*)?|")]),
    'no-key': ('leaks', [("known(acts, 'kind', '[leaks.kinds.%s]' % kind)", 'pass')]),
    'no-qualifier': ('leaks', [("return QUALIFIED.sub('', kind).endswith('*')", "return kind.endswith('*')")]),
    'no-take-pointer': ('leaks', [("if strict and act != 'give' and not pointer(returned):", 'if False:')]),
    'no-give-pointer': ('leaks', [("if strict and act == 'give' and not (parameters and pointer(parameters[0])):",
                                   'if False:')]),
    'no-void': ('leaks', [("if place and place.startswith('result') and returned == 'void':", 'if False:')]),
    'no-index': ('leaks', [('if number > len(parameters):', 'if False:')]),
    'no-deref': ('leaks', [("if place.startswith('*') and not pointer(parameters[number - 1]):", 'if False:')]),
    'give-after': ('leaks', [("if one[0] == 'give' and one[2] != 'result')", 'if False)'),
                             ("if one[0] == 'take' or one[2].startswith('result'))", ')')]),
    'take-before': ('leaks', [("if one[0] == 'give' and one[2] != 'result')", "if not one[2].startswith('result'))"),
                              ("if one[0] == 'take' or one[2].startswith('result'))",
                               "if one[2].startswith('result'))")]),
    'no-guard': ('leaks', [('TESTED % (guard, value,', "TESTED % ('', value,")]),
    'sign': ('leaks', [("'++' if act == 'take' else '--'", "'--' if act == 'take' else '++'")]),
    'slot': ('leaks', [("kinds.index(kind), '++'", "0, '++'")]),
    'no-field': ('leaks', [("('.' + field if field else '')", "''")]),
    'move-zero': ('leaks', [('if (!a1)', 'if (a1)')]),
    'no-variadic': ('rewrite', [('if variadic:', 'if False:')]),
    'no-gives-back': ('leaks', [('elif count < 0:', 'elif False:')]),
    'no-realloc': ('leaks', [('if sums[-1]:', 'if False:')]),
    'other-files': ('leaks', [('if name not in files:', 'if False:')]),
    'no-spoil': ('leaks', [('if len(counts) != slots or not all(COUNT.fullmatch(one) for one in counts):',
                            'if False:')]),
    'no-system': ('leaks', [('and exceptions.is_system(entry, system))', ')')]),
    'no-case': ('leaks', [("and fnmatch.fnmatch(case, entry.get('case', '*'))", '')]),
    'no-stale': ('leaks', [('stale = wrong + exceptions.stale(listed, system)', 'stale = wrong')]),
    'no-wrong': ('leaks', [('stale = wrong + exceptions.stale(', 'stale = exceptions.stale(')]),
    'no-exempt': ('leaks', [("', %d exempt' % exempt if exempt else ''", "''")]),
    'no-branches': ('test', [("or args.rounds or args.branches:\n        die('--leaks",
                              "or args.rounds:\n        die('--leaks")]),
}


class Fault(Exception):
    pass


class Reached(Exception):
    pass


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


def value_drawn(draw):
    return 0 if next(draw) % 2 else 1 + next(draw) % 255


def loaded(tools, name, mode, links):
    file, swaps = CUTS.get(mode, ('', []))
    text = (tools / (name + '.py')).read_text(encoding='utf-8')
    for old, new in swaps if file == name else []:
        if old not in text:
            print('the cut %s finds no text of %s.py to change' % (mode, name))
        text = text.replace(old, new)
    module = type(sys)(name)
    module.__file__ = str(tools / (name + '.py'))
    exec(compile(text, module.__file__, 'exec'), module.__dict__)
    module.__dict__.update(links)
    return module


def tool_of(tools, mode, rule):
    file = CUTS.get(mode, ('', []))[0]
    shared = loaded(tools, 'shared', mode, {}) if file == 'shared' else sys.modules['shared']
    rewrite = loaded(tools, 'rewrite', mode, {}) if file == 'rewrite' else sys.modules['rewrite']
    leaks = loaded(tools, 'leaks', mode, {'shared': shared, 'rewrite': rewrite})
    return loaded(tools, 'test', mode, {'leaks': leaks}) if rule == 'flags' else leaks


def outcome(call):
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            got = call()
    except SystemExit as stop:
        return out.getvalue(), 'stops: ' + str(stop.code).partition(': ')[2], None
    except (Fault, Reached):
        raise
    except Exception as error:
        return out.getvalue(), 'a stop by %s: %s' % (type(error).__name__, error), None
    return out.getvalue(), None, got


def place_drawn(draw, top=120):
    number, field = str(1 + next(draw) % top), pick(draw, ('part', 'x_1', '_f'))
    wrong_number, wrong_field = pick(draw, ('0', '0' + number, '-' + number)), pick(draw, ('1a', '', 'a-b'))
    forms = (('result', True, True), ('result.' + field, True, False), (number, True, True),
             (int(number), True, True), ('*' + number, True, True), ('*%s.%s' % (number, field), True, False),
             ('%s.%s' % (number, field), False, False), ('result.' + wrong_field, False, False),
             (wrong_number, False, False), ('*' + wrong_number, False, False), (0, False, False),
             ('*result', False, False), ('*%s.%s' % (number, wrong_field), False, False),
             (' ' + number, False, False), ('', False, False))
    return pick(draw, forms)


def good_place(draw, act, top):
    while True:
        place, take, give = place_drawn(draw, top)
        if take if act == 'take' else give:
            return place, take, give


def kind_drawn(draw):
    acts = {}
    for act in ('take', 'give'):
        if next(draw) % 3:
            acts[act + 's'] = {pick(draw, NAMES): places_of(draw, act) for _ in range(next(draw) % 3)}
    return acts


def places_of(draw, act):
    form, place = next(draw) % 4, good_place(draw, act, 9)[0]
    return place if form else [place, place if next(draw) % 2 else good_place(draw, act, 9)[0]]


def table_drawn(draw):
    table = {}
    if next(draw) % 2:
        table['memory'] = [pick(draw, NAMES) for _ in range(next(draw) % 3)]
    if next(draw) % 2:
        table['pairs'] = {pick(draw, NAMES): pick(draw, NAMES) for _ in range(next(draw) % 3)}
    if next(draw) % 2:
        table['kinds'] = {pick(draw, KINDS): kind_drawn(draw) for _ in range(1 + next(draw) % 2)}
    return table


def toml_value(value):
    if isinstance(value, list):
        return '[%s]' % ', '.join(map(toml_value, value))
    if isinstance(value, dict):
        return '{ %s }' % ', '.join('%s = %s' % (key, toml_value(one)) for key, one in value.items())
    return str(value) if isinstance(value, int) else '"%s"' % value


def toml_text(table):
    lines = ['[leaks]'] + (['memory = %s' % toml_value(table['memory'])] if 'memory' in table else [])
    lines += ['[leaks.pairs]'] + ['%s = "%s"' % pair for pair in table['pairs'].items()] if 'pairs' in table else []
    for kind, acts in table.get('kinds', {}).items():
        lines += ['[leaks.kinds.%s]' % kind] + ['%s = %s' % (act, toml_value(one)) for act, one in acts.items()]
    return '\n'.join(lines) + '\n'


def effects_wanted(tables, reach):
    names = {name: [('take', 'memory', 'result', True)] for name in TAKES}
    names.update(realloc=[('move', 'memory', None, True)], free=[('give', 'memory', '1', True)])
    for table in tables:
        for name in table.get('memory', []):
            reach['replaced'] += name in names
            names[name] = [('take', 'memory', 'result', True)]
        for take, give in table.get('pairs', {}).items():
            reach['replaced'] += take in names or give in names
            names[take], names[give] = [('take', take, 'result', True)], [('give', take, '1', True)]
    for table in tables:
        for kind, acts in table.get('kinds', {}).items():
            for act in ('take', 'give'):
                for name, places in acts.get(act + 's', {}).items():
                    for place in map(str, places if isinstance(places, list) else [places]):
                        effects = names.setdefault(name, [])
                        reach['repeat'] += (act, kind, place, False) in effects
                        effects += [] if (act, kind, place, False) in effects else [(act, kind, place, False)]
    kinds = ['memory'] + [kind for table in tables for kind in [*table.get('pairs', {}), *table.get('kinds', {})]]
    return names, list(dict.fromkeys(kinds))


def effects_checked(leaks, draw, work, reach):
    own, more, gone = table_drawn(draw), [table_drawn(draw) for _ in range(max(0, next(draw) % 6 - 3))], None
    files = ['with%d.toml' % index for index in range(len(more))]
    for file, table in zip(files, more):
        (work / file).write_text(toml_text(table), encoding='utf-8')
    if more and next(draw) % 5 == 0:
        files[next(draw) % len(files)], gone = 'gone.toml', (work / 'gone.toml').as_posix()
    own = dict(own, **({'with': files} if files else {}))
    reach['with'] += bool(more)
    got = outcome(lambda: leaks.counted_effects({'leaks': own}, {'root': str(work)}))
    if gone:
        reach['gone'] += 1
        want = (None, 'stops: [leaks] with: %s is not there' % gone)
        return [] if got[1] == want[1] else ['the tables %r give %r, not %r' % ([own] + more, got[1:], want)]
    want = effects_wanted([own] + more, reach)
    return [] if got[1:] == (None, want) else ['the tables %r give %r, not %r' % ([own] + more, got[1:], want)]


def places_wanted(kind, acts, reach):
    unknown = sorted(set(acts) - {'takes', 'gives'})
    if unknown:
        reach['key'] += 1
        return 'stops: [leaks.kinds.%s]: a kind has no key %s' % (kind, ' '.join(unknown))
    effects = {}
    for act, verb in (('take', 'take'), ('give', 'give back')):
        for name, places in acts.get(act + 's', {}).items():
            for place, take, give in places:
                if not (take if act == 'take' else give):
                    reach[act + '-wrong'] += 1
                    return 'stops: [leaks.kinds.%s]: %s cannot %s at %s' % (kind, name, verb, place)
                reach[act + '-right'] += 1
                effects.setdefault(name, [])
                effects[name] += [] if (act, kind, str(place), False) in effects[name] else [(act, kind, str(place),
                                                                                            False)]
    return effects


def places_checked(leaks, draw, work, reach):
    kind, acts = pick(draw, KINDS), {}
    for act in ('takes', 'gives'):
        acts[act] = {pick(draw, NAMES): [place_drawn(draw) if next(draw) % 4 == 0 else good_place(draw, act[:-1], 120)
                                          for _ in range(1 + next(draw) % 2)] for _ in range(2)}
    given = {act: {name: [one[0] for one in places] if len(places) > 1 else places[0][0]
                   for name, places in table.items()} for act, table in acts.items()}
    if next(draw) % 4 == 0:
        key = pick(draw, ('hands', 'take', 'moves'))
        acts[key] = given[key] = {}
    names = {}
    _, stop, _ = outcome(lambda: leaks.kinded(names, kind, given))
    want = places_wanted(kind, acts, reach)
    got = stop if stop else names
    return [] if got == want else ['the kind %s of %r gives %r, not %r' % (kind, given, got, want)]


def type_drawn(draw, pointed):
    if pointed:
        return pick(draw, BASES) + ' *' + ('const *' if next(draw) % 5 == 0 else '') + pick(draw, QUALIFIERS)
    return pick(draw, PLAIN) + ('' if next(draw) % 3 else ' const')


def fit_effect(draw):
    form = next(draw) % 8
    if form == 0:
        return ('take', 'memory', 'result', True)
    if form == 1:
        return ('give', 'memory', '1', True)
    if form == 2:
        return ('move', 'memory', None, True)
    act = pick(draw, ('take', 'give'))
    return (act, 'note', str(good_place(draw, act, 4)[0]), False)


def fit_wanted(name, effects, returned, parameters, reach):
    for act, _, place, strict in effects:
        if strict and act != 'give' and not returned[1]:
            return reach.add('take', '%s takes a resource, and does not give a pointer' % name)
        if strict and act == 'give' and not (parameters and parameters[0][1]):
            return reach.add('give', '%s gives back a resource, and does not get a pointer first' % name)
        if place and place.startswith('result') and returned[0] == 'void':
            return reach.add('void', '%s gives no result' % name)
        if place is None or place.startswith('result'):
            continue
        number = int(place.lstrip('*').partition('.')[0])
        if number > len(parameters):
            return reach.add('index', '%s has no argument %d' % (name, number))
        if place.startswith('*') and not parameters[number - 1][1]:
            return reach.add('deref', '%s does not get a pointer as argument %d' % (name, number))
    qualified = [kind for kind, pointed in [returned] + parameters if pointed and not kind.endswith('*')]
    reach['qualified'] += bool(qualified)
    return reach.add('fits', None)


def fit_checked(leaks, draw, work, reach):
    pointed = next(draw) % 2 == 0
    returned = ('void', False) if next(draw) % 4 == 0 else (type_drawn(draw, pointed), pointed)
    parameters = [(type_drawn(draw, pointed), pointed) for pointed in [next(draw) % 2 == 0
                                                                       for _ in range(next(draw) % 5)]]
    effects = [fit_effect(draw) for _ in range(1 + next(draw) % 3)]
    _, stop, _ = outcome(lambda: leaks.fitted('f', effects, returned[0], [one[0] for one in parameters]))
    want = fit_wanted('f', effects, returned, parameters, reach)
    want = 'stops: ' + want if want else None
    return [] if stop == want else ['%r with %r and %r gives %r, not %r' % (effects, returned, parameters, stop, want)]


def counter_effects(draw, count, kinds):
    effects = []
    for _ in range(1 + next(draw) % 3):
        act, number, field = pick(draw, ('take', 'give')), str(1 + next(draw) % count), pick(draw, FIELDS)
        places = ('result', 'result.' + field, '*' + number, '*%s.%s' % (number, field), number) if act == 'take' \
            else (number, '*' + number, 'result')
        effect = (act, pick(draw, kinds), pick(draw, places), False)
        effects += [] if effect in effects else [effect]
    return effects


def counter_drawn(draw):
    kinds = ['memory'] + ['k%d' % index for index in range(1 + next(draw) % 3)]
    if next(draw) % 8 == 0:
        return 'realloc', [('move', 'memory', None, True)], kinds, ('void *', ['void *', 'unsigned long'])
    count = 1 + next(draw) % 4
    effects = counter_effects(draw, count, kinds)
    places = [place for _, _, place, _ in effects]
    fields = any(place.startswith('result.') for place in places)
    results = any(place.startswith('result') for place in places)
    returned = 'struct sheet' if fields else 'void *' if results else pick(draw, ('void', 'int'))
    parameters = []
    for number in map(str, range(1, count + 1)):
        deref = [place for place in places if place.lstrip('*').partition('.')[0] == number and place[0] == '*']
        parameters.append('struct sheet *' if any('.' in one for one in deref) else 'void *' if deref
                          else pick(draw, ('int', 'void *')))
    return 'f', effects, kinds, (returned, parameters)


def state_drawn(draw, effects, returned, parameters):
    state = {'r': {field: value_drawn(draw) for field in FIELDS} if returned != 'void' else None, 'args': []}
    for kind in parameters:
        if kind.endswith('*'):
            before = {field: value_drawn(draw) for field in FIELDS}
            state['args'].append({'null': next(draw) % 4 == 0, 'before': before, 'after': dict(before)})
        else:
            state['args'].append({'value': value_drawn(draw)})
    for act, _, place, _ in effects:
        number, _, field = (place or 'result').lstrip('*').partition('.')
        if place and place[0] == '*' and not state['args'][int(number) - 1]['null']:
            after, written = state['args'][int(number) - 1]['after'], value_drawn(draw)
            after.update({field: written} if field else dict.fromkeys(FIELDS, written if act == 'take' else 0))
    return state


def read_of(record, field):
    return record[field] if field else any(record.values())


def counter_wanted(effects, kinds, state):
    want = [0] * (len(kinds) + 1)
    if effects[0][0] == 'move':
        size, block, r = state['args'][1]['value'], state['args'][0], read_of(state['r'], None)
        want[-1] += not size
        want[0] += block['null'] and bool(r)
        return want
    for act, kind, place, _ in effects:
        number, _, field = place.lstrip('*').partition('.')
        if number == 'result':
            value = read_of(state['r'], field)
        elif place[0] == '*':
            one = state['args'][int(number) - 1]
            value = not one['null'] and read_of(one['before' if act == 'give' else 'after'], field)
        else:
            one = state['args'][int(number) - 1]
            value = one['value'] if 'value' in one else not one['null']
        want[kinds.index(kind)] += (1 if act == 'take' else -1) if value else 0
    return want


def term_value(term, phase, state):
    if term == 'r' or term.startswith('r.'):
        if phase == 'before' or state['r'] is None:
            raise Fault('reads r before the call, or with no result')
        return read_of(state['r'], term[2:])
    match = re.fullmatch(r'\(\*a([0-9]+)\)(?:\.(\w+))?|a([0-9]+)', term)
    if not match:
        raise Fault('reads %s, which the rule does not know' % term)
    one = state['args'][int(match.group(1) or match.group(3))]
    if match.group(3):
        return one['value'] if 'value' in one else not one['null']
    if one.get('null', True):
        raise Fault('reads through argument %s when it is null' % match.group(1))
    return read_of(one[phase], match.group(2))


def held_of(condition, phase, state):
    for term in condition.split(' && '):
        negated, term = term.startswith('!'), term.lstrip('!')
        match = re.fullmatch(r'c23b_l_held\(&\((.+)\), sizeof\((.+)\)\)', term)
        if match and match.group(1) != match.group(2):
            raise Fault('reads %s and measures %s' % match.groups())
        value = bool(term_value(match.group(1) if match else term, phase, state))
        if value == negated:
            return False
    return True


def counter_run(text, name, count, state, slots):
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    kept, phase, held, calls = [0] * slots, 'before', None, 0
    if not (re.fullmatch(r'static typeof\(.*\) c23b_l_%s\(.*\)' % name, lines[0]) and lines[1] == '{'
            and lines[-1] == '}'):
        raise Fault('has no head or end of a counter')
    for line in lines[2:-1]:
        test, kept_at = re.fullmatch(r'if \((.+)\)', line), re.fullmatch(r'c23b_l_kept\[([0-9]+)\](\+\+|--);', line)
        call = re.fullmatch(STATEMENT[0], line)
        if test:
            held = held_of(test.group(1), phase, state)
        elif kept_at:
            kept[int(kept_at.group(1))] += (1 if kept_at.group(2) == '++' else -1) if held is not False else 0
            held = None
        elif call:
            if call.groups() != (name, ', '.join('a%d' % one for one in range(count))):
                raise Fault('calls %s(%s)' % call.groups())
            phase, calls = 'after', calls + 1
        elif not any(re.fullmatch(form, line) for form in STATEMENT[1:]):
            raise Fault('has a line that the rule does not know: %s' % line)
    if calls != 1:
        raise Fault('calls the function %d times' % calls)
    return kept


def where_of(act, place):
    if place is None:
        return act
    number, _, field = place.lstrip('*').partition('.')
    return act + '-' + ('field' if field else 'through' if place[0] == '*' else number if number == 'result'
                        else 'argument')


def counter_checked(leaks, draw, work, reach):
    name, effects, kinds, (returned, parameters) = counter_drawn(draw)
    variadic = next(draw) % 10 == 0
    _, stop, text = outcome(lambda: leaks.counter_of(name, effects, kinds, (returned, parameters, variadic,
                                                                          parameters)))
    if variadic:
        reach['variadic'] += 1
        want = 'stops: %s takes a list of arguments of no fixed length' % name
        return [] if stop == want else ['%r with the list ... gives %r, not %r' % (effects, stop, want)]
    if stop:
        return ['%r with %r and %r gives %r' % (effects, returned, parameters, stop)]
    state = state_drawn(draw, effects, returned, parameters)
    for act, _, place, _ in effects:
        reach[where_of(act, place)] += 1
        reach['null'] += bool(place) and place[0] == '*' and state['args'][int(place[1:].partition('.')[0]) - 1]['null']
    try:
        got = counter_run(text, name, len(parameters), state, len(kinds) + 1)
    except Fault as fault:
        return ['the counter of %r %s' % (effects, fault)]
    want = counter_wanted(effects, kinds, state)
    return [] if got == want else ['the counter of %r in %r gives %r, not %r' % (effects, state, got, want)]


class Lines:
    def __init__(self, name, text):
        self.name, self.text = name, text

    def is_file(self):
        return self.text is not None

    def read_text(self, encoding, errors):
        return self.text

    def as_posix(self):
        return self.name


def line_drawn(draw, files, slots):
    name = pick(draw, files + ['src/none.c'])
    counts = [str(pick(draw, (0, 0, 0, 0, 0, 1, 2, -1))) for _ in range(slots - 1)] + [str(pick(draw, (0,) * 5 + (1,)))]
    spoiled = next(draw) % 14 == 0
    if spoiled:
        counts = pick(draw, (counts[:-1], counts + ['0'], counts[:-1] + ['x'], counts[:-1] + ['1.5'], ['']))
    return name, ' '.join([name] + counts), spoiled


def report_drawn(draw, work):
    kinds = ['memory'] + [pick(draw, ('box_open', 'note', 'part')) for _ in range(next(draw) % 3)]
    kinds, files = list(dict.fromkeys(kinds)), sorted({pick(draw, ('src/a.c', 'src/b.c', 'tests/t.c'))
                                                       for _ in range(1 + next(draw) % 3)})
    cases = []
    for index, name in enumerate(sorted({pick(draw, ('whole', 'kept', 'two', 'lone')) for _ in range(4)})):
        lines = [line_drawn(draw, files, len(kinds) + 1) for _ in range(next(draw) % 4)]
        there = next(draw) % 6 > 0
        path = Lines('%s/%d.leaks' % (work.as_posix(), index), ''.join(line + '\n' for _, line, _ in lines)
                     if there else None)
        cases.append((name, pick(draw, ('tests/cases/a.toml', 'tests/cases/b.toml')), path, lines if there else []))
    entries = []
    for _ in range(next(draw) % 4):
        entry = {'rule': 'leaks', 'path': pick(draw, ENTRY_PATHS),
                 'kind': pick(draw, kinds), 'why': 'by design'}
        entry.update({'case': pick(draw, ('*', 'kept', 't*'))} if next(draw) % 2 else {})
        entry.update({'system': pick(draw, ('here', 'elsewhere'))} if next(draw) % 3 == 0 else {})
        entry.pop('why') if next(draw) % 8 == 0 else None
        entries.append((entry, '.toolchain/project.toml:%d' % (1 + next(draw) % 40)))
    return kinds, files, cases, entries


def sums_of(lines, files, slots, reach):
    sums = [0] * slots
    for name, line, spoiled in lines:
        reach['spoiled-foreign'] += spoiled and name not in files
        if name not in files:
            continue
        if spoiled:
            raise Fault('a line of %s does not match its counts' % name)
        sums = [one + int(two) for one, two in zip(sums, line.split(' ')[1:])]
    return sums


def faults_of(kinds, files, cases, kept, reach):
    faults, balanced, exempt = [], 0, 0
    for name, file, path, lines in cases:
        try:
            sums = sums_of(lines, files, len(kinds) + 1, reach)
        except Fault as fault:
            reach['spoiled'] += 1
            return None, 'stops: %s: %s' % (path.as_posix(), fault)
        own, excuses = [], 0
        for kind, count in zip(kinds, sums):
            entry = next((one for one in kept if one[0]['kind'] == kind and fnmatch.fnmatch(name, one[0].get(
                'case', '*')) and fnmatch.fnmatch(file, one[0]['path']) and one[0].get('system', 'here') == 'here'),
                         None) if count > 0 else None
            if entry:
                entry[2] += 1
                excuses += 1
            own += ['leaks: %s keeps %d %s' % (name, count, kind)] if count > 0 and not entry else []
            own += ['leaks: %s gives back %d %s that it did not take' % (name, -count, kind)] if count < 0 else []
        own += ['leaks: %s calls realloc with 0 bytes' % name] if sums[-1] else []
        faults += own
        balanced, exempt = balanced + (not own and not excuses), exempt + (not own and bool(excuses))
    reach['exempt'] += bool(exempt)
    return faults, (balanced, exempt)


def report_wanted(kinds, files, cases, entries, reach):
    wrong = ["%s: the exception for '%s' states no why" % (place, entry['path']) for entry, place in entries
             if 'why' not in entry]
    kept = [[entry, place, 0] for entry, place in entries if 'why' in entry]
    faults, counted = faults_of(kinds, files, cases, kept, reach)
    if faults is None:
        return '', counted
    stale = wrong + ["%s: leaks the exception for '%s' excuses nothing" % (place, entry['path'])
                     for entry, place, hits in kept if not hits and entry.get('system', 'here') == 'here']
    reach['stale'] += bool(stale)
    reach['no-why'] += bool(wrong)
    reach['kept'] += bool(faults)
    out = ''.join(line + '\n' for line in faults + stale)
    out += 'leaks: %d cases, %d give back what they take%s\n' % (
        len(cases), counted[0], ', %d exempt' % counted[1] if counted[1] else '')
    if faults or stale:
        return out, 'stops: cases that do not give back what they take: %d; exemptions that are faults: %d' % (
            len(cases) - sum(counted), len(stale))
    return out, None


def report_checked(leaks, draw, work, reach):
    kinds, files, cases, entries = report_drawn(draw, work)
    origins = sys.modules['shared'].ORIGIN
    for entry, place in entries:
        origins[id(entry)] = place
    listed = [(name, file, path) for name, file, path, _ in cases]
    got = outcome(lambda: leaks.report_leaks(files, kinds, listed, [entry for entry, _ in entries], 'here'))[:2]
    want = report_wanted(kinds, files, cases, entries, reach)
    for entry, _ in entries:
        origins.pop(id(entry), None)
    return [] if got == want else ['the report of %r with %r gives %r, not %r' % (cases, entries, got, want)]


def flags_checked(test, draw, work, reach):
    args = argparse.Namespace(broken=next(draw) % 4 == 0, toolchain=next(draw) % 4 == 0, branches=next(draw) % 4 == 0,
                              copies=pick(draw, (None, None, None, 1, 3)), rounds=pick(draw, (None, None, None, 2)),
                              part=None, group=None, k=None, built=False)
    refused = any((args.broken, args.toolchain, args.branches, args.copies, args.rounds))
    reach['refused' if refused else 'passed'] += 1
    reach['branches-only'] += args.branches and not any((args.broken, args.toolchain, args.copies, args.rounds))
    test.counted_tree = reached
    try:
        _, stop, _ = outcome(lambda: test.tallied(args))
    except Reached:
        stop = None
    want = 'stops: ' + FLAGS if refused else None
    return [] if stop == want else ['%r gives %r, not %r' % (vars(args), stop, want)]


def reached(*given, **named):
    raise Reached()


class Reach(dict):
    def __missing__(self, key):
        return 0

    def add(self, key, value):
        self[key] += 1
        return value


RULES = {'effects': effects_checked, 'places': places_checked, 'fit': fit_checked, 'counters': counter_checked,
         'reports': report_checked, 'flags': flags_checked}


def checked(tools, words, seeds, work):
    rule, mode = (words + [''])[:2]
    if rule not in RULES:
        return print('no rule %s: the rules are %s' % (rule, ', '.join(RULES)))
    tool = tool_of(tools, mode, rule)
    reach, failed = Reach(), 0
    for seed in seeds:
        draw, home = drawn(seed), work / str(seed)
        home.mkdir(parents=True, exist_ok=True)
        lines = [line for _ in range(INPUTS) for line in RULES[rule](tool, draw, home, reach)]
        failed += 1 if lines else 0
        for line in lines:
            print('seed %d: the %s: %s' % (seed, rule, line))
    print('the %s: %d seeds, %d fail' % (rule, len(seeds), failed))
    for kind in sorted(reach):
        print('the reach of %s: %d' % (kind, reach[kind]))


def main():
    root, seeds_file, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    seeds = [int(one) for one in seeds_file.read_text(encoding='utf-8').split()]
    tools = (root / '.toolchain' / 'tools').resolve()
    sys.path.insert(0, str(tools))
    for name in ('shared', 'rewrite', 'leaks'):
        __import__(name)
    for number, line in enumerate(sys.stdin, 1):
        print('row %d:' % number)
        checked(tools, line.split(), seeds, work / ('row%d' % number))
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    main()
