# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""sanitized_memory: `--sanitize` finds what its page names, and nothing in good
code.

1 program in C and 1 in C++ do the act that their argument names. An act writes
past the end of a block, an array or a global, reads a block that is free,
makes a shift that C does not define, or loses its blocks. 1 act calls a shared
library in C that writes past a block. That library takes an archive of the
project, and the archive has a count for each thread. The numbers are drawn, so
the compiler cannot know them. The run must tell of each wrong act in its own
words, and name the file and the line. The good acts also use threads, and C++
catches what a library of others throws.

SANITIZED  For each wrong act, the words of the sanitizer.
LINES      For each wrong act, the function that does it, and its line there.
GOOD       The acts with no fault, for each language.
"""
import re

from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

UNFOUND, UNTRIED = 'the sanitizers do not find a fault', 'no case with a sanitizer ran'
UNLINED = 'a report does not name the line of the fault'
SILENT, WRONG = 'the sanitizers find a fault, and the run is green', 'the sanitizers find a fault in good code'
CLAIMS = UNFOUND, UNTRIED, UNLINED, SILENT, WRONG
FAULTS = {
    'the flags of the sanitizers are lost': (
        'building/sanitizers.py', " + values['sanitize']", '', UNFOUND),
    'an object of clang is for a program only': ('building/sanitizers.py', "[*kept, '-fPIC']", 'kept', UNTRIED),
    'nobody tells the runtime where the symbolizer is': (
        'building/sanitizers.py', "SYMBOLIZER = 'ASAN_SYMBOLIZER_PATH'", "SYMBOLIZER = 'NO_SYMBOLIZER_PATH'", UNLINED),
    'old memory comes back as it was': (
        'core/systems/posix.py', ':glibc.malloc.tcache_count=0', '', UNTRIED)}
FOUND = '''#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include "wrong.h"

static char global_text[%d];
static int total;
static pthread_mutex_t gate = PTHREAD_MUTEX_INITIALIZER;
%s
static void *add(void *given)
{
    for (int i = 0; i < 1000; i++) {
        if (pthread_mutex_lock(&gate))
            abort();
        total += *number_at(given);
        if (pthread_mutex_unlock(&gate))
            abort();
    }
    return (given);
}

static int threads(int number)
{
    pthread_t others[4];

    for (int i = 0; i < 4; i++) {
        if (pthread_create(&others[i], nullptr, add, &number))
            return (1);
    }
    for (int i = 0; i < 4; i++) {
        if (pthread_join(others[i], nullptr))
            return (1);
    }
    return (total != number * 4000);
}

static int write_block(int at, int count)
{
    char *made = new_block(count);
    volatile char *block = made;
    int got = 0;

    if (!block)
        return (1);
    block[at] = 'x';
    got = block[at] != 'x';
    free(made);
    return (got);
}

static int write_array(int at)
{
    volatile char text[%d];
    volatile char *place = text;

    place[at] = 'x';
    return (place[at] != 'x');
}

static int write_global(int at)
{
    volatile char *text = global_text;

    text[at] = 'x';
    return (text[at] != 'x');
}

static int read_free(int count)
{
    char *made = new_block(count);
    volatile char *block = made;

    if (!block)
        return (1);
    block[0] = 'x';
    free(made);
    return (block[0] == 'y');
}

static int write_shared(int count)
{
    char *block = new_block(count);

    if (!block)
        return (1);
    wrong_write(block, count);
    free(block);
    return (0);
}

static int lose(int count)
{
    for (int i = 0; i < 100; i++) {
        volatile char *block = new_block(count);

        if (!block)
            return (1);
        block[0] = 'x';
    }
    return (0);
}
%s
int main(int count, char **words)
{
    const int at = count < 3 ? 0 : atoi(words[2]);
    const char act = count < 2 ? 'n' : words[1][0];

    if (act == 'b')
        return (write_block(at, at));
    if (act == 'a')
        return (write_array(at));
    if (act == 'g')
        return (write_global(at));
    if (act == 'f')
        return (read_free(at));
    if (act == 'd')
        return ((1 << (at + 32)) == 5);
    if (act == 's')
        return (write_shared(at));
    if (act == 'l')
        return (lose(at));
    if (act == 't')
        return (threads(at));
    if (act == 'e')
        return (caught(at) != at);
    return (write_block(at - 1, at) + write_array(at - 1) + write_global(at - 1));
}
'''
CASTS = {'c': '''
static const int *number_at(const void *given)
{
    return (given);
}

static char *new_block(int count)
{
    return (malloc((size_t)count));
}
''', 'cxx': '''
static const int *number_at(const void *given)
{
    return (static_cast<const int *>(given));
}

static char *new_block(int count)
{
    return (static_cast<char *>(malloc(static_cast<size_t>(count))));
}
'''}
CAUGHT = {'c': '''
static int caught(int number)
{
    return (number);
}
''', 'cxx': '''
#include <throwing.hpp>

static int caught(int number)
{
    try {
        throwing::fail(number);
    } catch (int got) {
        return (got);
    }
    return (0);
}
'''}
SHARED = '''#include "counted.h"
#include "wrong.h"

void wrong_write(char *block, int at)
{
    if (counted_call() > 0)
        block[at] = 'x';
}
'''
COUNTED = {'src/counted/counted.c': '''#include "counted.h"

int counted_call(void)
{
    static thread_local int calls;

    calls++;
    return (calls);
}
''', 'src/counted/counted.h': '''#ifndef COUNTED_H
    #define COUNTED_H

int counted_call(void);

#endif
'''}
HEADER = '''#ifndef WRONG_H
    #define WRONG_H

    #ifdef __cplusplus
extern "C"
    #endif
void wrong_write(char *block, int at);

#endif
'''
LIBRARY = {'third_party/throwing/license': 'Each person can use this library.\n',
           'third_party/throwing/throwing.hpp': '''
namespace throwing {
template <typename T> void fail(T number)
{
    throw number;
}
}
'''}
SANITIZED = {'b': 'heap-buffer-overflow', 'a': 'stack-buffer-overflow', 'g': 'global-buffer-overflow',
             'f': 'heap-use-after-free', 's': 'heap-buffer-overflow', 'd': 'shift exponent',
             'l': 'detected memory leaks'}
LINES = {'b': ('write_block', "block[at] = 'x';"), 'a': ('write_array', "place[at] = 'x';"),
         'g': ('write_global', "text[at] = 'x';"), 'f': ('read_free', "return (block[0] == 'y');"),
         's': ('wrong_write', "block[at] = 'x';"), 'd': ('main', 'return ((1 <<'), 'l': ('new_block', 'return (')}
NEEDS = {'c': {'include': ['src/wrong']},
         'cxx': {'flags': ['-fexceptions'], 'include': ['third_party/throwing', 'src/wrong']}}
GOOD, ENDINGS = {'c': 'nt', 'cxx': 'nte'}, {'c': 'c', 'cxx': 'cpp'}


def case_of(name, act, at):
    return {'name': '%s %s' % (name, act), 'run': ['{out}/%s{exe}' % name, act, str(at)], 'process': 'status',
            'kind': 'whole', 'catches': 'a program that does not start', 'claims': {'status': 0},
            'false': {'run': ['{python}', '-c', 'raise SystemExit(1)'], 'breaks': 'status'}}


def project_of(draw, names, at):
    files, cases = {**LIBRARY, **COUNTED, 'src/wrong/wrong.c': SHARED, 'src/wrong/wrong.h': HEADER}, []
    artifacts = [{'name': 'counted', 'kind': 'archive', 'sources': ['src/counted/counted.c'],
                  'include': ['src/counted']},
                 {'name': 'wrong', 'kind': 'library', 'sources': ['src/wrong/wrong.c'],
                  'include': ['src/wrong', 'src/counted'], 'link': ['{out}/counted.a']}]
    for language, name in names.items():
        path = 'src/%s/%s.%s' % (name, name, ENDINGS[language])
        files[path] = FOUND % (at, CASTS[language], at, CAUGHT[language])
        artifacts.append({'name': name, 'kind': 'program', 'sources': [path], 'link': ['{out}/wrong{library}'],
                          **NEEDS[language]})
        cases += [case_of(name, act, at) for act in (*SANITIZED, *GOOD[language])]
    files['tests/cases/main.toml'] = 'code = ["src/*/*"]\n' + toml_text({'case': draw.order(cases)})
    files['.toolchain/config/artifacts.toml'] = toml_text({'artifact': artifacts})
    return Project(draw.word(), (), tuple(files.items()))


def place_of(act, files):
    function, line = LINES[act]
    for path, text in files:
        lines = text.split('\n')
        starts = [at for at, one in enumerate(lines) if '%s(' % function in one and lines[at + 1:at + 2] == ['{']]
        if path.endswith(('.c', '.cpp')) and starts:
            return '%s:%d' % (path, next(at + 1 for at in range(starts[0], len(lines)) if line in lines[at]))
    return None


def report_of(name, act, said):
    found = re.search(r'^%s %s: .*\n(?:(?!\w+ \w: ).*\n)*' % (name, act), said, re.M)
    return found.group() if found else ''


def holds(draw, world):
    names, at = {language: draw.word() for language in ENDINGS}, 8 + draw.below(24)
    project = project_of(draw, names, at)
    said = world.run(world.folder('project', project), 'test', '--sanitize')
    lost = [(language, words) for language, name in names.items() for act, words in SANITIZED.items()
            if not re.search('^%s %s: .*%s' % (name, act, words), said.text, re.M)]
    claim(' as written' in said.text, '%s: %d %s' % (UNTRIED, said.status, said.text[-3000:]))
    claim(not lost, '%s: %s: %s' % (UNFOUND, lost, said.text[-3000:]))
    places = [(name, act, place_of(act, [(path, text) for path, text in project.more if name in path or act == 's']))
              for name in names.values() for act in SANITIZED]
    unlined = [row for row in places if row[2] not in report_of(row[0], row[1], said.text)]
    claim(not unlined, '%s: %s: %s' % (UNLINED, unlined, said.text[-3000:]))
    claim(said.status, '%s: %s' % (SILENT, said.text[-3000:]))
    good = sum(map(len, GOOD.values()))
    claim('%d as written' % good in said.text, '%s: %s' % (WRONG, said.text[-3000:]))
    return repr((names, at))
