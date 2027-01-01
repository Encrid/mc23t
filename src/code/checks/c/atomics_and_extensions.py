# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""atomics_and_extensions checks A3, A4 and A5: the atomics, the extensions of the
compiler and the instructions of a processor. compiler_names has the parts that
need the names of the compilers.

IMPLICIT     An atomic call with no memory order takes the strongest one, and
             nobody sees if that was the plan.
REQUIRED     The attribute that belongs only to require.
"""
import re

EXPLICIT = ('atomic_store', 'atomic_load', 'atomic_exchange', 'atomic_compare_exchange_strong',
            'atomic_compare_exchange_weak', 'atomic_fetch_add', 'atomic_fetch_sub', 'atomic_fetch_or',
            'atomic_fetch_xor', 'atomic_fetch_and', 'atomic_flag_test_and_set', 'atomic_flag_clear')
IMPLICIT = re.compile(r'\b(%s)\s*\(' % '|'.join(EXPLICIT))
ATTRIBUTES = ('gnu::cold', 'gnu::hot', 'gnu::noinline', 'gnu::always_inline', 'gnu::format', 'gnu::nonnull',
              'gnu::visibility', 'gnu::dllexport', 'clang::ext_vector_type', 'clang::matrix_type',
              'clang::import_module', 'clang::import_name', 'clang::export_name')
REQUIRED = {'clang::nomerge'}
REQUIRES = re.compile(r'(?:\w+_)?require\Z')
PRAGMA = re.compile(r'\b_Pragma\b')
ONCE = re.compile(r'\s*#\s*pragma\s+once\b')
ASM = re.compile(r'\b(?:asm|__asm|__asm__)\b')


def check_atomics(src):
    code = src.words
    for m in re.finditer(r'\b_Atomic\b', code):
        src.say('A3', src.line_of(m.start()), 'the keyword _Atomic: write the type of <stdatomic.h> by its name')
    for n, line in src.directives.items():
        if re.match(r'\s*#\s*include\s*<threads\.h>', line):
            src.say('A3', n, '<threads.h>: a thread, a mutex or an event comes from the OS layer')
    for m in IMPLICIT.finditer(code):
        src.say('A3', src.line_of(m.start()), '%s: call %s_explicit with the memory order' % (m.group(1), m.group(1)))


def check_extensions(src, functions):
    code = src.words
    allowed = [(f.open_at, f.close_at) for f in functions if REQUIRES.match(f.name)]
    for m in PRAGMA.finditer(code):
        src.say('A4', src.line_of(m.start()), 'the extension %s is not in the list of A4' % m.group())
    for n in src.directives:
        if src.word_at(n) == 'pragma' and not ONCE.match(src.directives[n]):
            src.say('A4', n, 'a #pragma: A4 allows none')
    for m in re.finditer(r'\[\[(.*?)\]\]', code, re.S):
        for name in re.findall(r'\b(\w+\s*::\s*\w+)', m.group(1)):
            name = re.sub(r'\s+', '', name).replace('__gnu__', 'gnu').replace('__clang__', 'clang')
            own = name in REQUIRED and any(a < m.start() < b for a, b in allowed)
            if name not in ATTRIBUTES and not own:
                src.say('A4', src.line_of(m.start()), 'the attribute %s is not in the list of A4' % name)


def check_asm(src, functions, statements):
    code = src.code
    for m in ASM.finditer(code):
        inside = any(f.open_at < m.start() < f.close_at for f in functions)
        first = any(begun <= m.start() < end and not code[begun:m.start()].strip() for begun, end in statements)
        if inside or first:
            src.say('A5', src.line_of(m.start()), 'asm: the compiler does not examine its instructions')
    for m in ASM.finditer(src.macros):
        src.say('A5', src.line_of(m.start()), 'asm: the compiler does not examine its instructions')


def advanced_faults(src, functions, statements):
    check_atomics(src)
    check_extensions(src, functions)
    check_asm(src, functions, statements)
