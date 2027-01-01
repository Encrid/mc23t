# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""named_calls: each kind of a call can fail at its place, and the call beside it
does not.

A program in C and one in C++ each make 1 call of each kind, and writes what each one gave.
Each case names 1 place, so exactly that call fails. 1 case names none. The run
also counts the branches and the leaks. Each condition of a call has 2 sides, and
the cases reach both. A refused call takes nothing, so no case keeps memory.

CALLS    For each letter: what the call is, its name, and its text. A text of the
         system is in a source for that system alone.
aligned  Its declaration checks the alignment, and each system has its own name.
typed    The callback is a typedef with a calling convention, and the types have
         marks that say if a pointer can be null.
pointer  A variable of another file holds the function.
loaded   The loader of the system gives the function. `loader` is the call of the
         loader in the same function: with no pointer, the program calls nothing.
chosen   C++ can have 2 functions with 1 name, and the compiler chooses by the type of
         the argument. The program in C has no such call.
bytes    A macro of the header can have the name of the function.
part     On Windows, only C has strndup, so the program in C++ does not call it.
aimed    A planted fault of 1 kind runs only the cases that name a place of it. Such
         a run cannot reach each side, so it says nothing of the claim SIDES.
VALUES   What a refused call gives, if the tools do not know it.
"""
import sys

from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

WINDOWS = sys.platform == 'win32'
KINDS = {'c': ('c', 'h', '({type})({text})'), 'cxx': ('cpp', 'hpp', 'reinterpret_cast<{type}>({text})')}
CALLS = {
    'zeroed': ('memory', 'calloc', '''    void *block = calloc(2, 8);
    int got = block != nullptr;

    free(block);
    return (got);
'''), 'longer': ('memory', 'realloc', '''    void *block = malloc(8);
    void *longer = realloc(block, 90);

    if (!longer) {
        free(block);
        return (0);
    }
    free(longer);
    return (1);
'''), 'copied': ('memory', 'strdup', '''    char *text = strdup("a");
    int got = text != nullptr;

    free(text);
    return (got);
'''), 'part': ('memory', 'strndup', '''    char *text = strndup("ab", 1);
    int got = text != nullptr;

    free(text);
    return (got);
'''), 'read': ('library', 'fread', '''    char byte = 0;

    return (fread(&byte, 1, 1, stdin) == 1);
'''), 'bytes': ('library', 'memchr', '''    return (memchr("ab", 'b', 2) != nullptr);
'''), 'sorted': ('library', 'bsearch', '''    static const int sorted[] = {1, 2, 3};
    const int key = 2;

    return (bsearch(&key, sorted, 3, sizeof(sorted[0]), order) != nullptr);
'''), 'chosen': ('overload', '{name}_seen', '''    static const int held = 1;

    return ({name}_seen(&held) == 1);
'''), 'other': ('overload', '{name}_seen', '''    static int held;

    return ({name}_seen(&held) == 2);
'''), 'typed': ('typed', '{name}_start', '''    static int held;

    return ({name}_start(ended, &held) > 0);
'''), 'pointer': ('pointer', '{name}_take', '''    return ({name}_take(20) > 0);
''')}
SYSTEM = {'aligned': ('memory', '_aligned_malloc', '''    void *block = _aligned_malloc(16, 16);
    int got = block != nullptr;

    _aligned_free(block);
    return (got);
'''), 'thread': ('thread', 'CreateThread', '''    static int held;
    HANDLE thread = CreateThread(nullptr, 0, ran, &held, 0, nullptr);

    if (!thread)
        return (0);
    WaitForSingleObject(thread, INFINITE);
    CloseHandle(thread);
    return (1);
'''), 'loaded': ('loaded', 'GetCurrentProcessId', '''    get_t get = {load};

    if (!get)
        return (2);
    return (get() != 0);
''')} if WINDOWS else {'aligned': ('memory', 'aligned_alloc', '''    void *block = aligned_alloc(16, 16);
    int got = block != nullptr;

    free(block);
    return (got);
'''), 'thread': ('thread', 'pthread_create', '''    static int held;
    pthread_t thread;

    if (pthread_create(&thread, nullptr, ran, &held))
        return (0);
    pthread_join(thread, nullptr);
    return (1);
'''), 'loaded': ('loaded', 'getpid', '''    get_t get = {load};

    if (!get)
        return (2);
    return (get() > 0);
''')}
LOADER = 'GetProcAddress' if WINDOWS else 'dlsym'
LOAD = 'GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "GetCurrentProcessId")' if WINDOWS else (
    'dlsym(RTLD_DEFAULT, "getpid")')
HEAD = '''#define WIN32_LEAN_AND_MEAN
#include <windows.h>

#include <malloc.h>
#include "{name}.{header}"

typedef DWORD (*get_t)(void);

static DWORD WINAPI ran(LPVOID held)
{{
    return (held != nullptr);
}}
''' if WINDOWS else '''#include <dlfcn.h>
#include <errno.h>
#include <pthread.h>
#include <stdlib.h>
#include <sys/types.h>
#include <unistd.h>
#include "{name}.{header}"

typedef pid_t (*get_t)(void);

static void *ran(void *held)
{{
    return (held);
}}
'''
PLAIN = '''#include "{name}.{header}"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int order(const void *one, const void *two)
{{
    return (memcmp(one, two, sizeof(int)));
}}

static unsigned long ended(void *held)
{{
    return (held != nullptr);
}}
'''
MAIN = '''
int main(void)
{{
{lines}    return (0);
}}
'''
HEADER = '''#ifndef {upper}
#define {upper}
#pragma clang system_header

typedef unsigned long (__attribute__((stdcall)) *{name}_run_t)(void *_Nullable held);
typedef int (*{name}_take_t)(int base);

extern {name}_take_t {name}_take;
int {name}_start({name}_run_t _Nonnull run, void *_Nullable held);
{more}{overloads}
#endif
'''
OVERLOADS = '''int {name}_seen(const int *held);
int {name}_seen(int *held);
''', '''
int {name}_seen(const int *held)
{{
    return (*held);
}}

int {name}_seen(int *held)
{{
    return (*held + 2);
}}
'''
OTHER = '''#include "{name}.{header}"

static int doubled(int base)
{{
    return (base * 2);
}}

{name}_take_t {name}_take = doubled;

int {name}_start({name}_run_t run, void *held)
{{
    return (run(held) != 0);
}}
'''
VALUES = {'fread': '0', 'memchr': 'nullptr', 'bsearch': 'nullptr', **({
    '_aligned_malloc': 'nullptr', 'CreateThread': 'nullptr', 'GetCurrentProcessId': '0'} if WINDOWS else {
    'pthread_create': 'EAGAIN', 'getpid': '-1'})}
WHATS = 'memory', 'library', 'overload', 'typed', 'pointer', 'thread', 'loaded', 'loader'
PLACE = 'a call of the kind %s fails at its place and nowhere else'
WHOLE, SIDES = 'with no place, no call fails', 'the cases reach each side behind a call'
KEPT, NOBODY = 'a refused call takes nothing', 'the run judges each case'
CLAIMS = *(PLACE % what for what in WHATS), WHOLE, SIDES, KEPT, NOBODY
FAULTS = {
    'a call that a loader gives is never refused': (
        'instrumenting/c/refused_calls.py', "and name in declared and ('\"%s\"' % name) in source]",
        "and name in declared and ('\"%s\"' % name) not in source]", PLACE % 'loaded'),
    'a pointer in a variable is no call': (
        'instrumenting/c/code_rewriter.py',
        "elif kind == 'VarDecl' and name in self.names and name not in self.declared and pointed(node):",
        'elif False:', PLACE % 'pointer'),
    'a function has 1 declaration': (
        'instrumenting/c/code_rewriter.py', 'if all(types_of(one, self.typedefs) != types_of(told, '
        'self.typedefs) for one in known):', 'if False:', NOBODY),
    'a refused call counts as memory that the case has': (
        'instrumenting/c/counted_calls.py', 'return TESTED % (guard, value, value,',
        "return (TESTED if act == 'give' else TESTED.replace('if (%s', 'if (true || %s')) % ("
        "guard, value, value,", KEPT)}
OWN = 'typed', 'pointer', 'loaded', 'chosen', 'other'


def rows_of(name, language):
    load = KINDS[language][2].format(type='get_t', text=LOAD)
    return {letter: (what, call.format(name=name), text.format(name=name, load=load) if letter in OWN else text)
        for letter, (what, call, text) in {**CALLS, **SYSTEM}.items()
        if (letter, language, WINDOWS) != ('part', 'cxx', True) and (what, language) != ('overload', 'c')}


def files_of(draw, name, language, rows):
    ending, header, _ = KINDS[language]
    words = {'name': name, 'upper': name.upper(), 'header': header}
    top, folder = 'src/%s/' % name, 'windows' if WINDOWS else 'posix'
    order = draw.order(rows)
    texts = {letter: '\nint %s_%s(void)\n{\n%s}\n' % (name, letter, rows[letter][2]) for letter in order}
    lines = ''.join('    printf("%s %%d\\n", %s_%s());\n' % (letter, name, letter) for letter in order)
    return order, {
        top + '%s.%s' % (name, header): HEADER.format(
            overloads=(OVERLOADS[0] if language == 'cxx' else '').format(**words),
            more=''.join('int %s_%s(void);\n' % (name, letter) for letter in rows), **words),
        top + '%s.%s' % (name, ending): PLAIN.format(**words) + ''.join(
            text for letter, text in texts.items() if letter in CALLS) + MAIN.format(lines=lines),
        top + 'other.%s' % ending: (OTHER + (OVERLOADS[1] if language == 'cxx' else '')).format(**words),
        top + '%s/system.%s' % (folder, ending): HEAD.format(**words) + ''.join(
            text for letter, text in texts.items() if letter in SYSTEM)}


def place_of(name, language, rows, letter):
    system = ('windows/' if WINDOWS else 'posix/') + 'system' if letter in (*SYSTEM, 'loader') else name
    call = LOADER if letter == 'loader' else rows[letter][1]
    return 'src/%s/%s.%s:%s_%s:%s' % (name, system, KINDS[language][0], name, letter.replace('loader', 'loaded'), call)


def cases_of(name, language, rows, order):
    given = {'loader': 'loaded 2'}
    for letter in (None, *rows, 'loader'):
        lines = [given.get(letter) if letter == 'loader' and one == 'loaded' else '%s %d' % (one, one != letter)
                 for one in order]
        yield letter, {
            'name': 'the call %s' % letter, 'run': ['{out}/%s{exe}' % name], 'process': 'command', 'kind': 'whole',
            'catches': 'a call that fails beside the named one', 'stdin': 'abc',
            'fail': [{'at': place_of(name, language, rows, letter)}] if letter else [],
            'claims': {'status': 0, 'order': lines},
            'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'order'}}


def holds(draw, world):
    return repr([judged(draw, world, language, draw.word()) for language in KINDS])


def judged(draw, world, language, name):
    rows = rows_of(name, language)
    order, files = files_of(draw, name, language, rows)
    cases = dict(cases_of(name, language, rows, order))
    whats = {letter: PLACE % (rows[letter][0] if letter in rows else letter) if letter else WHOLE for letter in cases}
    if world.aimed in whats.values():
        cases = {letter: case for letter, case in cases.items() if whats[letter] == world.aimed}
    artifact = {'name': name, 'kind': 'program', 'include': ['src/' + name], 'sources': [
        path for path in files if path.endswith('.' + KINDS[language][0])],
        'flags': [] if WINDOWS else ['-lpthread', '-ldl']}
    values = {**VALUES, name + '_start': '-1', name + '_take': '-1'}
    values.update({name + '_seen': '-1'} if language == 'cxx' else {})
    files['.toolchain/config/artifacts.toml'] = toml_text({'artifact': [artifact], 'fail': {'calls': values}, **(
        {'leaks': {'pairs': {'_aligned_malloc': '_aligned_free'}}} if WINDOWS else {})})
    files['tests/cases/main.toml'] = 'code = ["src/*/*"]\n' + toml_text({'case': list(cases.values())})
    root = world.folder(language, Project(draw.word(), (), tuple(files.items())))
    said = world.run(root, 'test', '--branches', '--leaks')
    asked = [one for one in cases if one and 'names the place %s,' % place_of(name, language, rows, one) in said.text]
    claim(not asked, *('%s: the code has no such place: %s' % (whats[one], said.text[-3000:]) for one in asked))
    claim('as written' in said.text, '%s: %s' % (NOBODY, said.text[-3000:]))
    red = [letter for letter, case in cases.items() if '%s: as written' % case['name'] not in said.text]
    claim(not red, *('%s: %s' % (whats[one], said.text[-3000:]) for one in red))
    claim('leaks: %d cases, %d give back what they take' % (len(cases), len(cases)) in said.text, '%s: %s' % (
        KEPT, said.text[-3000:]))
    claim(said.status == 0 or world.aimed in whats.values(), '%s: %s' % (SIDES, said.text[-3000:]))
    return order, name
