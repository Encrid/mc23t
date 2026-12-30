# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""resource_leaks counts what the code takes and gives back, in a copy of it.

It needs no tool of the system, so it runs on each target. It can count a
handle of a library as well as memory.

counted_effects  Reads which function takes and which one gives back. A project
                 adds its own with [leaks].
counter_of       A call counts only if its value is not zero, since a call that
                 failed took nothing.
tested           The tests count too. A test that frees a block of the code
                 gives it back.
report_leaks     realloc with 0 bytes is a fault, since C23 does not define it.
"""
import re
from pathlib import Path

from building.syntax_tree_steps import each
from core.report import die, known
from core.settings import tables
from instrumenting import code_rewriter, csharp_rewriter, failing_calls
from instrumenting.csharp_rewriter import DROPPED, is_csharp

BUILT = {**dict.fromkeys(('malloc', 'calloc', 'aligned_alloc', 'strdup', 'strndup'), ('take', 'memory', 'result')),
         'realloc': ('move', 'memory', None), 'free': ('give', 'memory', '1')}
PLACES = {'take': re.compile(r'result(\.[A-Za-z_]\w*)?|\*?[1-9][0-9]*|\*[1-9][0-9]*\.[A-Za-z_]\w*'),
          'give': re.compile(r'result|\*?[1-9][0-9]*')}
VERBS = {'take': 'take', 'give': 'give back'}
PREFIX = 'c23b_l_'
TESTED = '    if (%s' + PREFIX + 'held(&(%s), sizeof(%s)))\n        %skept[%d]%s;\n'
COUNT = re.compile(r'-?[0-9]+')
QUALIFIED = re.compile(r'(\s*\b(?:const|volatile|restrict|__restrict|__restrict__)\b)+$')
COUNTS = r'''#ifdef __wasm__
[[gnu::section("c23l"), gnu::used]] static struct {
    unsigned slots;
    unsigned length;
    _Atomic long long kept[%(slots)d];
    char path[%(size)d];
} %(p)schunk = { %(slots)du, %(length)du, {}, "%(name)s" };
static _Atomic long long *const %(p)skept = %(p)schunk.kept;
#else
static _Atomic long long %(p)skept[%(slots)d];
#endif
[[maybe_unused]] static bool %(p)sheld(const void *at, typeof(sizeof(0)) size)
{
    const unsigned char *byte = at;

    for (typeof(sizeof(0)) i = 0; i < size; i++)
        if (byte[i])
            return (true);
    return (false);
}
'''


def counted_effects(config, values):
    every = tables(config, values, 'leaks')
    names ={name: [role + (True,)] for name, role in BUILT.items()}
    for table in every:
        for take in table.get('memory', []):
            names[take] = [('take', 'memory', 'result', True)]
        for take, give in table.get('pairs', {}).items():
            names[take], names[give] = [('take', take, 'result', True)], [('give', take, '1', True)]
    for table in every:
        for kind, acts in table.get('kinds', {}).items():
            kinded(names, kind, acts)
    return names, list(dict.fromkeys(['memory', *(DROPPED if is_csharp(config) else ())] + [kind for table in every
                                                   for kind in [*table.get('pairs', {}), *table.get('kinds', {})]]))


def kinded(names, kind, acts):
    known(acts, 'kind', '[leaks.kinds.%s]' % kind)
    for act in ('take', 'give'):
        for name, places in acts.get(act + 's', {}).items():
            for place in map(str, places if isinstance(places, list) else [places]):
                if not PLACES[act].fullmatch(place):
                    die('[leaks.kinds.%s]: %s cannot %s at %s' % (kind, name, VERBS[act], place))
                effects = names.setdefault(name, [])
                if (act, kind, place, False) not in effects:
                    effects.append((act, kind, place, False))


def pointer(kind):
    return QUALIFIED.sub('', kind).endswith('*')


def fitted(name, effects, returned, parameters):
    for act, _, place, strict in effects:
        if strict and act != 'give' and not pointer(returned):
            die('%s takes a resource, and does not give a pointer' % name)
        if strict and act == 'give' and not (parameters and pointer(parameters[0])):
            die('%s gives back a resource, and does not get a pointer first' % name)
        if place and place.startswith('result') and returned == 'void':
            die('%s gives no result' % name)
        if place is None or place.startswith('result'):
            continue
        number = int(place.lstrip('*').partition('.')[0])
        if number > len(parameters):
            die('%s has no argument %d' % (name, number))
        if place.startswith('*') and not pointer(parameters[number - 1]):
            die('%s does not get a pointer as argument %d' % (name, number))


def tested(effect, kinds):
    act, kind, place, _ = effect
    number, _, field = place.lstrip('*').partition('.')
    value = 'r' if number == 'result' else 'a%d' % (int(number) - 1)
    guard = value + ' && ' if place.startswith('*') else ''
    value = ('(*%s)' % value if guard else value) + ('.' + field if field else '')
    return TESTED % (guard, value, value, PREFIX, kinds.index(kind), '++' if act == 'take' else '--')


def counter_of(name, effects, kinds, declaration):
    head, call = code_rewriter.signed(name, declaration, PREFIX)
    returned, parameters, _, _ = declaration
    fitted(name, effects, returned, parameters)
    if effects[0][0] == 'move':
        body = ('    typeof(%s) r;\n\n    if (!a1)\n        %skept[%d]++;\n    r = %s;\n    if (!a0 && r)\n'
                '        %skept[%d]++;\n    return (r);\n'
                % (call, PREFIX, len(kinds), call, PREFIX, kinds.index(effects[0][1])))
        return head + body + '}\n'
    before = ''.join(tested(one, kinds) for one in effects if one[0] == 'give' and one[2] != 'result')
    after = ''.join(tested(one, kinds) for one in effects if one[0] == 'take' or one[2].startswith('result'))
    if returned == 'void':
        return head + before + '    %s;\n' % call + after + '}\n'
    return head + before + '    typeof(%s) r = %s;\n\n' % (call, call) + after + '    return (r);\n}\n'


def counting_layer(text, path, used, ends, declared, names, kinds):
    text += b'\n'
    at = code_rewriter.included(text)
    slots = len(kinds) + 1
    values = {'p': PREFIX, 'slots': slots, 'name': path, 'length': len(path), 'size': len(path) + 1, 'kept': 'kept'}
    places = {name: max(at, text.index(b'\n', ends[name]) + 1) if name in ends else at for name in used}
    blocks = [(places[name], code_rewriter.RENAME % {'p': PREFIX, 'n': name}) for name in used]
    tail = ''.join('#pragma pop_macro("%s")\n' % name for name in used) + COUNTS % values
    tail += ''.join(counter_of(name, names[name], kinds, declared[name]) for name in used)
    return blocks, tail, code_rewriter.writer(values)


def layers_of(config, values, phases=None):
    names, kinds = counted_effects(config, values)
    calls = failing_calls.failing_calls(config, values)
    callbacks = {name for name, effects in names.items()
                 if any((act, place) == ('give', 'result') or (act == 'take' and place[0].isdigit())
                        for act, _, place, _ in effects)}
    root, layers = Path(values['root']), {}
    files = code_rewriter.united(each(config, values, lambda top, path, tree: code_rewriter.found(
        top, path, tree, {**calls, **names}, callbacks), True,
                                      mark=code_rewriter.mark_of({**calls, **names}, callbacks),
                                      names={**calls, **names}))
    if phases:
        phases.done('the trees')
    for (path, used, declared, ends), parts in files:
        layers[path] = [], ''
        if not used:
            continue
        text = (root / path).read_bytes()
        failing = [name for name in used if name in calls and path.startswith('src/')]
        first, end = failing_calls.layer(text, failing, declared, calls, parts, Path(path).as_posix())
        blocks, tail, writer = counting_layer(text, path, [name for name in used if name in names], ends, declared,
                                              names, kinds)
        layers[path] = first + blocks, tail + end + writer
    return layers, kinds


def counted(config, values, phases=None):
    root, where = Path(values['root']), code_rewriter.new_tree(values, 'leaks')
    layers, kinds = layers_of(config, values, phases)
    code_rewriter.copy_area(root, where, layers)
    for path, layer in layers.items():
        if layer[1]:
            (where / path).write_bytes(code_rewriter.layered((root / path).read_bytes(), layer))
    more = csharp_rewriter.copied_csharp(config, values, 'leaks', failing_calls.results_of_calls(
        failing_calls.failing_calls(config, values)), kinds=kinds)[1]
    if phases:
        phases.done('the rewrite')
    return [path for path, layer in layers.items() if layer[1]] + more, kinds


def added(path, files, slots):
    sums, found = [0] * slots, 0
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines() if path.is_file() else []
    for line in lines:
        name, _, rest = line.partition(' ')
        if name not in files:
            continue
        counts = rest.split(' ')
        if len(counts) != slots or not all(COUNT.fullmatch(one) for one in counts):
            die('%s: a line of %s does not match its counts' % (path.as_posix(), name))
        sums, found = [one + int(two) for one, two in zip(sums, counts)], found + 1
    return sums, found


def report_leaks(files, kinds, cases):
    faults, balanced, empty = [], 0, 0
    for name, path in cases:
        (sums, lines), own = added(path, files, len(kinds) + 1), []
        empty += not lines
        for kind, count in zip(kinds, sums):
            if count > 0:
                own.append('leaks: %s keeps %d %s' % (name, count, kind))
            elif count < 0:
                own.append('leaks: %s gives back %d %s that it did not take' % (name, -count, kind))
        if sums[-1]:
            own.append('leaks: %s calls realloc with 0 bytes' % name)
        faults += own
        balanced += not own
    for line in faults:
        print(line)
    print('leaks: %d cases, %d give back what they take' % (len(cases), balanced))
    if empty:
        print('leaks: %d of the cases ran no counted file' % empty)
    if faults:
        die('cases that do not give back what they take: %d' % (len(cases) - balanced))
