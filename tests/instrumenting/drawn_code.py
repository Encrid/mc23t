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
Model   Runs a program for 1 number. Its spots are the sides that it reached.
STEPS   What can stand in a function. A loop ends, since its limit is small.
fixed   A condition that the build decides. The report names it, and does not
        count it.
TOGETHER Runs a program of C#, and while that one ends, a program of C with 1
        argument, then the first one again.
Program Its files, its artifacts and cases, and each side of each branch: the
        place, the text of the report, and whether a case reached it.
"""
import dataclasses

NEAR, FAR = 'source', 'part'
LIMIT = 4
SAYS = {'function': {'true': 'no case calls this function'}, 'case': {'true': 'no case reaches this case'},
        'condition': {'false': 'no case makes this condition false', 'true': 'no case makes this condition true'}}
C_TOP = '#include "{name}_part.{header}"\n\n#include <stdio.h>\n#include <stdlib.h>\n'
C_PART = ('#ifndef {upper}_PART\n#define {upper}_PART\n\n#include <stdint.h>\n\nconstexpr int32_t {upper}_LIMIT = %d;\n'
          % LIMIT)
C_MAIN = '''
int main([[maybe_unused]] int count, char **words)
{{
    {end}((printf("{name} %d\\n", {call}(atoi(words[1]))) < 0) + (fflush(stdout) != 0));
}}'''
SHARP = 'namespace {title}Space;\n\npublic static class {title}%s\n{{\n\tpublic const int Limit = %d;\n'
SHARP_MAIN = '''
public static void Main( string[] words )
{{
    System.Console.WriteLine( $"{name} {{{call}( int.Parse( words[0] ) )}}" );{end}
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
HALF_TOP = '#include "{name}_half.h"\n\nenum {{ {upper}_LIMIT = %d }};\n' % LIMIT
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

TOGETHER = '''import subprocess, sys, time
first = subprocess.Popen(sys.argv[1:-2], stdout=subprocess.PIPE)
print(first.stdout.readline().decode().strip(), flush=True)
time.sleep(0.3)
others = [subprocess.run(one).returncode for one in (sys.argv[-2:], sys.argv[1:-2])]
sys.exit(first.wait() or any(others))'''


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
DECIDES = ('c', 'cxx', 'mixed')
STEPS = ('add', 'choose', 'if', 'if', 'if', 'loop', 'switch', 'fixed')


class Drawing:
    def __init__(self, draw, language):
        self.draw, self.spots = draw, 0
        self.steps = [one for one in STEPS if one != 'fixed' or language in DECIDES]
        count = 2 + draw.below(3)
        self.functions = [self.body(2) for _ in range(count)]
        self.functions[0] += self.forced(language)
        self.functions[0] += [('if', '&&', [self.leaf()], [('call', at)], []) for at in range(1, count)]
        self.split = count if language == 'mixed' else 1 + draw.below(count)

    def forced(self, language):
        always = [('choose', (self.spot(), 'a', 2, 2), 5, 1) for _ in range(4)]
        fixed = [('fixed', self.spot(), 1)] if language in DECIDES else []
        return [*always, *fixed, ('switch', [(self.spot(), [('add', at)]) for at in range(1, 6)])]

    def spot(self):
        self.spots += 1
        return self.spots

    def leaf(self):
        by = 2 + self.draw.below(5)
        return self.spot(), self.draw.pick(('a', 'total')), by, 1 + self.draw.below(by)

    def body(self, depth):
        return [self.step(self.draw.pick(self.steps if depth else self.steps[:2]), depth)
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
        if kind == 'switch':
            return 'switch', [(self.spot(), self.body(0)) for _ in range(2 + draw.below(3))]
        leaves = [self.leaf() for _ in range(1 + draw.below(3))]
        other = self.body(depth - 1) if draw.happens() else []
        return 'if', draw.pick(('&&', '||')), leaves, self.body(depth - 1), other


class Model:
    def __init__(self, functions, spots):
        self.functions, self.spots = functions, spots

    def value(self, number, a):
        self.spots.add((('function', number), 'true'))
        return self.ran(self.functions[number], a, a)

    def tested(self, spot, true):
        self.spots.add((spot, str(bool(true)).lower()))
        return true

    def leaf(self, leaf, a, total):
        spot, word, by, below = leaf
        return self.tested(spot, (a if word == 'a' else total) % by < below)

    def ran(self, steps, a, total):
        for kind, *given in steps:
            if kind == 'add':
                total += given[0]
            elif kind == 'call':
                total += self.value(given[0], total % 97)
            elif kind == 'choose':
                total += given[1] if self.leaf(given[0], a, total) else given[2]
            elif kind == 'loop':
                total += sum(at for at in range(a % given[1]) if self.tested(given[0], True))
                self.tested(given[0], False)
            elif kind == 'fixed':
                total += LIMIT > given[1]
            elif kind == 'switch':
                spot, steps_there = given[0][min(total % 5, len(given[0]) - 1)]
                self.tested(spot, True)
                total = self.ran(steps_there, a, total)
            else:
                join, leaves, first, second = given
                every = (all if join == '&&' else any)(self.leaf(one, a, total) for one in leaves)
                total = self.ran(first if every else second, a, total)
        return total


class Page:
    def __init__(self, path, text):
        self.path, self.lines, self.places, self.decided = path, text.split('\n'), {}, []

    def say(self, level, text, *spots):
        self.lines.append('    ' * level + text)
        self.places.update({spot: (kind, len(self.lines)) for kind, spot in spots})

    def steps(self, level, steps, call, limit):
        for kind, *given in steps:
            if kind == 'add':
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
            elif kind == 'switch':
                self.switch(level, given[0], call, limit)
            else:
                self.condition(level, given, call, limit)

    def switch(self, level, cases, call, limit):
        self.say(level, 'switch (total % 5) {')
        for at, (spot, steps) in enumerate(cases):
            last = at == len(cases) - 1
            self.say(level + 1, 'default:' if last else 'case %d:' % at, ('case', spot))
            self.steps(level + 2, steps, call, limit)
            self.say(level + 2, 'break;')
        self.say(level, '}')

    def condition(self, level, given, call, limit):
        join, leaves, first, second = given
        text = 'if (%s) {' % (' %s ' % join).join(map(test_of, leaves))
        self.say(level, text, *(('condition', one[0]) for one in leaves))
        self.steps(level + 1, first, call, limit)
        if second:
            self.say(level, '} else {')
            self.steps(level + 1, second, call, limit)
        self.say(level, '}')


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
        for number in reversed(range(len(drawing.functions))):
            if (side == NEAR) == (number < drawing.split):
                page.say(0, '\n' + form.head[side].format(call=call(number), number=number, **words))
                page.lines[-1:] = page.lines[-1].split('\n')
                page.places['function', number] = 'function', len(page.lines)
                page.say(0, '{')
                page.say(1, 'int total = a;')
                page.steps(1, drawing.functions[number], call, form.limit.format(**words))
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
             'header': form.files.get(FAR, '').rpartition('.')[2], 'end': draw.pick(form.ends)}
    folder = 'src/%s/' % name
    pages, words['call'] = pages_of(drawing, form, words, folder)
    more = with_main(pages, form, words, folder, language)
    model, cases = Model(drawing.functions, {(('function', 'main'), 'true')}), ''
    for given in sorted({draw.below(60) for _ in range(1 + draw.below(3))}):
        line = form.line.format(value=model.value(0, given), **words)
        cases += CASE.format(run=form.run.format(given=given, **words), given=given, line=line, **words)
    sides = [((page.path, line, said), (spot, side) in model.spots) for page in pages.values()
             for spot, (kind, line) in page.places.items() for side, said in SAYS[kind].items()]
    files = {page.path: '\n'.join(page.lines) + '\n' for page in pages.values()}
    return Program(name, {**files, **more}, artifacts_of(language, folder, words, pages), cases, sides,
                   [(page.path, line) for page in pages.values() for line in page.decided])
