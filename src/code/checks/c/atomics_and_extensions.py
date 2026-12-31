# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""atomics_and_extensions checks A3, A4 and A5: the atomics, the extensions of the
compiler and the code of 1 processor.

IMPLICIT     An atomic call with no memory order takes the strongest one, and
             nobody sees if that was the plan.
ATOMIC       Only the names of this file. A person checks an operator on a
             field that another file declares.
REQUIRED     The parts that only require can use, since only it stops the
             process on purpose.
PROCESSORS   Code for 1 processor needs an #else, or the other targets get
             nothing. A block with only an #include needs none.
"""
import re

EXPLICIT = ('atomic_store', 'atomic_load', 'atomic_exchange', 'atomic_compare_exchange_strong',
            'atomic_compare_exchange_weak', 'atomic_fetch_add', 'atomic_fetch_sub', 'atomic_fetch_or',
            'atomic_fetch_xor', 'atomic_fetch_and', 'atomic_flag_test_and_set', 'atomic_flag_clear')
CHANGED = re.compile(r'\b(\w+)\s*(?:\+\+|--|[-+*/%&|^]?=(?!=))')
STEPPED = re.compile(r'(?:\+\+|--)\s*((?:\w+\s*(?:->|\.)\s*)*\w+)')
IMPLICIT = re.compile(r'\b(%s)\s*\(' % '|'.join(EXPLICIT))
ATOMIC = re.compile(r'\b(?:atomic_(?:bool|char|schar|uchar|short|ushort|int|uint|long|ulong|llong|ullong|char8_t|'
                    r'char16_t|char32_t|wchar_t|\w+_t)|_Atomic)\b(?:\s+const\b)?\s*(\w+)\s*(?=[;,=\[)])')
BUILTINS = ('__builtin_align_up', '__builtin_align_down', '__builtin_convertvector', '__builtin_add_overflow',
            '__builtin_sub_overflow', '__builtin_mul_overflow', '__builtin_popcountg', '__builtin_clzg',
            '__builtin_ctzg')
ATTRIBUTES = ('gnu::cold', 'gnu::hot', 'gnu::noinline', 'gnu::always_inline', 'gnu::format', 'gnu::nonnull',
              'gnu::visibility', 'gnu::dllexport', 'clang::ext_vector_type', 'clang::matrix_type',
              'clang::import_module', 'clang::import_name', 'clang::export_name')
REQUIRED = {'__builtin_trap', 'clang::nomerge'}
REQUIRES = re.compile(r'(?:\w+_)?require\Z')
PRAGMA = re.compile(r'\b_Pragma\b|\b__extension__\b')
ONCE = re.compile(r'\s*#\s*pragma\s+once\b')
ASM = re.compile(r'\b(?:asm|__asm|__asm__)\b')
PROCESSORS = re.compile(r'\b(?:__x86_64__|__i386__|__aarch64__|__arm__|__arm64__|_M_X64|_M_IX86|_M_ARM64|_M_ARM|'
                        r'__riscv|__powerpc__|__powerpc64__|__wasm__|__wasm32__|__wasm64__)\b')
OPENS = ('if', 'ifdef', 'ifndef')
OTHERS = ('else', 'elif', 'elifdef', 'elifndef')


def check_atomics(src):
    code = src.words
    for m in re.finditer(r'\b_Atomic\b', code):
        src.say('A3', src.line_of(m.start()), 'the keyword _Atomic: write the type of <stdatomic.h> by its name')
    for n, line in src.directives.items():
        if re.match(r'\s*#\s*include\s*<threads\.h>', line):
            src.say('A3', n, '<threads.h>: a thread, a mutex or an event comes from the OS layer')
    for m in IMPLICIT.finditer(code):
        src.say('A3', src.line_of(m.start()), '%s: call %s_explicit with the memory order' % (m.group(1), m.group(1)))
    declared = {m.group(1): m.end(1) for m in ATOMIC.finditer(code)}
    for m in [*CHANGED.finditer(code), *STEPPED.finditer(code)] if declared else ():
        for name in re.findall(r'\w+', m.group(1)):
            if name in declared and m.start() != declared[name] - len(name):
                src.say('A3', src.line_of(m.start()),
                        "an operator on the atomic value '%s': call a function of <stdatomic.h>" % name)


def check_extensions(src, functions):
    code = src.words
    allowed = [(f.open_at, f.close_at) for f in functions if REQUIRES.match(f.name)]
    for m in re.finditer(r'\b__builtin_\w+', code):
        own = m.group() in REQUIRED and any(a < m.start() < b for a, b in allowed)
        if m.group() not in BUILTINS and not own:
            src.say('A4', src.line_of(m.start()), 'the extension %s is not in the list of A4' % m.group())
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


def check_processors(src):
    opened, lines = [], src.code.split('\n')
    for n in range(1, len(lines) + 1):
        line = src.directives.get(n)
        word = re.match(r'\s*#\s*(\w+)', line) if line is not None else None
        if line is None:
            if lines[n - 1].strip():
                for block in opened:
                    block['code'] = True
            continue
        if not word or src.directives.get(n - 1, '').rstrip().endswith('\\'):
            continue
        if word.group(1) in OPENS:
            for block in opened:
                block['code'] = True
            opened.append({'line': n, 'cpu': bool(PROCESSORS.search(line)), 'other': False, 'code': False})
        elif word.group(1) in OTHERS and opened:
            opened[-1]['other'] = True
        elif word.group(1) == 'endif' and opened:
            block = opened.pop()
            if block['cpu'] and block['code'] and not block['other']:
                src.say('A5', block['line'], 'the #if on a processor has no #else with the portable code')
        elif word.group(1) != 'include':
            for block in opened:
                block['code'] = True


def advanced_faults(src, functions, statements):
    check_atomics(src)
    check_extensions(src, functions)
    check_asm(src, functions, statements)
    check_processors(src)
