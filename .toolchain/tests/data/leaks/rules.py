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

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import digests
import guard

MASK = (1 << 64) - 1
INPUTS = 8
TAKES = ('malloc', 'calloc', 'aligned_alloc', 'strdup', 'strndup')
NAMES = ('f0', 'f1', 'f2', 'f3', 'malloc', 'free')
KINDS = ('k0', 'k1', 'k2', 'f1')
FIELDS = ('part', 'pad')
BASES = ('char', 'struct sheet', 'void', 'int', 'const char')
QUALIFIERS = ('', ' const', ' restrict', ' __restrict', ' const volatile', ' __restrict__')
PLAIN = ('int', 'struct sheet', 'long long', 'const int', 'unsigned')
ENTRY_PATHS = ('tests/cases/a.toml', 'tests/cases/*.toml', '*', 'tests/other.toml')
FLAGS = '--leaks runs each case one time: it takes no --break, --toolchain, --copies, --rounds or --branches'
STOP = 'cases that do not give back what they take: %d; exemptions that are faults: %d'
CALL = r'(typeof\(.*\) r = |r = )?\((\w+)\)\(([^)]*)\);'
CUTS = {
    'pair-give': ('leaks', [("[('give', take, '1', True)]", "[('give', take, 'result', True)]")]),
    'no-repeat': ('leaks', [('if (act, kind, place, False) not in effects:', 'if True:')]),
    'no-memory': ('leaks', [("for take in table.get('memory', []):", 'for take in []:')]),
    'with-gone': ('shared', [("if not path.is_file():\n            die('[%s] with",
                              "if False:\n            die('[%s] with")]),
    'take-zero': ('leaks', [(r'\*?[1-9][0-9]*|\*[1-9]', r'\*?[0-9]+|\*[1-9]')]),
    'give-field': ('leaks', [("'give': re.compile(r'result|", "'give': re.compile(r'result(\\.[A-Za-z_]\\w*)?|")]),
    'give-arg-field': ('leaks', [("'give': re.compile(r'result|\\*?[1-9][0-9]*')",
                                  "'give': re.compile(r'result|\\*?[1-9][0-9]*(\\.[A-Za-z_]\\w*)?')")]),
    'no-key': ('leaks', [("known(acts, 'kind', '[leaks.kinds.%s]' % kind)", 'pass')]),
    'no-empty': ('leaks', [('    if empty:', '    if False:')]),
    'verb': ('leaks', [("VERBS = {'take': 'take', 'give': 'give back'}", "VERBS = {'take': 'take', 'give': 'give'}")]),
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
    'no-fit': ('leaks', [('    fitted(name, effects, returned, parameters)\n', '')]),
    'no-assign': ('leaks', [("'    typeof(%s) r = %s;\\n\\n' % (call, call)",
                             "'    typeof(%s) r;\\n    %s;\\n\\n' % (call, call)")]),
    'no-return': ('leaks', [("+ after + '    return (r);\\n}\\n'", "+ after + '}\\n'")]),
    'head-args': ('rewrite', [("for n, one in enumerate(parameters)) or 'void'",
                               "for n, one in enumerate(parameters, 1)) or 'void'")]),
    'no-gives-back': ('leaks', [('elif count < 0:', 'elif False:')]),
    'no-realloc': ('leaks', [('if sums[-1]:', 'if False:')]),
    'other-files': ('leaks', [('if name not in files:', 'if False:')]),
    'no-spoil': ('leaks', [('if len(counts) != slots or not all(COUNT.fullmatch(one) for one in counts):',
                            'if False:')]),
    'strict-read': ('leaks', [("errors='replace').splitlines()", "errors='strict').splitlines()")]),
    'no-system': ('leaks', [('and exceptions.is_system(entry, system))', ')')]),
    'system-none': ('leaks', [('excused(listed, system, name, file, kind)',
                              'excused(listed, None, name, file, kind)')]),
    'all-hits': ('leaks', [('return any(exceptions.used(entry) for entry in listed',
                            'return any([exceptions.used(entry) for entry in listed'),
                           ('exceptions.is_path(entry, file) and exceptions.is_system(entry, system))',
                            'exceptions.is_path(entry, file) and exceptions.is_system(entry, system)])')]),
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


class Reach(dict):
    def __missing__(self, key):
        return 0

    def add(self, key, value):
        self[key] += 1
        return value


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
    if rule in ('flags', 'refusals'):
        test = loaded(tools, 'test', mode, {'leaks': leaks})
        test.counted_tree = reached
        return (leaks, test) if rule == 'refusals' else test
    return leaks


def reached(*given, **named):
    raise Reached()


def result_of(call):
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            got = digests.gave(call())
    except SystemExit as stop:
        digests.gave(str(stop.code))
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


def places_of(draw, act):
    form, place = next(draw) % 4, good_place(draw, act, 9)[0]
    return place if form else [place, place if next(draw) % 2 else good_place(draw, act, 9)[0]]


def kind_drawn(draw):
    acts = {}
    for act in ('take', 'give'):
        if next(draw) % 3:
            acts[act + 's'] = {pick(draw, NAMES): places_of(draw, act) for _ in range(next(draw) % 3)}
    return acts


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


def effects_made(draw, work):
    more = [table_drawn(draw) for _ in range(max(0, next(draw) % 8 - 5))]
    return table_drawn(draw), more, next(draw) % len(more) if more and next(draw) % 5 == 0 else None


def effects_wanted(tables, reach):
    names = {name: [('take', 'memory', 'result', True)] for name in TAKES}
    names.update(realloc=[('move', 'memory', None, True)], free=[('give', 'memory', '1', True)])
    for table in tables:
        for name in table.get('memory', []):
            reach['memory-name'] += 1
            names[name] = [('take', 'memory', 'result', True)]
        for take, give in table.get('pairs', {}).items():
            reach['pair'] += 1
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


def effects_judged(leaks, made, work, reach):
    own, more, gone = made
    files = ['with%d.toml' % index for index in range(len(more))]
    for file, table in zip(files, more):
        (work / file).write_text(toml_text(table), encoding='utf-8')
    if gone is not None:
        files[gone] = 'gone.toml'
        (work / 'gone.toml').unlink(missing_ok=True)
    own = dict(own, **({'with': files} if files else {}))
    got = result_of(lambda: leaks.counted_effects({'leaks': own}, {'root': str(work)}))
    if gone is not None:
        want = (None, reach.add('gone', 'stops: [leaks] with: %s is not there' % (work / 'gone.toml').as_posix()))
        return [] if got[1] == want[1] else ['the tables %r give %r, not %r' % ([own] + more, got[1:], want)]
    want = effects_wanted([own] + more, reach)
    return [] if got[1:] == (None, want) else ['the tables %r give %r, not %r' % ([own] + more, got[1:], want)]


def effects_forced():
    kinds = {'k0': {'takes': {'f0': ['*1', '*1', 'result']}, 'gives': {'f1': 1}}}
    return [({'memory': ['f0', 'free']}, [], None), ({'pairs': {'f0': 'f1', 'malloc': 'f2'}}, [], None),
            ({'kinds': kinds}, [{'kinds': kinds}], None), ({}, [{'memory': ['f2']}, {}], 1)]


def places_made(draw, work):
    kind, acts = pick(draw, KINDS), {}
    for act in ('takes', 'gives'):
        acts[act] = {pick(draw, NAMES): [place_drawn(draw) if next(draw) % 4 == 0 else good_place(draw, act[:-1], 120)
                                          for _ in range(1 + next(draw) % 2)] for _ in range(2)}
    if next(draw) % 4 == 0:
        acts[pick(draw, ('hands', 'take', 'moves'))] = {}
    return kind, acts


def place_kinds(act, place):
    text = str(place)
    number = text.lstrip('*').partition('.')[0]
    zero = number[:1] == '0' or text == '0'
    field = '.' in text and number != 'result' and act == 'give'
    return (['take-zero'] if zero and act == 'take' else []) + (['give-field-arg'] if field else []) + (
        ['give-field-result'] if act == 'give' and text.startswith('result.') else [])


def places_wanted(kind, acts, reach):
    unknown = sorted(set(acts) - {'takes', 'gives'})
    if unknown:
        return reach.add('key', 'stops: [leaks.kinds.%s]: a kind has no key %s' % (kind, ' '.join(unknown)))
    effects = {}
    for act, verb in (('take', 'take'), ('give', 'give back')):
        for name, places in acts.get(act + 's', {}).items():
            for place, take, give in places:
                for one in place_kinds(act, place):
                    reach[one] += 1
                if not (take if act == 'take' else give):
                    return 'stops: [leaks.kinds.%s]: %s cannot %s at %s' % (kind, name, verb, place)
                effects.setdefault(name, [])
                effect = (act, kind, str(place), False)
                effects[name] += [] if effect in effects[name] else [effect]
    return effects


def places_judged(leaks, made, work, reach):
    kind, acts = made
    given = {act: {name: [one[0] for one in places] if len(places) > 1 else places[0][0]
                   for name, places in table.items()} for act, table in acts.items()}
    names = {}
    _, stop, _ = result_of(lambda: leaks.kinded(names, kind, given))
    want = places_wanted(kind, acts, reach)
    got = stop if stop else names
    return [] if got == want else ['the kind %s of %r gives %r, not %r' % (kind, given, got, want)]


def places_forced():
    good = ('result', True, True)
    return [('k0', {'takes': {'f0': [good, ('0', False, False)]}}), ('k0', {'takes': {'f0': [('*0', False, False)]}}),
            ('k1', {'takes': {'f1': [(0, False, False)]}}), ('k1', {'takes': {'f1': [('*07', False, False)]}}),
            ('k0', {'gives': {'f0': [good, ('result.part', True, False)]}}),
            ('k0', {'gives': {'f2': [('*2.part', True, False)]}}),
            ('k2', {'gives': {'f3': [('2.part', False, False)]}}),
            ('k2', {'takes': {'f0': [good]}, 'hands': {}}), ('f1', {'takes': {}, 'gives': {}, 'moves': {}, 'take': {}})]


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


def fit_made(draw, work):
    pointed = next(draw) % 2 == 0
    returned = ('void', False) if next(draw) % 4 == 0 else (type_drawn(draw, pointed), pointed)
    parameters = [(type_drawn(draw, pointed), pointed) for pointed in [next(draw) % 2 == 0
                                                                       for _ in range(next(draw) % 5)]]
    return [fit_effect(draw) for _ in range(1 + next(draw) % 3)], returned, parameters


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


def fit_judged(leaks, made, work, reach):
    effects, returned, parameters = made
    _, stop, _ = result_of(lambda: leaks.fitted('f', effects, returned[0], [one[0] for one in parameters]))
    want = fit_wanted('f', effects, returned, parameters, reach)
    want = 'stops: ' + want if want else None
    return [] if stop == want else ['%r with %r and %r gives %r, not %r' % (effects, returned, parameters, stop, want)]


def fit_forced():
    note, pointer, plain = ('take', 'note', 'result', False), ('char *const', True), ('int', False)
    return [([note], ('void', False), []), ([('take', 'note', 'result.part', False)], ('void', False), [plain]),
            ([('take', 'note', '*1', False)], plain, [plain]),
            ([('give', 'note', '*2', False)], plain, [pointer, plain]),
            ([('give', 'memory', '1', True)], plain, [plain]), ([('give', 'memory', '1', True)], plain, []),
            ([('take', 'memory', 'result', True)], plain, []),
            ([('move', 'memory', None, True)], ('struct s', False), []),
            ([('take', 'note', '*3', False)], plain, [pointer]), ([note], ('void *restrict', True), [pointer])]


def counter_effects(draw, count, kinds):
    effects = []
    for _ in range(1 + next(draw) % 3):
        act, number, field = pick(draw, ('take', 'give')), str(1 + next(draw) % count), pick(draw, FIELDS)
        places = ('result', 'result.' + field, '*' + number, '*%s.%s' % (number, field), number) if act == 'take' \
            else (number, '*' + number, 'result')
        effect = (act, pick(draw, kinds), pick(draw, places), False)
        effects += [] if effect in effects else [effect]
    return effects


def declared_of(draw, effects, count):
    places = [place for _, _, place, _ in effects]
    fields = any(place.startswith('result.') for place in places)
    results = any(place.startswith('result') for place in places)
    returned = 'struct sheet' if fields else 'void *' if results else pick(draw, ('void', 'int'))
    parameters = []
    for number in map(str, range(1, count + 1)):
        deref = [place for place in places if place.lstrip('*').partition('.')[0] == number and place[0] == '*']
        parameters.append('struct sheet *' if any('.' in one for one in deref) else 'void *' if deref
                          else pick(draw, ('int', 'void *')))
    if next(draw) % 6 == 0:
        derefs = [index for index, kind in enumerate(parameters) if kind.endswith('*')]
        if results or not derefs:
            returned = 'void'
        else:
            parameters[pick(draw, derefs)] = 'int'
    return returned, parameters


def counter_made(draw, work):
    kinds = ['memory'] + ['k%d' % index for index in range(1 + next(draw) % 3)]
    if next(draw) % 8 == 0:
        effects, returned, parameters = [('move', 'memory', None, True)], 'void *', ['void *', 'unsigned long']
    else:
        count = 1 + next(draw) % 4
        effects = counter_effects(draw, count, kinds)
        returned, parameters = declared_of(draw, effects, count)
    variadic = next(draw) % 10 == 0
    return 'f', effects, kinds, returned, parameters, variadic, state_drawn(draw, effects, returned, parameters)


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
        one = state['args'][int(number) - 1] if place and place[0] == '*' else {}
        if one and 'null' in one and not one['null']:
            written = value_drawn(draw)
            one['after'].update({field: written} if field else dict.fromkeys(FIELDS, written if act == 'take' else 0))
    return state


def read_of(record, field):
    return record[field] if field else any(record.values())


def effect_value(act, place, state):
    number, _, field = place.lstrip('*').partition('.')
    if number == 'result':
        return read_of(state['r'], field)
    one = state['args'][int(number) - 1]
    if place[0] == '*':
        return not one['null'] and read_of(one['before' if act == 'give' else 'after'], field)
    return one['value'] if 'value' in one else not one['null']


def counter_wanted(effects, kinds, state, reach):
    want = [0] * (len(kinds) + 1)
    if effects[0][0] == 'move':
        size, block, r = state['args'][1]['value'], state['args'][0], read_of(state['r'], None)
        want[-1] += reach.add('realloc-zero', 1) if not size else 0
        want[0] += reach.add('realloc-take', 1) if block['null'] and r else 0
        return want
    for act, kind, place, _ in effects:
        value = bool(effect_value(act, place, state))
        want[kinds.index(kind)] += (1 if act == 'take' else -1) if value else 0
        counted_reach(act, kind, place, state, value, reach)
    return want


def counted_reach(act, kind, place, state, value, reach):
    number, _, field = place.lstrip('*').partition('.')
    one = state['args'][int(number) - 1] if number != 'result' else None
    if one and 'null' in one and place[0] == '*':
        reach['null'] += one['null']
        moved = not one['null'] and bool(read_of(one['before'], field)) != bool(read_of(one['after'], field))
        reach[act + '-through-moved'] += moved
    if field:
        record = state['r'] if one is None else one['after']
        reach['field-differs'] += (one is None or not one['null']) and bool(record[field]) != any(record.values())
    reach['slot-nonmemory'] += value and kind != 'memory'
    reach[act + '-counted'] += value
    reach['result-' + act] += number == 'result'


def term_value(term, run, state):
    if term == 'r' or term.startswith('r.'):
        if not run['set']:
            raise Fault('reads r before the call sets it')
        return read_of(state['r'], term[2:])
    match = re.fullmatch(r'\(\*a([0-9]+)\)(?:\.(\w+))?|a([0-9]+)', term)
    if not match:
        raise Fault('reads %s, which the rule does not know' % term)
    one = state['args'][int(match.group(1) or match.group(3))]
    if match.group(3):
        return one['value'] if 'value' in one else not one['null']
    if one.get('null', True):
        raise Fault('reads through argument %s when it is null' % match.group(1))
    return read_of(one[run['phase']], match.group(2))


def held_of(condition, run, state):
    for term in condition.split(' && '):
        negated, term = term.startswith('!'), term.lstrip('!')
        match = re.fullmatch(r'c23b_l_held\(&\((.+)\), sizeof\((.+)\)\)', term)
        if match and match.group(1) != match.group(2):
            raise Fault('reads %s and measures %s' % match.groups())
        if bool(term_value(match.group(1) if match else term, run, state)) == negated:
            return False
    return True


def head_checked(lines, name, parameters, returned):
    wanted = ', '.join('typeof(%s) a%d' % (kind, index) for index, kind in enumerate(parameters)) or 'void'
    head = re.fullmatch(r'static typeof\(.*\) c23b_l_%s\((.*)\)' % name, lines[0])
    if not head or head.group(1) != wanted or lines[1] != '{' or lines[-1] != '}':
        raise Fault('has the head %r, not the head of a counter with (%s)' % (lines[0], wanted))
    if (lines[-2] == 'return (r);') != (returned != 'void'):
        raise Fault('ends with %r, and its function gives %s' % (lines[-2], returned))


def call_run(call, run, name, parameters, returned):
    if call.group(2, 3) != (name, ', '.join('a%d' % index for index in range(len(parameters)))):
        raise Fault('calls %s(%s)' % call.group(2, 3))
    if bool(call.group(1)) != (returned != 'void') or (call.group(1) == 'r = ' and not run['declared']):
        raise Fault('calls with %r, and its function gives %s' % (call.group(1), returned))
    run.update(phase='after', calls=run['calls'] + 1, set=bool(call.group(1)))


def counter_run(text, made):
    name, _, kinds, returned, parameters, _, state = made
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    head_checked(lines, name, parameters, returned)
    run, kept, held = {'phase': 'before', 'calls': 0, 'set': False, 'declared': False}, [0] * (len(kinds) + 1), None
    for line in lines[2:-1]:
        test, kept_at = re.fullmatch(r'if \((.+)\)', line), re.fullmatch(r'c23b_l_kept\[([0-9]+)\](\+\+|--);', line)
        call = re.fullmatch(CALL, line)
        if test:
            held = held_of(test.group(1), run, state)
        elif kept_at:
            kept[int(kept_at.group(1))] += (1 if kept_at.group(2) == '++' else -1) if held is not False else 0
            held = None
        elif call:
            call_run(call, run, name, parameters, returned)
        elif re.fullmatch(r'typeof\(.*\) r;', line) and not run['calls']:
            run['declared'] = True
        elif line != 'return (r);' or not run['set']:
            raise Fault('has a line that the rule does not know: %s' % line)
    if run['calls'] != 1:
        raise Fault('calls the function %d times' % run['calls'])
    return kept


def counter_judged(leaks, made, work, reach):
    name, effects, kinds, returned, parameters, variadic, state = made
    _, stop, text = result_of(lambda: leaks.counter_of(name, effects, kinds, (returned, parameters, variadic,
                                                                          parameters)))
    misfit = fit_wanted(name, effects, (returned, returned.endswith('*')), [(one, one.endswith('*'))
                                                                            for one in parameters], Reach())
    if variadic or misfit:
        want = 'stops: ' + reach.add('variadic' if variadic else 'misfit', '%s takes a list of arguments of no fixed '
                                     'length' % name if variadic else misfit)
        return [] if stop == want else ['%r with %r and %r gives %r, not %r' % (effects, returned, parameters, stop,
                                                                             want)]
    if stop:
        return ['%r with %r and %r gives %r' % (effects, returned, parameters, stop)]
    reach['arguments'] += bool(parameters)
    reach['result-read'] += returned != 'void'
    try:
        got = counter_run(text, made)
    except Fault as fault:
        return ['the counter of %r %s' % (effects, fault)]
    want = counter_wanted(effects, kinds, state, reach)
    return [] if got == want else ['the counter of %r in %r gives %r, not %r' % (effects, state, got, want)]


def pointee(null, before, after=None):
    return {'null': null, 'before': before, 'after': dict(before, **(after or {}))}


def counter_forced():
    kinds, two = ['memory', 'k0', 'k1'], {'part': 5, 'pad': 0}
    return [('f', [('give', 'k1', '*1', False), ('take', 'k1', '*2.part', False)], kinds, 'void',
             ['void *', 'struct sheet *'], False, {'r': None, 'args': [
                 pointee(False, two, {'part': 0}), pointee(False, {'part': 0, 'pad': 7})]}),
            ('f', [('take', 'k0', '*1', False), ('take', 'k0', '*2', False)], kinds, 'int', ['void *', 'void *'],
             False, {'r': {'part': 1, 'pad': 0}, 'args': [pointee(False, two, {'part': 0}), pointee(True, two)]}),
            ('f', [('take', 'memory', 'result', False), ('give', 'k1', 'result', False), ('take', 'k0', '1', False)],
             kinds, 'void *', ['int'], False, {'r': {'part': 3, 'pad': 0}, 'args': [{'value': 4}]}),
            ('realloc', [('move', 'memory', None, True)], kinds, 'void *', ['void *', 'unsigned long'], False,
             {'r': {'part': 8, 'pad': 0}, 'args': [pointee(False, two), {'value': 0}]}),
            ('realloc', [('move', 'memory', None, True)], kinds, 'void *', ['void *', 'unsigned long'], False,
             {'r': {'part': 8, 'pad': 0}, 'args': [pointee(True, two), {'value': 16}]}),
            ('f', [('take', 'k0', '*1', False)], kinds, 'void', ['void *'], True, {}),
            ('f', [('take', 'k0', '*1', False)], kinds, 'void', ['int'], False, {}),
            ('f', [('take', 'k0', 'result', False)], kinds, 'void', [], False, {})]


def line_drawn(draw, files, slots):
    name = pick(draw, files + ['src/none.c'])
    counts = [pick(draw, (0, 0, 0, 0, 0, 1, 2, -1)) for _ in range(slots - 1)] + [pick(draw, (0,) * 5 + (1,))]
    if next(draw) % 14:
        return name, ' '.join(map(str, counts)), counts
    return name, ' '.join(map(str, pick(draw, (counts[:-1], counts + [0], counts[:-1] + ['x'], counts[:-1] + ['1.5'],
                                               [''])))), None


def entry_drawn(draw, kinds):
    entry = {'rule': 'leaks', 'path': pick(draw, ENTRY_PATHS), 'kind': pick(draw, kinds), 'why': 'by design'}
    entry.update({'case': pick(draw, ('*', 'kept', 't*'))} if next(draw) % 2 else {})
    entry.update({'system': pick(draw, ('here', 'elsewhere'))} if next(draw) % 3 == 0 else {})
    entry.pop('why') if next(draw) % 8 == 0 else None
    return entry, '.toolchain/project.toml:%d' % (1 + next(draw) % 40)


def report_made(draw, work):
    kinds = list(dict.fromkeys(['memory'] + [pick(draw, ('box_open', 'note', 'part')) for _ in range(next(draw) % 3)]))
    files = sorted({pick(draw, ('src/a.c', 'src/b.c', 'tests/t.c')) for _ in range(1 + next(draw) % 3)})
    cases = []
    for name in sorted({pick(draw, ('whole', 'kept', 'two', 'lone')) for _ in range(4)}):
        lines = [line_drawn(draw, files, len(kinds) + 1) for _ in range(next(draw) % 4)]
        if next(draw) % 5 == 0:
            lines.insert(0, ('src/n\xffne.c', '1', [1]))
        ending = '\r\n' if next(draw) % 4 == 0 else '\n'
        cases.append((name, pick(draw, ('tests/cases/a.toml', 'tests/cases/b.toml')),
                      lines if next(draw) % 6 else None, ending))
    return kinds, files, cases, [entry_drawn(draw, kinds) for _ in range(next(draw) % 4)], next(draw) % 4 == 0


class Lines:
    def __init__(self, path, data):
        self.path, self.data = path, data

    def is_file(self):
        return self.data is not None

    def read_text(self, encoding, errors):
        return self.data.decode(encoding, errors).replace('\r\n', '\n')

    def as_posix(self):
        return self.path.as_posix()


def case_written(work, index, lines, ending, real, reach):
    path = work / ('%d.leaks' % index)
    text = None if lines is None else b''.join(('%s %s%s' % (name, counts, ending)).encode('utf-8').replace(
        b'\xc3\xbf', b'\xff') for name, counts, _ in lines)
    reach['crlf'] += ending == '\r\n' and bool(lines)
    reach['bad-byte'] += b'\xff' in (text or b'')
    if not real:
        return Lines(path, text)
    reach['real'] += 1
    path.unlink(missing_ok=True) if text is None else path.write_bytes(text)
    return path


def matched(kept, name, file, kind):
    return [one for one in kept if one[0]['kind'] == kind and fnmatch.fnmatch(name, one[0].get('case', '*'))
            and fnmatch.fnmatch(file, one[0]['path'])]


def excuse_reach(kept, name, file, kind, reach):
    near = [one for one in kept if one[0]['kind'] == kind and fnmatch.fnmatch(file, one[0]['path'])]
    here = [one for one in matched(kept, name, file, kind) if one[0].get('system', 'here') == 'here']
    reach['system-other'] += not here and any(one[0].get('system') == 'elsewhere' for one in matched(
        kept, name, file, kind))
    reach['case-other'] += not here and any(not fnmatch.fnmatch(name, one[0].get('case', '*')) for one in near)
    reach['system-here'] += any(one[0].get('system') == 'here' for one in here)
    reach['double-match'] += len(here) > 1
    return here[0] if here else None


def case_faults(name, file, sums, kinds, kept, reach):
    own, excuses = [], 0
    for kind, count in zip(kinds, sums):
        entry = excuse_reach(kept, name, file, kind, reach) if count > 0 else None
        if entry:
            entry[2] += 1
            excuses += 1
        own += ['leaks: %s keeps %d %s' % (name, count, kind)] if count > 0 and not entry else []
        if count < 0:
            own.append(reach.add('gives-back', 'leaks: %s gives back %d %s that it did not take' % (name, -count,
                                                                                                    kind)))
    if sums[-1]:
        own.append(reach.add('realloc-zero', 'leaks: %s calls realloc with 0 bytes' % name))
    return own, excuses


def sums_of(lines, files, slots, reach):
    sums = [0] * slots
    for name, _, counts in lines or []:
        if name not in files:
            reach['foreign-counts'] += counts is None or any(counts)
            continue
        if counts is None:
            raise Fault('a line of %s does not match its counts' % name)
        sums = [one + two for one, two in zip(sums, counts)]
    return sums


def report_wanted(made, paths, reach):
    kinds, files, cases, entries, _ = made
    wrong = ["%s: the exception for '%s' states no why" % (place, entry['path']) for entry, place in entries
             if 'why' not in entry]
    kept, faults, balanced, exempt = [[entry, place, 0] for entry, place in entries if 'why' in entry], [], 0, 0
    empty = sum(not any(name in files for name, _, _ in lines or []) for _, _, lines, _ in cases)
    for (name, file, lines, _), path in zip(cases, paths):
        try:
            sums = sums_of(lines, files, len(kinds) + 1, reach)
        except Fault as fault:
            return '', reach.add('spoiled', 'stops: %s: %s' % (path.as_posix(), fault))
        own, excuses = case_faults(name, file, sums, kinds, kept, reach)
        faults += own
        balanced, exempt = balanced + (not own and not excuses), exempt + (not own and bool(excuses))
    stale = wrong + ["%s: leaks the exception for '%s' excuses nothing" % (place, entry['path'])
                     for entry, place, hits in kept if not hits and entry.get('system', 'here') == 'here']
    reach['stale'] += len(stale) - len(wrong)
    reach['no-why'] += len(wrong)
    reach['exempt'] += exempt
    out = ''.join(line + '\n' for line in faults + stale)
    out += 'leaks: %d cases, %d give back what they take%s\n' % (len(cases), balanced, ', %d exempt' % exempt
                                                                 if exempt else '')
    out += reach.add('ran-none', 'leaks: %d of the cases ran no counted file\n' % empty) if empty else ''
    return out, 'stops: ' + STOP % (len(cases) - balanced - exempt, len(stale)) if faults or stale else None


def report_judged(leaks, made, work, reach):
    kinds, files, cases, entries, real = made
    paths = [case_written(work, index, lines, ending, real, reach) for index, (_, _, lines, ending)
             in enumerate(cases)]
    origins = sys.modules['shared'].ORIGIN
    for entry, place in entries:
        origins[id(entry)] = place
    listed = [(name, file, path) for (name, file, _, _), path in zip(cases, paths)]
    try:
        got = result_of(lambda: leaks.report_leaks(files, kinds, listed, [entry for entry, _ in entries], 'here'))[:2]
    finally:
        for entry, _ in entries:
            origins.pop(id(entry), None)
    want = report_wanted(made, paths, reach)
    return [] if got == want else ['the report of %r with %r gives %r, not %r' % (cases, entries, got, want)]


def entry_of(kind, place, **more):
    return dict({'rule': 'leaks', 'path': '*', 'kind': kind, 'why': 'by design'}, **more), place


def report_forced():
    files, kept = ['src/a.c'], [('src/a.c', '1 0', [1, 0])]
    one = [('kept', 'tests/cases/a.toml', kept, '\n')]
    bad = [('src/none.c', '3 0', [3, 0]), ('src/n\xffne.c', '1', [1])]
    made = [(['memory'], files, one, [entry_of('memory', 'p:1', system='elsewhere')]),
            (['memory'], files, one, [entry_of('memory', 'p:2', case='other')]),
            (['memory'], files, one, [entry_of('memory', 'p:3', system='here')]),
            (['memory'], files, one, [entry_of('memory', 'p:4'), entry_of('memory', 'p:5', case='k*')]),
            (['memory'], files, one, [({'rule': 'leaks', 'path': '*', 'kind': 'memory'}, 'p:6')]),
            (['memory'], files, [('two', 'a', [('src/a.c', '-1 1', [-1, 1])], '\r\n')], []),
            (['memory'], files, [('two', 'a', bad, '\n')], []),
            (['memory'], files, [('two', 'a', [('src/a.c', '1', None)], '\n')], []),
            (['memory'], files, [('two', 'a', kept + [('src/a.c', '0 0', [0, 0])], '\r\n')], [])]
    return [one + (True,) for one in made]


def flags_made(draw, work):
    return {'broken': next(draw) % 4 == 0, 'toolchain': next(draw) % 4 == 0, 'branches': next(draw) % 4 == 0,
            'copies': pick(draw, (None, None, None, 1, 3)), 'rounds': pick(draw, (None, None, None, 2))}


def tallied_stop(test, flags):
    args = argparse.Namespace(part=None, group=None, k=None, built=False, **flags)
    try:
        return result_of(lambda: test.tallied(args))[1]
    except Reached:
        return digests.gave(None)


def flags_judged(test, made, work, reach):
    refused = any(made.values())
    reach['refused' if refused else 'passed'] += 1
    reach['branches-only'] += bool(made['branches']) and not any(value for key, value in made.items()
                                                                 if key != 'branches')
    stop, want = tallied_stop(test, made), 'stops: ' + FLAGS if refused else None
    return [] if stop == want else ['%r gives %r, not %r' % (made, stop, want)]


def flags_forced():
    plain = {'broken': False, 'toolchain': False, 'branches': False, 'copies': None, 'rounds': None}
    return [plain] + [dict(plain, **{key: value}) for key, value in (('broken', True), ('toolchain', True),
                                                                      ('branches', True), ('copies', 1), ('rounds', 2))]


def refusal_cases(work):
    fit = [('give', 'memory', '1', True)]
    return [
        ('kinded', ('k0', {'takes': {'f0': '0'}}), '[leaks.kinds.k0]: f0 cannot take at 0'),
        ('kinded', ('k0', {'gives': {'f0': 'result.part'}}), '[leaks.kinds.k0]: f0 cannot give back at result.part'),
        ('kinded', ('k0', {'moves': {}, 'hands': {}}), '[leaks.kinds.k0]: a kind has no key hands moves'),
        ('fitted', ([('take', 'memory', 'result', True)], 'int', []),
         'f takes a resource, and does not give a pointer'),
        ('fitted', (fit, 'int', ['int']), 'f gives back a resource, and does not get a pointer first'),
        ('fitted', ([('take', 'k0', 'result', False)], 'void', []), 'f gives no result'),
        ('fitted', ([('take', 'k0', '*2', False)], 'int', ['int *']), 'f has no argument 2'),
        ('fitted', ([('take', 'k0', '*1', False)], 'int', ['int']), 'f does not get a pointer as argument 1'),
        ('counter_of', (fit, ['memory'], ('void', ['void *'], True, ['void *'])),
         'f takes a list of arguments of no fixed length'),
        ('counted_effects', ({'leaks': {'with': ['gone.toml']}}, {'root': str(work)}),
         '[leaks] with: %s is not there' % (work / 'gone.toml').as_posix()),
        ('report_leaks', (['src/a.c'], ['memory'], [('two', 'a', work / 'spoiled.leaks')], [], 'here'),
         '%s: a line of src/a.c does not match its counts' % (work / 'spoiled.leaks').as_posix()),
        ('report_leaks', (['src/a.c'], ['memory'], [('two', 'a', work / 'kept.leaks')], [], 'here'), STOP % (1, 0),
         'leaks: two keeps 1 memory\nleaks: 1 cases, 0 give back what they take\n'),
        ('tallied', {'broken': True, 'toolchain': False, 'branches': False, 'copies': None, 'rounds': None}, FLAGS)]


def refused_of(tools, call, given):
    leaks, test = tools
    if call == 'tallied':
        return '', tallied_stop(test, given)
    if call == 'kinded':
        names = {'g': [('take', 'k0', 'result', False)]}
        out, stop, _ = result_of(lambda: leaks.kinded(names, *given))
        return out + ('' if names == {'g': [('take', 'k0', 'result', False)]} else 'changed %r' % names), stop
    if call == 'fitted':
        return result_of(lambda: leaks.fitted('f', *given))[:2]
    if call == 'counter_of':
        return result_of(lambda: leaks.counter_of('f', *given))[:2]
    return result_of(lambda: getattr(leaks, call)(*given))[:2]


def refusals_checked(tools, work):
    (work / 'gone.toml').unlink(missing_ok=True)
    (work / 'spoiled.leaks').write_text('src/a.c 1\n', encoding='utf-8')
    (work / 'kept.leaks').write_text('src/a.c 1 0\n', encoding='utf-8')
    lines = []
    for call, given, text, *said in refusal_cases(work):
        out, stop = refused_of(tools, call, given)
        if (out, stop) != (''.join(said), 'stops: ' + text):
            lines.append('%s of %r gives %r and %r, not the text %r and the output %r' % (call, given, out, stop, text,
                                                                                         ''.join(said)))
    return len(refusal_cases(work)), lines


RULES = {'effects': (effects_made, effects_judged, effects_forced), 'places': (places_made, places_judged,
                                                                              places_forced),
         'fit': (fit_made, fit_judged, fit_forced), 'counters': (counter_made, counter_judged, counter_forced),
         'reports': (report_made, report_judged, report_forced), 'flags': (flags_made, flags_judged, flags_forced)}


def judged(judge, tool, made, home, reach):
    try:
        return judge(tool, made, home, reach)
    except Exception as error:
        return ['the rule stops on %r: %s: %s' % (made, type(error).__name__, error)]


def forced_run(rule, tool, work, reach):
    if rule == 'refusals':
        return refusals_checked(tool, work)
    _, judge, forced = RULES[rule]
    lines = [line for made in forced() for line in judged(judge, tool, made, work, reach)]
    return len(forced()), lines


def checked(tools, words, seeds, work):
    rule, mode = (words + ['', ''])[:2]
    if rule not in RULES and rule != 'refusals':
        return print('no rule %r: the rules are %s, refusals' % (rule, ', '.join(RULES)))
    tool, reach, failed, given = tool_of(tools, mode, rule), Reach(), 0, []
    digests.fresh()
    for seed in seeds if rule in RULES else []:
        make, judge, _ = RULES[rule]
        draw, home = drawn(seed), work / str(seed)
        home.mkdir(parents=True, exist_ok=True) if rule in ('effects', 'reports') else None
        lines = []
        for _ in range(INPUTS):
            made = make(draw, home)
            digests.seen(made, folder=home)
            lines += judged(judge, tool, made, home, reach)
        given.append(digests.taken(work))
        failed += 1 if lines else 0
        for line in lines:
            print('seed %d: the %s: %s' % (seed, rule, line))
    (work / 'forced').mkdir(parents=True, exist_ok=True)
    count, lines = forced_run(rule, tool, work / 'forced', reach)
    for line in lines:
        print('the forced inputs: %s' % line)
    if rule in RULES:
        print(digests.line_of(given))
        print('the %s: %d seeds, %d fail' % (rule, len(seeds), failed))
    print('the forced inputs: %d, %d fail' % (count, len(lines)))
    for kind in sorted(reach):
        print('the reach of %s: %d' % (kind, reach[kind]))


def main():
    root, seeds_file, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    seeds = [int(one) for one in seeds_file.read_text(encoding='utf-8').split()] if seeds_file.is_file() else []
    tools = (root / '.toolchain' / 'tools').resolve()
    sys.path.insert(0, str(tools))
    for name in ('shared', 'rewrite', 'leaks'):
        __import__(name)
    for number, line in enumerate(sys.stdin, 1):
        print('row %d:' % number)
        checked(tools, line.split(), seeds, work / ('row%d' % number))
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
