# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_code makes programs with branches, and knows what each one writes and
which of its branches run.

A program is a list of functions. Each function takes a number and gives one.
The same value becomes a text in each language, and Model runs it here. So a
rule can compare a tool with the model, and needs no result by hand.

FORMS   1 row for each kind of program. mixed is a program of C++ that calls
        code of C, with 1 header for both.
Page    1 file. It keeps the line of each branch while it writes.
true_leaf
        A condition that is true in each case. Each forced step has it, so the
        report always names a side that no case reaches.
Model   Runs a program for 1 number. Its spots are the sides that it reached.
SYSTEM  A macro that the header sets, and a function that <stdlib.h> declares
        only with it. So no other text may include that header first.
FELL    How the code before a label can go on into it. The last way asks a
        condition first. C++ alone lets it stand without a block.
STEPS   What can stand in a function. HERE has the steps of C and C++ alone. A
        loop ends, since its limit is small.
lines   A step that only 1 language has: its lines, and what they do.
fixed   A condition that the build decides. The report names it, and does not
        count it.
MOST    The number of a case is smaller. So the first function never comes past
        the label of its wide `switch`, and the report names that way.
TOGETHER Runs a program of C# 2 times at once. Each one writes a line, and waits
        before its end for the end of its input. Then a program of C with 1
        argument runs as a whole, and after it both end at once. So its results
        always come between the start and the end of the 2 others. If its first
        word is a file, it has this file open all the time, and shares it. `-`
        is no file.
Program Its files, its artifacts and cases, and each side of each branch: the
        place, the text of the report, and whether a case reached it.
