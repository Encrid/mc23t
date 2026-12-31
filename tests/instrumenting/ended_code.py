# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""ended_code: the branches and the leaks of code stay when the code ends before
the report: a library that the program closes, and a program that ends with _Exit
or with abort.

loader   A test program that opens the library, does the acts that its arguments
         name, and closes it. Then the memory of the library is gone.
choose   Its condition has a side that only 1 case reaches. In some seeds that
         case is not there, and the report must name that side.
kept     1 case leaves a block that the library took. The library counts it.
ender    Each of its last conditions is true only in a case that ends the program
         at once. A program that calls abort is a crash, so its case is red. Its
         branches count all the same.
switch   A fault that only the test build can turn on, and no case does. The
         report leaves out what only the fault reaches, and says how much.
"""
import re
import sys

from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

LIBRARY = '''#include <stdlib.h>
#include "{name}.h"

static void *held;

int {name}_choose(int number)
{{
    if (number > {limit})
        return (1);
    return (0);
}}

int {name}_make(void)
{{
    held = malloc(32);
    return (held != nullptr);
}}

int {name}_drop(void)
{{
    free(held);
    held = nullptr;
    return (0);
}}
'''
HEADER = '''#ifndef {upper}
#define {upper}
#ifdef __cplusplus
extern "C" {{
#endif

int {name}_choose(int number);
int {name}_make(void);
int {name}_drop(void);

#ifdef __cplusplus
}}
#endif
#endif
'''
SYSTEM = ('#include <windows.h>', 'HMODULE', 'LoadLibraryA(words[1])', 'GetProcAddress', 'FreeLibrary') \
    if sys.platform == 'win32' else (
        '#include <dlfcn.h>', 'void *', 'dlopen(words[1], RTLD_NOW | RTLD_LOCAL)', 'dlsym', 'dlclose')
LOADER = '''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
%s

typedef int (*act_t)(int number);

static act_t found(%s library, const char *name)
{
    void *at = (void *)%s(library, name);
    act_t act = nullptr;

    memcpy(&act, &at, sizeof(act));
    return (act);
}

int main(int count, char **words)
{
    %s library = %s;

    if (!library)
        return (puts("no library"), 1);
    for (int i = 2; i + 1 < count; i += 2) {
        act_t act = found(library, words[i]);

        if (!act)
            return (puts("no function"), 1);
        printf("%%d\\n", act(atoi(words[i + 1])));
    }
    %s(library);
    return (puts("closed") < 0);
}
''' % (SYSTEM[0], SYSTEM[1], SYSTEM[3], SYSTEM[1], SYSTEM[2], SYSTEM[4])
ENDER = '''#include <stdlib.h>
#include "{name}_switch.h"

int main(int count, char **words)
{{
    int number = count > 1 ? atoi(words[1]) : 0;

    if ({upper}_FAULT) {{
        if (number > 90)
            number = 1;
    }}
    if (number == 1)
        _Exit(3);
    if (number == 2)
        abort();
    return (0);
}}
'''
SWITCH = '''#pragma once

#ifdef TEST_BUILD
extern bool {upper}_FAULT;
#else
constexpr bool {upper}_FAULT = false;
#endif
'''
TURNED = '#include "{name}_switch.h"\n\nbool {upper}_FAULT = false;\n'
CLOSED, ENDED = 'a closed library keeps its branches', 'a program that ends at once keeps its branches'
COUNTED, LEFT = 'a closed library keeps its counts', 'the report leaves out what only a fault reaches'
NOBODY, STATUS = 'the run judges each case', 'the run is red if a side or a block is left'
CLAIMS = CLOSED, ENDED, COUNTED, LEFT, NOBODY, STATUS
FAULTS = {
    'the counts of a library are never written': (
        'instrumenting/c/code_rewriter.py', '[[gnu::destructor]] static void', '[[maybe_unused]] static void', COUNTED),
    'the side of a fault counts as not reached': (
        'instrumenting/c/fault_switches.py', "    if kind == 'cut':\n        return values.get(given[0])",
        "    if kind == 'cut':\n        return None", LEFT)}
SIDE = re.compile(r'^(src/\S+?):(\d+):\d+: (no case .+)$', re.M)


def line_of(text, words):
    return str(next(at for at, line in enumerate(text.split('\n'), 1) if words in line))


def case(name, run, status, **claims):
    return {'name': name, 'run': run, 'process': 'status', 'kind': 'whole', 'catches': 'a result that goes away',
            'claims': {**status, **claims}, 'false': {
                'run': ['{python}', '-c', 'raise SystemExit(%d)' % (0 if status.get('status') else 7)],
                'breaks': next(iter(status))}}


def cases_of(name, ender, high, limit):
    load = ['{out}/%s_loader{exe}' % name, '{out}/%s{library}' % name]
    low = [name + '_choose', str(limit), name + '_make', '0']
    yield case('low', [*load, *low, name + '_drop', '0'], {'status': 0}, order=['0', '1', '0', 'closed'])
    yield case('kept', [*load, *low], {'status': 0}, order=['0', '1', 'closed'])
    if high:
        yield case('high', [*load, name + '_choose', str(limit + 1)], {'status': 0}, order=['1', 'closed'])
    run = ['{out}/%s{exe}' % ender]
    yield case('plain', run, {'status': 0})
    yield case('exit', [*run, '1'], {'status': 3})
    yield case('abort', [*run, '2'], {'status_not': 0})


def project_of(draw, name, ender, language, high):
    ending, limit = {'c': 'c', 'cxx': 'cpp'}[language], 3 + draw.below(90)
    words, own = {'name': name, 'upper': name.upper(), 'limit': limit}, {'name': ender, 'upper': ender.upper()}
    library, text = 'src/%s/%s.%s' % (name, name, ending), LIBRARY.format(**words)
    end = 'src/%s/%s.%s' % (ender, ender, ending)
    turned = 'tests/%s/turned.%s' % (ender, ending)
    flags = [] if sys.platform == 'win32' else ['-ldl']
    artifacts = [
        {'name': name, 'kind': 'library', 'sources': [library], 'include': ['src/' + name]},
        {'name': name + '_loader', 'kind': 'program', 'test': True, 'sources': ['tests/%s/loader.c' % name],
         'flags': flags},
        {'name': ender, 'kind': 'program', 'sources': [end], 'include': ['src/' + ender]},
        {'name': ender + '_turned', 'kind': 'program', 'test': True, 'sources': [end, turned],
         'include': ['src/' + ender], 'defines': ['TEST_BUILD']}]
    switch = 'src/%s/%s_switch.h' % (ender, ender)
    files = {library: text, 'src/%s/%s.h' % (name, name): HEADER.format(**words), end: ENDER.format(**own),
             switch: SWITCH.format(**own), turned: TURNED.format(**own), 'tests/%s/loader.c' % name: LOADER,
             '.toolchain/config/artifacts.toml': toml_text({
                 'artifact': artifacts, 'branch_coverage': {'cuts': [switch]}}),
             'tests/cases/main.toml': 'code = ["src/*/*"]\n' + toml_text({
                 'case': list(cases_of(name, ender, high, limit))})}
    left = set() if high else {(library, line_of(text, 'if (number >'), 'no case makes this condition true')}
    return Project(draw.word(), (), tuple(files.items())), left


def holds(draw, world):
    name, ender, language, high = draw.word(), draw.word(), ('c', 'cxx')[int(draw.seed) % 2], int(draw.seed) % 4 > 1
    project, left = project_of(draw, name, ender, language, high)
    said = world.run(world.folder('project', project), 'test', '--branches', '--leaks')
    tail = said.text[-3000:]
    wrong = re.findall(r'^(\w+): (?!as written)(?:differs|crashed|wrong)', said.text, re.M)
    claim('branches: ' in said.text and wrong == ['abort'], '%s: %s' % (NOBODY, tail))
    told = set(SIDE.findall(said.text))
    mine = {side for side in told if side[0].startswith('src/%s/' % name)}
    claim(mine == left, '%s: the sides left are %s, and the report has %s' % (CLOSED, sorted(left), sorted(mine)))
    others = {side for side in told - mine if side[1] not in (
        line_of(ENDER, '_FAULT) '), line_of(ENDER, 'number > 90'), line_of(ENDER, 'number = 1;'))}
    claim(not others, '%s: %s' % (ENDED, sorted(others)))
    cut = 'branches: branches left out, because the shipped build turns their cut off: 3'
    claim(not told - mine and cut in said.lines(), '%s: %s' % (LEFT, tail))
    claim('leaks: kept keeps 1 memory' in said.lines() and said.text.count('keeps 1 memory') == 1, '%s: %s' % (
        COUNTED, tail))
    claim(said.status, '%s: %s' % (STATUS, tail))
    return repr((project.more, high))
