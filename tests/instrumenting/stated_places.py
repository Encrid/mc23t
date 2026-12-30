# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""stated_places: each place that [leaks] can state counts its own value and no
other. A table that does not fit the code stops the run with the reason.

1 program in C and 1 in C++ call 2 functions. An argument of the program is a
letter and a number. The bits of the number say which values are there, so the
rule knows the count of each kind.

make     Fills a structure of its result, one behind its first argument, and a
         value behind its second one. Each pointer can be null, and then nobody
         may read behind it.
drop     Gives values back. It clears the one behind its second argument, so a
         count after the call finds nothing.
PLACES   For each kind: where make takes it and where drop gives it back. both
         has 2 places in 1 table. key stands in a file of its own.
COUNTS   What 1 call adds to each kind.
WRONG    Tables that do not fit the functions, and the words of the refusal. Each
         one stands alone in a project of its own.
"""
import collections
import re

from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

HEADER = '''#ifndef {upper}
#define {upper}

struct {name}_pair_t {{
    void *left;
    void *right;
}};

struct {name}_pair_t {name}_make(struct {name}_pair_t *out, void **door, int key);
void {name}_drop(void *left, void **const door, int key);
int {name}_number(int number);
int {name}_several(int count, ...);

#endif
'''
SOURCE = '''#include "{name}.{header}"

static char thing;

static void *some(int is_there)
{{
    return (is_there ? &thing : nullptr);
}}

struct {name}_pair_t {name}_make(struct {name}_pair_t *out, void **door, int key)
{{
    struct {name}_pair_t made = {{some(key & 1), some(key & 2)}};

    if (out) {{
        out->left = some(key & 4);
        out->right = some(key & 8);
    }}
    if (door)
        *door = some(key & 16);
    return (made);
}}

void {name}_drop(void *left, void **const door, int key)
{{
    thing = left != nullptr && key != 0;
    if (door)
        *door = nullptr;
}}

int {name}_number(int number)
{{
    return (number + 1);
}}

int {name}_several(int count, ...)
{{
    return (count);
}}
'''
MAIN = '''#include "{name}.{header}"

#include <stdio.h>
#include <stdlib.h>

int main(int count, char **words)
{{
    static char thing;

    for (int i = 1; i < count; i++) {{
        int key = atoi(words[i] + 1);
        struct {name}_pair_t pair = {{}};
        void *door = words[i][0] == 'd' && (key & 16) ? &thing : nullptr;

        if (words[i][0] == 'd')
            {name}_drop(key & 1 ? &thing : nullptr, key & 64 ? nullptr : &door, key);
        else
            pair = {name}_make(key & 32 ? nullptr : &pair, key & 64 ? nullptr : &door, key);
        if (pair.left == words)
            return (2);
    }}
    return (puts("done") < {name}_number(-1) + {name}_several(0, 1));
}}
'''
KINDS = {'c': ('c', 'h'), 'cxx': ('cpp', 'hpp')}
PLACES = {'left': ('result.left', '1'), 'right': ('result.right', None), 'both': (['*1.left', '*1.right'], None),
          'door': ('*2', '*2'), 'key': ('3', '3')}
COUNTS = {
    'm': lambda key: {'left': key & 1, 'right': key >> 1 & 1, 'door': key >> 4 & 1 and not key & 64, 'key': key != 0,
                      'both': 0 if key & 32 else (key >> 2 & 1) + (key >> 3 & 1)},
    'd': lambda key: {'left': -(key & 1), 'door': -(key >> 4 & 1 and not key & 64), 'key': -(key != 0)}}
WRONG = (
    ({'kinds': {'odd': {'gives': {'{name}_make': 'result.left'}}}}, 'cannot give back at result.left'),
    ({'kinds': {'odd': {'gives': {'{name}_make': '*1.left'}}}}, 'cannot give back at *1.left'),
    ({'kinds': {'odd': {'takes': {'{name}_make': '0'}}}}, 'cannot take at 0'),
    ({'kinds': {'odd': {'takes': {'{name}_make': '*0'}}}}, 'cannot take at *0'),
    ({'kinds': {'odd': {'takes': {'{name}_make': '4'}}}}, '{name}_make has no argument 4'),
    ({'kinds': {'odd': {'takes': {'{name}_make': '*3'}}}}, '{name}_make does not get a pointer as argument 3'),
    ({'kinds': {'odd': {'takes': {'{name}_drop': 'result'}}}}, '{name}_drop gives no result'),
    ({'memory': ['{name}_number']}, '{name}_number takes a resource, and does not give a pointer'),
    ({'pairs': {'strdup': '{name}_number'}}, '{name}_number gives back a resource, and does not get a pointer first'),
    ({'kinds': {'odd': {'takes': {'{name}_several': 'result'}}}}, '{name}_several takes a list of arguments of no'))
MORE, LINE = 'data/more.toml', re.compile(r'^leaks: (\w+) (keeps|gives back) (\d+) (\w+)', re.M)
PLACE, REFUSED = 'the count of the kind %s is that of the model', 'a table that does not fit stops the run, with the words %s'
STATUS = 'the run is red if a value is left'
CLAIMS = *(PLACE % kind for kind in PLACES), *(REFUSED % why.replace('{name}', 'it') for _, why in WRONG), STATUS
FAULTS = {
    'a field is not read': ('instrumenting/c/counted_calls.py', "+ ('.' + field if field else '')", "+ ''",
                            PLACE % 'left'),
    'the value behind an argument is read after the call': (
        'instrumenting/c/counted_calls.py', "return head + before + '    %s;\\n' % call + after + '}\\n'",
        "return head + '    %s;\\n' % call + before + after + '}\\n'", PLACE % 'door'),
    'a file of [leaks] with is not read': ('core/settings.py', 'found.append(known(more[name], name,',
                                           'print(known(more[name], name,', PLACE % 'key'),
    'an argument that is not there passes': (
        'instrumenting/c/counted_calls.py', 'if number > len(parameters):', 'if number > 99:',
        REFUSED % 'it_make has no argument 4')}


def named(value, name):
    if isinstance(value, dict):
        return {named(key, name): named(one, name) for key, one in value.items()}
    if isinstance(value, list):
        return [named(one, name) for one in value]
    return value.replace('{name}', name)


def project_of(name, language, leaks, cases):
    ending, header = KINDS[language]
    words, top = {'name': name, 'upper': name.upper(), 'header': header}, 'src/%s/%s' % (name, name)
    files = {top + '.' + header: HEADER.format(**words), top + '.' + ending: SOURCE.format(**words),
             'src/%s/start.%s' % (name, ending): MAIN.format(**words),
             MORE: toml_text({'leaks': {'kinds': {'key': kind_of(name, 'key')}}})}
    files['.toolchain/config/artifacts.toml'] = toml_text({'artifact': [{
        'name': name, 'kind': 'program', 'sources': ['src/%s/*.%s' % (name, ending)], 'include': ['src/' + name]}]})
    files['.toolchain/config/leaks.toml'] = toml_text({'leaks': leaks})
    files['tests/cases/main.toml'] = 'code = ["src/*/*"]\n' + toml_text({'case': [
        {'name': case, 'run': ['{out}/%s{exe}' % name, *acts], 'process': 'command', 'kind': 'whole',
         'catches': 'a value that nobody gives back', 'claims': {'status': 0, 'line': ['done']},
         'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}} for case, acts in cases.items()]})
    return Project(name, (), tuple(files.items()))


def kind_of(name, kind):
    take, give = PLACES[kind]
    return {'takes': {name + '_make': take}, **({'gives': {name + '_drop': give}} if give else {})}


def counted(draw, world, language):
    name, case_names = draw.word(), [draw.word() for _ in range(5)]
    cases = {case: [draw.pick('md') + str(draw.below(128)) for _ in range(1 + draw.below(4))] for case in case_names}
    cases[draw.word()] = ['m31', 'd16']
    cases[draw.word()], cases[draw.word()] = ['m96'], ['m2']
    leaks = {'with': [MORE], 'kinds': {kind: kind_of(name, kind) for kind in PLACES if kind != 'key'}}
    said = world.run(world.folder(language, project_of(name, language, leaks, cases)), 'test', '--leaks')
    wanted = collections.Counter()
    for case, acts in cases.items():
        for act in acts:
            for kind, count in COUNTS[act[0]](int(act[1:])).items():
                wanted[case, kind] += count
    told = collections.Counter({(case, kind): int(count) * (1 if verb == 'keeps' else -1)
                                for case, verb, count, kind in LINE.findall(said.text)})
    wrong = ['%s: %s in %s, with %s: %d, and the run says %d: %s' % (
        PLACE % kind, case, language, cases[case], wanted[case, kind], told[case, kind], said.text[-900:])
        for case in cases for kind in PLACES if wanted[case, kind] != told[case, kind]]
    claim(not wrong, *wrong)
    claim(said.status == any(wanted.values()), '%s: %s: %s' % (STATUS, said.status, said.text[-900:]))
    return sorted(cases.items())


def refused(draw, world, language, at, row):
    (leaks, why), name = row, draw.word()
    text = REFUSED % why.replace('{name}', 'it')
    said = world.run(world.folder('wrong%d' % at, project_of(name, language, named(leaks, name), {'one': ['m1']})),
                     'test', '--leaks')
    if said.status and why.replace('{name}', name) in said.text:
        return []
    return ['%s: in %s: %d %s' % (text, language, said.status, said.text[-900:])]


def holds(draw, world):
    answers, wrong = [], []
    if not world.aimed.startswith(REFUSED % ''):
        answers = [counted(draw.inner(language), world, language) for language in KINDS]
    for at, row in enumerate(WRONG):
        if world.aimed in ('', REFUSED % row[1].replace('{name}', 'it')):
            wrong += refused(draw, world, draw.pick(KINDS), at, row)
    claim(not wrong, *wrong)
    return repr(answers)