"""
import dataclasses
import sys

from instrumenting import drawn_sharp

NEAR, FAR = 'source', 'part'
LIMIT = 4
SAYS = {'function': {'true': 'no case calls this function'}, 'case': {'true': 'no case reaches this case'},
        'condition': {'false': 'no case makes this condition false', 'true': 'no case makes this condition true'},
        'past': {'true': 'no case gives this switch a value that no label has'},
        'value': {'null': 'no case gives null here', 'value': 'no case gives a value here'},
        'tree': {'tree': drawn_sharp.UNPROVED}}
C_TOP = '#include "{name}_part.{header}"\n\n#include <stdio.h>\n#include <stdlib.h>\n'
SYSTEM = ('_CRT_RAND_S 1', 'rand_s') if sys.platform == 'win32' else ('_GNU_SOURCE 1', 'secure_getenv')
C_PART = ('#ifndef {upper}_PART\n#define {upper}_PART\n#define %s\n\n#include <stdint.h>\n#include <stdlib.h>\n\n'
          'static_assert(sizeof(&%s) > 0);\nconstexpr int32_t {upper}_LIMIT = %d;\n'
          '#define {upper}_FALL [[fallthrough]]\n#define {upper}_FALLS() [[fallthrough]];\n'
          'enum {lower}_one_kind {{ {upper}_ONE, {upper}_TWO }};\n' % (*SYSTEM, LIMIT))
C_MAIN = '''
int main([[maybe_unused]] int count, char **words)
{{
    {end}((printf("{name} %d\\n", {call}(atoi(words[1]))) < 0) + (fflush(stdout) != 0));
}}'''
SHARP = 'namespace {title}Space;\n\npublic static class {title}%s\n{{\n\tpublic const int Limit = %d;\n'
SHARP_MAIN = '''
public static void Main( string[] words )
{{
    System.Console.WriteLine( $"{name} {{{call}( int.Parse( words[0] ) )}}" );
    _ = System.Console.In.ReadLine();{end}
}}
}}'''
SLANG_TOP = 'module {name};\n\nimport {name}_part;\n\n[[vk::binding(0, 0)]]\nRWStructuredBuffer<int> values;\n'
SLANG_PART = 'module {name}_part;\n\npublic static const int {upper}_LIMIT = %d;\n' % LIMIT
SLANG_MAIN = '''
[shader("compute")]
[numthreads(1, 1, 1)]
void add_number(uint3 id: SV_DispatchThreadID)
{{
    values[id.x] = {call}(values[id.x]);
}}'''
HALF = '''#ifndef {upper}_HALF
#define {upper}_HALF

#include <stdint.h>

#ifdef __cplusplus
extern "C" {{
#endif

int32_t {call}(int32_t a);

#ifdef __cplusplus
}}
#endif

#endif
'''
HALF_TOP = ('#include "{name}_half.h"\n\nenum {{ {upper}_LIMIT = %d }};\n'
            '#define {upper}_FALL [[fallthrough]]\n#define {upper}_FALLS() [[fallthrough]];\n'
            'enum {lower}_one_kind {{ {upper}_ONE, {upper}_TWO }};\n' % LIMIT)
HALF_MAIN = '#include "{name}_half.h"\n\n#include <stdio.h>\n#include <stdlib.h>\n' + C_MAIN + '\n'
ARTIFACT = '''[[artifact]]
name = "{name}"
kind = "{kind}"
sources = [{sources}]
{more}
'''
CASE = '''[[case]]
name = "{name} {given}"
run = [{run}]
process = "command"
kind = "whole"
catches = "a copy that does not do the same"
claims = {{ status = 0, line = ["{line}"] }}
false = {{ run = ["{{python}}", "-c", "print()"], breaks = "line" }}

'''

TOGETHER = '''import os, pathlib, subprocess, sys
results = pathlib.Path(sys.argv[1])
held = results.open('rb') if results.is_file() else None
if held and os.name == 'posix':
    import fcntl
    fcntl.flock(held, fcntl.LOCK_SH)
first = [subprocess.Popen(sys.argv[2:-2], stdin=subprocess.PIPE, stdout=subprocess.PIPE) for _ in range(2)]
for one in first:
    print(one.stdout.readline().decode().strip(), flush=True)
other = subprocess.run(sys.argv[-2:]).returncode
for one in first:
    one.stdin.close()
sys.exit(any([one.wait() for one in first]) or other)'''


@dataclasses.dataclass(frozen=True)
class Form:
    files: dict
    top: dict
    head: dict
    main: str
    run: str
    ends: tuple = ('',)
    bottom: dict = dataclasses.field(default_factory=dict)
    named: dict = dataclasses.field(default_factory=lambda: {NEAR: '{name}_{number}', FAR: '{name}_{number}'})
    limit: str = '{upper}_LIMIT'
    line: str = '{name} {value}'


NATIVE = {'top': {NEAR: C_TOP, FAR: C_PART}, 'main': C_MAIN, 'run': '"{{out}}/{name}{{exe}}", "{given}"',
          'head': {NEAR: 'static int32_t {call}(int32_t a)', FAR: 'static inline int32_t {call}(int32_t a)'},
          'ends': ('return ', 'exit', '_Exit'), 'bottom': {FAR: '\n#endif'}}
FORMS = {
    'c': Form({NEAR: '{name}.c', FAR: '{name}_part.h'}, **NATIVE),
    'cxx': Form({NEAR: '{name}.cpp', FAR: '{name}_part.hpp'}, **NATIVE),
    'csharp': Form({NEAR: '{title}.cs', FAR: '{title}Part.cs'},
                   {NEAR: SHARP % ('', LIMIT), FAR: SHARP % ('Part', LIMIT)},
                   dict.fromkeys((NEAR, FAR), 'public static int F{number}( int a )'), SHARP_MAIN,
                   '"{{csharp_run}}", "{{out}}/{name}.dll", "{given}"', ('', '\n    System.Environment.Exit( 0 );'),
                   {FAR: '}}'}, {NEAR: 'F{number}', FAR: '{title}Part.F{number}'}, 'Limit'),
    'slang': Form({NEAR: '{name}.slang', FAR: '{name}_part.slang'},
                  {NEAR: SLANG_TOP, FAR: SLANG_PART},
                  {NEAR: 'int {call}(int a)', FAR: 'public int {call}(int a)'}, SLANG_MAIN,
                  '"{{slang_run}}", "compute", "{{out}}/{name}.spv", "add_number", "1x1x1", "--with", "values {given}"',
                  line='values {value}'),
    'mixed': Form({NEAR: '{name}_half.c'}, {NEAR: HALF_TOP}, {NEAR: 'int32_t {call}(int32_t a)'}, HALF_MAIN,
                  '"{{out}}/{name}{{exe}}", "{given}"', NATIVE['ends'])}
DECIDES = FALLS = ('c', 'cxx', 'mixed')
TURNS, MOST = 2, 60
FELL = ('[[fallthrough]];', '[[fallthrough]] /* the next */ ;', '{upper}_FALL;', '{upper}_FALLS()',
        '[[fallthrough\n]];')
ASKED = {'c': 'if (a % 2) { [[fallthrough]]; } else { break; }', 'cxx': 'if (a % 2) [[fallthrough]]; else break;'}
ASKED['mixed'] = ASKED['c']
STEPS = ('add', 'choose', 'if', 'if', 'if', 'loop', 'switch')
HERE = ('fixed', 'entered', 'named', 'listed', 'wide')


class Drawing:
    def __init__(self, draw, language):
        self.draw, self.spots, self.falls, self.asked = draw, 0, language in FALLS, ASKED.get(language)
        self.own, self.outside = drawn_sharp.KINDS if language == 'csharp' else (), []
        self.steps = [*STEPS, *(HERE if language in DECIDES else ()), *(['lines'] if self.own else [])]
        count = 2 + draw.below(3)
        self.empty, self.functions = [], []
        for _ in range(count):
            self.functions.append(self.body(2))
            self.fill()
        self.functions[0] += self.forced(language)
        self.functions[0] += [('if', '&&', [self.leaf()], [('call', at)], []) for at in range(1, count)]
        self.split = count if language == 'mixed' else 1 + draw.below(count)

    def forced(self, language):
        always = [('choose', self.true_leaf(), 5, 1) for _ in range(4)]
        fixed = [('fixed', self.spot(), 1)] if language in DECIDES else []
        own = [('lines', *one(self.spot, self.true_leaf, test_of)) for one in self.own]
        if own:
            self.outside, made = drawn_sharp.types(self.spot, self.leaf, test_of)
            own.append(made)
        if not self.falls:
            return [*always, *own, ('switch', [self.labeled([at], 1, False) for at in (0, 1, 2, 3, None)], None)]
        return [*always, *fixed, *(self.step(kind, 0) for kind in HERE[1:]),
                ('switch', [self.labeled([0, 1, 2], 1, True), self.labeled([None, 3], 2, True),
                            self.labeled([4], 3, False)], None),
                *(('switch', [([(self.spot(), 0)], [('add', 1)], fell), self.labeled([1], 2, False)], self.spot())
                  for fell in self.ways()),
                ('switch', [self.labeled([self.draw.below(5)], 4, False)], self.spot())]

    def labeled(self, values, more, falls):
        return [(self.spot(), value) for value in values], [('add', more)], falls and (FELL[0], None)

    def ways(self):
        return [*((text, None) for text in FELL[1:]), (self.asked, self.spot())]

    def groups(self):
        values, found = self.draw.order(range(5))[:2 + self.draw.below(4)], []
        if self.draw.below(4):
            values.insert(self.draw.below(len(values) + 1), None)
        while values:
            count = 1 + self.draw.below(3)
            found.append(([(self.spot(), one) for one in values[:count]], self.body(0),
                          self.draw.happens() and self.draw.pick([(FELL[0], None), *self.ways()])))
            values = values[count:]
        return 'switch', found, None if any(one is None for labels, *_ in found for _, one in labels) else self.spot()

    def lines(self, make):
        return 'lines', *make(self.spot, self.leaf, test_of)

    def spot(self):
        self.spots += 1
        return self.spots

    def true_leaf(self):
        return self.spot(), 'a', 2, 2

    def leaf(self):
        by = 2 + self.draw.below(5)
        return self.spot(), self.draw.pick(('a', 'total')), by, 1 + self.draw.below(by)

    def body(self, depth):
        self.empty.append(([], depth))
        return self.empty[-1][0]

    def fill(self):
        while self.empty:
            steps, depth = self.empty.pop()
            steps += [self.step(self.draw.pick(self.steps if depth else self.steps[:2]), depth)
                      for _ in range(1 + self.draw.below(3))]

    def step(self, kind, depth):
        draw = self.draw
        if kind == 'add':
            return 'add', 1 + draw.below(9)
        if kind == 'choose':
            return 'choose', self.leaf(), draw.below(9), draw.below(9)
        if kind == 'loop':
            return 'loop', self.spot(), 2 + draw.below(3)
        if kind == 'fixed':
            return 'fixed', self.spot(), draw.below(2 * LIMIT)
        if kind == 'lines':
            return self.lines(draw.pick(self.own))
        if kind in ('entered', 'named'):
            return (kind, *[self.spot() for _ in range(4 if kind == 'entered' else 3)])
        if kind == 'listed':
            return 'listed', self.spot()
        if kind == 'wide':
            return 'wide', self.spot(), self.spot()
        if kind == 'switch' and self.falls:
            return self.groups()
        if kind == 'switch':
            count = 1 + draw.below(3)
            return 'switch', [([(self.spot(), at if at < count else None)], self.body(0), False)
                              for at in range(count + 1)], None
        leaves = [self.leaf() for _ in range(1 + draw.below(3))]
        other = self.body(depth - 1) if draw.happens() else []
        return 'if', draw.pick(('&&', '||')), leaves, self.body(depth - 1), other


class Model:
    def __init__(self, functions, spots):
        self.functions, self.spots = functions, spots

    def begun(self, number, a):
        self.spots.add((('function', number), 'true'))
        return [self.functions[number][::-1], a, a]

    def value(self, number, a):
        running = [self.begun(number, a)]
        while True:
            left, a, total = running[-1]
            kind, *given = left.pop() if left else ('end',)
            if kind == 'end' and len(running) == 1:
                return total
            if kind == 'end':
                del running[-1]
                running[-1][2] += total
            elif kind == 'call':
                running.append(self.begun(given[0], total % 97))
            elif kind in ('switch', 'if'):
                left += (self.switched if kind == 'switch' else self.asked)(*given, a, total)[::-1]
            else:
                running[-1][2] = self.after(kind, given, a, total)

    def note(self, spot, true):
        self.spots.add((spot, str(bool(true)).lower()))

    def tested(self, spot, true):
        self.note(spot, true)
        return true

    def leaf(self, leaf, a, total):
        spot, word, by, below = leaf
        return self.tested(spot, (a if word == 'a' else total) % by < below)

    def after(self, kind, given, a, total):
        if kind == 'lines':
            return given[1](self, a, total)
        if kind == 'add':
            return total + given[0]
        if kind == 'choose':
            return total + (given[1] if self.leaf(given[0], a, total) else given[2])
        if kind == 'loop':
            added = sum(at for at in range(a % given[1]) if self.tested(given[0], True))
            self.note(given[0], False)
            return total + added
        if kind == 'fixed':
            return total + (LIMIT > given[1])
        if kind == 'entered':
            return total + self.entered(given, a % 3)
        if kind == 'named':
            self.note(given[0], a % 2)
            self.note(given[1 + a % 2], True)
            return total + 1 + a % 2
        if kind == 'listed':
            return total + (4 if self.tested(given[0], a % 2) else 5)
        self.note(given[a >= MOST], True)
        return total + (a < MOST)

    def asked(self, join, leaves, first, second, a, total):
        every = (all if join == '&&' else any)(self.leaf(one, a, total) for one in leaves)
        return first if every else second

    def switched(self, groups, past, a, total):
        value, places = total % 5, {one: (at, spot) for at, (labels, *_) in enumerate(groups) for spot, one in labels}
        at, spot = places.get(value, places.get(None, (len(groups), past)))
        self.note(spot, True)
        ran = []
        for _, steps, falls in groups[at:]:
            ran += steps
            if not falls or (falls[1] and not self.tested(falls[1], a % 2)):
                break
        return ran

    def entered(self, given, value):
        loop, first, second, past = given
        self.note((first, second, past)[value], True)
        for turn in range(TURNS if value < 2 else 0):
            self.note(loop, turn < TURNS - 1)
        return (3 * TURNS, 3 * TURNS - 1, 0)[value]


class Page:
    def __init__(self, path, text):
        self.path, self.lines, self.places, self.decided = path, text.split('\n'), {}, []

    def say(self, level, text, *spots):
        self.places.update({spot: (kind, len(self.lines) + 1) for kind, spot in spots})
        self.lines += ('    ' * level + text).split('\n')

    def steps(self, steps, call, limit):
        left = [(1, step) for step in reversed(steps)]
        while left:
            level, (kind, *given) = left.pop()
            if kind == 'switch':
                left += self.switch(level, *given, limit)[::-1]
            elif kind == 'if':
                left += self.condition(level, *given)[::-1]
            elif kind == 'say':
                self.say(level, *given)
            elif kind == 'add':
                self.say(level, 'total += %d;' % given[0])
            elif kind == 'call':
                self.say(level, 'total += %s(total %% 97);' % call(given[0]))
            elif kind == 'choose':
                self.say(level, 'total += %s ? %d : %d;' % (test_of(given[0]), *given[1:]), ('condition', given[0][0]))
            elif kind == 'loop':
                self.say(level, 'for (int i{0} = 0; i{0} < a % {1}; i{0}++)'.format(*given), ('condition', given[0]))
                self.say(level + 1, 'total += i%d;' % given[0])
            elif kind == 'fixed':
                self.say(level, 'if (%s > %d)' % (limit, given[1]))
                self.decided.append(len(self.lines))
                self.say(level + 1, 'total += 1;')
            elif kind == 'lines':
                self.rows(level, given[0])
            elif kind == 'entered':
                self.entered(level, *given)
            elif kind == 'listed':
                self.say(level, 'int list%d[3] = {a %% 2 ? 4 : 5};' % given[0], ('condition', given[0]))
                self.say(level, 'total += list%d[0] + list%d[2];' % (given[0], given[0]))
            elif kind == 'wide':
                self.say(level, 'const __int128 wide%d = a / %d;' % (given[0], MOST))
                self.say(level, 'switch (wide%d) {' % given[0], ('past', given[1]))
                self.say(level + 1, 'case 0:', ('case', given[0]))
                self.say(level + 2, 'total += 1;')
                self.say(level + 2, 'break;')
                self.say(level, '}')
            else:
                self.named(level, *given, limit.replace('LIMIT', 'ONE'), limit.replace('LIMIT', 'TWO'))

    def rows(self, level, rows):
        for text, *spots in rows:
            self.say(level, text, *spots)

    @staticmethod
    def switch(level, groups, past, limit):
        rows = [(level, ('say', 'switch (total % 5) {', *([('past', past)] if past else [])))]
        for at, (labels, steps, falls) in enumerate(groups, 1):
            rows += [(level + 1, ('say', 'default:' if value is None else 'case %d:' % value, ('case', spot)))
                     for spot, value in labels]
            rows += [(level + 2, step) for step in steps]
            text, asked = falls if falls and at < len(groups) else ('break;', None)
            rows.append((level + 2, ('say', text.format(upper=limit[:-6]) if 'upper' in text else text,
                                     *([('condition', asked)] if asked else []))))
        return [*rows, (level, ('say', '}'))]

    def entered(self, level, loop, first, second, past):
        self.say(level, 'int left%d = %d;' % (loop, TURNS))
        self.say(level, 'switch (a % 3) {', ('past', past))
        self.say(level + 1, 'case 0:', ('case', first))
        self.say(level + 2, 'do {')
        self.say(level + 3, 'total += 1;')
        self.say(level + 3, '[[fallthrough]];')
        self.say(level + 2, 'case 1:', ('case', second))
        self.say(level + 3, 'total += 2;')
        self.say(level + 3, 'left%d--;' % loop)
        self.say(level + 2, '} while (left%d > 0);' % loop, ('condition', loop))
        self.say(level, '}')

    def named(self, level, asked, first, second, one, two):
        self.say(level, 'enum %s_kind kind%d = %s;' % (one.lower(), asked, one))
        self.say(level, 'if (a % 2)', ('condition', asked))
        self.say(level + 1, 'kind%d = %s;' % (asked, two))
        self.say(level, 'switch (kind%d) {' % asked)
        for spot, name, more in ((first, one, 1), (second, two, 2)):
            self.say(level + 1, 'case %s:' % name, ('case', spot))
            self.say(level + 2, 'total += %d;' % more)
            self.say(level + 2, 'break;')
        self.say(level, '}')

    @staticmethod
    def condition(level, join, leaves, first, second):
        text = 'if (%s) {' % (' %s ' % join).join(map(test_of, leaves))
        other = [(level, ('say', '} else {')), *((level + 1, step) for step in second)] if second else []
        return [(level, ('say', text, *(('condition', one[0]) for one in leaves))),
                *((level + 1, step) for step in first), *other, (level, ('say', '}'))]


def test_of(leaf):
    return '%s %% %d < %d' % leaf[1:]


@dataclasses.dataclass
class Program:
    name: str
    files: dict
    artifacts: str
    cases: str
    sides: list
    decided: list


def pages_of(drawing, form, words, folder):
    def call(number):
        return form.named[NEAR if number < drawing.split else FAR].format(number=number, **words)

    pages = {}
    for side, ending in form.files.items():
        page = pages[side] = Page(folder + ending.format(**words), form.top[side].format(call=call(0), **words))
        page.rows(0, drawing.outside if side == NEAR else [])
        for number in reversed(range(len(drawing.functions))):
            if (side == NEAR) == (number < drawing.split):
                page.say(0, '\n' + form.head[side].format(call=call(number), number=number, **words))
                page.places['function', number] = 'function', len(page.lines)
                page.say(0, '{')
                page.say(1, 'int total = a;')
                page.steps(drawing.functions[number], call, form.limit.format(**words))
                page.say(1, 'return total;')
                page.say(0, '}')
        page.lines += form.bottom.get(side, '').format(**words).split('\n')
    return pages, call(0)


def with_main(pages, form, words, folder, language):
    text = form.main.format(**words)
    if language == 'mixed':
        path = '%s%s.cpp' % (folder, words['name'])
        pages[FAR] = Page(path, text)
        head = text.split('\n').index(next(line for line in text.split('\n') if ' main(' in line)) + 1
        pages[FAR].places['function', 'main'] = 'function', head
        return {'%s%s_half.h' % (folder, words['name']): HALF.format(**words)}
    page = pages[NEAR]
    start = len(page.lines)
    page.lines += text.split('\n')
    head = next(at for at, line in enumerate(page.lines) if at >= start and ('ain(' in line or 'add_number(' in line))
    page.places['function', 'main'] = 'function', head + 1
    return {}


def artifacts_of(language, folder, words, pages):
    paths = ['"%s"' % page.path for page in pages.values()]
    include = '' if language == 'csharp' else 'include = ["%s"]' % folder[:-1]
    if language == 'mixed':
        half = words['name'] + '_half'
        return ARTIFACT.format(name=half, kind='archive', sources=paths[0], more=include) + ARTIFACT.format(
            name=words['name'], kind='program', sources=paths[1], more='%s\nlink = ["{out}/%s.a"]' % (include, half))
    return ARTIFACT.format(name=words['name'], kind='program', more=include,
                           sources=', '.join(paths if language == 'csharp' else paths[:1]))


def drawn_program(draw, language):
    form, name, drawing = FORMS[language], draw.word(), Drawing(draw, language)
    words = {'name': name, 'title': ''.join(part.title() for part in name.split('_')), 'upper': name.upper(),
             'lower': name.lower(), 'header': form.files.get(FAR, '').rpartition('.')[2], 'end': draw.pick(form.ends)}
    folder = 'src/%s/' % name
    pages, words['call'] = pages_of(drawing, form, words, folder)
    more = with_main(pages, form, words, folder, language)
    model, cases = Model(drawing.functions, {(('function', 'main'), 'true')}), ''
    for given in sorted({draw.below(MOST) for _ in range(1 + draw.below(3))}):
        line = form.line.format(value=model.value(0, given), **words)
        cases += CASE.format(run=form.run.format(given=given, **words), given=given, line=line, **words)
    sides = [((page.path, line, said), (spot, side) in model.spots) for page in pages.values()
             for spot, (kind, line) in page.places.items() for side, said in SAYS[kind].items()]
    files = {page.path: '\n'.join(page.lines) + '\n' for page in pages.values()}
    return Program(name, {**files, **more}, artifacts_of(language, folder, words, pages), cases, sides,
                   [(page.path, line) for page in pages.values() for line in page.decided])
