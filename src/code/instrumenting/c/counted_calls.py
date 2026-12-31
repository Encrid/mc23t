# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""counted_calls writes the layer of C that counts what the code takes and gives
back.

counted_effects  Reads which function takes and which one gives back. A project
                 adds its own with [leaks].
counter_of       A call counts only if its value is not zero, since a call that
                 failed took nothing.
tested           The tests count too. A test that frees a block of the code
                 gives it back.
"""
import re
from pathlib import Path

from building.c.syntax_tree_steps import each
from core.report import die
from core.settings import tables
from instrumenting.c import code_rewriter, refused_calls

BUILT = {**dict.fromkeys(('malloc', 'calloc', 'aligned_alloc', 'strdup', 'strndup'), ('take', 'memory', 'result')),
         'realloc': ('move', 'memory', None), 'free': ('give', 'memory', '1')}
PLACES = {'take': re.compile(r'result(\.[A-Za-z_]\w*)?|\*?[1-9][0-9]*|\*[1-9][0-9]*\.[A-Za-z_]\w*'),
          'give': re.compile(r'result|\*?[1-9][0-9]*')}
VERBS = {'take': 'take', 'give': 'give back'}
PREFIX = code_rewriter.COUNTING
TESTED = '    if (%s' + PREFIX + 'held(&(%s), sizeof(%s)))\n        %skept[%d]%s;\n'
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
    names = {name: [role + (True,)] for name, role in BUILT.items()}
    for table in every:
        for take in table.get('memory', []):
            names[take] = [('take', 'memory', 'result', True)]
        for take, give in table.get('pairs', {}).items():
            names[take], names[give] = [('take', take, 'result', True)], [('give', take, '1', True)]
    for table in every:
        for kind, acts in table.get('kinds', {}).items():
            kinded(names, kind, acts)
    return names


def kinded(names, kind, acts):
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


def counting_code(name, effects, kinds, declared, prefix=PREFIX):
    return ''.join(counter_of(name, effects, kinds, declaration, signed) for declaration, signed in zip(
        code_rewriter.versions_of(name, declared), code_rewriter.each_signed(name, declared, prefix)))


def counter_of(name, effects, kinds, declaration, signed):
    head, call = signed
    returned, parameters, _, _, _ = declaration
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


def counting_layer(text, path, used, ends, declared, names, kinds, rows):
    text += b'\n'
    at = code_rewriter.included(text)
    slots = len(kinds) + 1
    values = {'p': PREFIX, 'slots': slots, 'name': path, 'length': len(path), 'size': len(path) + 1, 'kept': 'kept'}
    places = {name: max(at, text.index(b'\n', ends[name]) + 1) if name in ends else at for name in used}
    blocks = [(places[name], ''.join((code_rewriter.DECLARED, code_rewriter.SAVED, code_rewriter.NAMED))
               % {'p': PREFIX, 'n': name}) for name in used]
    tail = ''.join('#pragma pop_macro("%s")\n' % name for name in used) + COUNTS % values
    tail += ''.join(counting_code(name, names[name], kinds, declared) for name in used)
    for (name, _), number in rows.items():
        tail += '#undef %s\n' % name + code_rewriter.NAMED % {
            'n': name, 'p': code_rewriter.prefix_of(refused_calls.PREFIX, number)}
        tail += counting_code(name, names[name], kinds, declared, code_rewriter.prefix_of(PREFIX, number))
    return blocks, tail, code_rewriter.writer(values)


def counting_layers(config, values, change, forms):
    names, kinds, calls = counted_effects(config, values), change.kinds, change.calls
    callbacks = {name for name, effects in names.items()
                 if any((act, place) == ('give', 'result') or (act == 'take' and place[0].isdigit())
                        for act, _, place, _ in effects)}
    root, layers = Path(values['root']), {}
    files = code_rewriter.united(root, each(
        config, values, lambda top, path, tree: forms.found(top, path, tree, {**calls, **names}, callbacks), True,
        mark=code_rewriter.mark_of({**calls, **names}, callbacks, forms.own),
        names={**calls, **names, **dict.fromkeys(forms.asked)}, language=forms.language), names)
    if change.phases:
        change.phases.done('the trees')
    for (path, used, declared, ends, places), parts in files:
        layers[path] = [], ''
        if not used:
            continue
        text = (root / path).read_bytes()
        failing = [one for one in places if one[0] in calls and path.startswith('src/')]
        first, end, named = refused_calls.layer(text, declared, calls, parts, Path(path).as_posix(), failing, names)
        change.places.update(named)
        rows = {key: number for key, number in code_rewriter.numbered(failing).items() if key[0] in names}
        both = {name for name, _ in rows}
        alone = [name for name in used if name in names and name not in both]
        blocks, tail, writer = counting_layer(text, path, alone, ends, declared, names, kinds, rows)
        declares = code_rewriter.wrappers_declared(text, failing, rows, PREFIX) if rows else []
        layers[path] = forms.worded((declares + first + blocks, tail + end + writer), declared)
    return layers
