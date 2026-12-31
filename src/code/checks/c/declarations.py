# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""declarations checks what stands outside of a function: the types, the names,
the variables and the arguments.

CALL_MARK    A static thread_local pointer or count tells which call runs. It
             is the 1 global variable that can change.
is_callback  A library gives the type of its callback. The file shows that when
             it only gives the function as a value and never calls it.
check_kind   The words of a declaration can come in many orders, so the first
             form that fits decides.
check_prototypes  A name with __asm__ belongs to the system. Its arguments and
             its letters are no choice of ours.
"""
import re

from core.languages import HEADERS
from core.text_splitting import split_top
from syntax.c.c_source import (ASSIGNS, BLOCK_TYPE, DECLARES, KEYWORDS, LABELS, QUALIFIER, SNAKE, UPPER, closing,
                               constant_in, name_before_bracket, parameters, places_of_words, same_length)

ENUM = re.compile(r'\benum\b[^{};()]*\{([^{}]*)\}')
NEXT_ARGUMENT = re.compile(r'\s*[,})]')
CHAIN = re.compile(r'(?:->\s*\w+\s*(?:\[[^\]]*\]\s*)*){3}')
HIDDEN = re.compile(r'\btypedef\b[^;(){}]*\*\s*\w+\s*;')
CALL_MARK = re.compile(r'\s*(?=[^=]*\bstatic\b)(?=[^=]*\bthread_local\b)(?:[^=(\[]*\*|(?:static|thread_local|\s)+'
                       r'(?:u?int(?:8|16|32|64)_t|size_t))\s*\w+\s*(?:=[^=]|;|\Z)')


def check_enums(src):
    for m in ENUM.finditer(src.code):
        items = [item for item in m.group(1).split(',') if item.strip()]
        valued = [ASSIGNS.search(item) is not None for item in items]
        if any(valued) and not all(valued) and valued != [True] + [False] * (len(items) - 1):
            src.say('V5', src.line_of(m.start()), 'only some elements of the enumeration have a value')


def check_hidden(src):
    for m in HIDDEN.finditer(src.code):
        src.say('V4', src.line_of(m.start()), 'a type hides a pointer')
    for m in CHAIN.finditer(src.code):
        src.say('V4', src.line_of(m.start()), 'more than 2 levels of dereference in one expression')


def check_kind(src, lines, text, bare, declared):
    line, last_line = lines
    in_header = src.path.endswith(HEADERS)
    if bare.startswith('typedef'):
        last = re.search(r'(\w+)\s*(?:\[[^\]]*\])?\Z', bare)
        name = last if '{' in bare else re.search(r'\(\s*\*\s*(\w+)\s*\)\s*\(', bare) or last
        if name and not name.group(1).endswith('_t'):
            src.say('V1', last_line if '{' in bare else line, "the type '%s' does not end with _t" % name.group(1))
        if not in_header:
            src.say('H1', line, 'a type is declared in a source file')
    elif re.match(r'(?:(?:%s)\s+)*(?:struct|enum|union)\b[^=(]*\{' % QUALIFIER, bare):
        if not in_header:
            src.say('H1', line, 'a type is declared in a source file')
        start = bare.index('{')
        rest = bare[closing(bare, start) + 1:].strip()
        if rest:
            kind = re.sub(r'\b(?:struct|enum|union)\b(?:\s+\w+)?\s*\Z', 'int ', bare[:start])
            check_variables(src, line, kind + rest, in_header)
    elif re.match(r'(?:struct|enum|union)\s+\w+\Z', bare):
        if not in_header:
            src.say('H1', line, 'a type is declared in a source file')
    elif re.match(r'static_assert\b', bare) or re.match(r'[A-Z_][A-Z0-9_]*\s*\(', bare):
        pass
    elif re.search(r'\)\s*\Z', bare) and not ASSIGNS.search(bare):
        if not in_header:
            src.say('H1', line, 'a function is declared in a source file')
        check_result(src, line, text, None)
    elif DECLARES.match(bare):
        check_global(src, line, bare, declared)


def check_global(src, line, bare, declared):
    in_header = src.path.endswith(HEADERS)
    check_variables(src, line, bare, in_header)
    outside = re.search(r'\b(?:static|extern|constexpr)\b', bare.split('=')[0])
    named = DECLARES.match(bare)
    if not in_header and not outside and named.group('name') not in declared:
        src.say('G5', line, "'%s' is used in this file alone, and is not static" % named.group('name'))


def check_tags(src, statements):
    for begun, end in statements:
        bare = re.sub(r'\[\[[^\]]*\]\]', lambda m: same_length(m.group()), src.code[begun:end])
        for m in re.finditer(r'\b(?:struct|union|enum)\s+([A-Za-z_]\w*)', bare):
            if not SNAKE.match(m.group(1)):
                src.say('V1', src.line_of(begun + m.start(1)), "the tag '%s' is not in snake_case" % m.group(1))


def check_field_names(src, begun, end):
    bare = re.sub(r'\[\[[^\]]*\]\]', lambda m: same_length(m.group()), src.code[begun:end])
    for m in re.finditer(r'\b(?:struct|union)\b[^{;]*\{', bare):
        at = begun + m.end()
        for field in split_top(bare[m.end():closing(bare, m.end() - 1)], ';'):
            named = re.search(r'([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*(?::\s*\d+\s*)?\Z', field)
            if named and '{' not in field and not SNAKE.match(named.group(1)):
                src.say('V1', src.line_of(at + named.start(1)), "the field '%s' is not in snake_case" % named.group(1))
            at += len(field) + 1
    for m in re.finditer(r'\benum\b[^{;]*\{([^}]*)\}', bare):
        at = begun + m.start(1)
        for item in m.group(1).split(','):
            name = item.split('=')[0].strip()
            if name and not UPPER.match(name):
                src.say('V1', src.line_of(at + item.index(name)), "'%s', of an enum, is not in UPPER_CASE" % name)
            at += len(item) + 1


def check_prototypes(src, statements):
    code = src.code
    for m in re.finditer(r'\(\s*\*\s*(?:(?:const|volatile)\s+)*\w+\s*\)\s*\(([^()]*)\)', code):
        check_parameters(src, src.line_of(m.start()), m.group(1), None)
    for begun, end in statements:
        labels = LABELS.search(code, begun, end)
        text = code[begun:labels.start() if labels else end]
        foreign = bool(labels and re.search(r'\b__asm', labels.group()))
        m = re.search(r'\b([A-Za-z_]\w*)\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*\Z', text)
        if m and not ASSIGNS.search(text) and not re.match(r'\s*(?:typedef|static_assert)\b', text) \
                and m.group(1) not in KEYWORDS and not UPPER.match(m.group(1)):
            check_parameters(src, src.line_of(begun + m.start()), m.group(2), m.group(1), foreign)
            if not SNAKE.match(m.group(1)) and not foreign:
                src.say('F2', src.line_of(begun + m.start()), "the function '%s' is not in snake_case" % m.group(1))


def is_callback(src, f):
    if not re.search(r'\bstatic\b', f.prefix) or not f.name:
        return False
    uses = [at for at in places_of_words(src.code).get(f.name, ()) if not f.start <= at < f.open_at]
    return bool(uses) and all(NEXT_ARGUMENT.match(src.code, at + len(f.name)) for at in uses)


def check_defined(src, functions, declared):
    in_header = src.path.endswith(HEADERS)
    for f in functions:
        static = re.search(r'\bstatic\b', f.prefix)
        exported = re.search(r'\b\w*(?:EXPORT|_API)\b|\bdllexport\b|\bvisibility\b', f.prefix) or f.macro
        if in_header and not re.search(r'\bstatic\s+inline\b|\binline\s+static\b', f.prefix):
            src.say('H1', src.line_of(f.start), "'%s' is defined in a header and is not static inline" % f.name, f.name)
        if not in_header and re.search(r'\binline\b', f.prefix):
            src.say('H1', src.line_of(f.start), "'%s' is static inline in a source file" % f.name, f.name)
        if static and not f.macro:
            check_result(src, src.line_of(f.start), f.prefix + '(' + f.params + ')', f.name)
        if not in_header and not static and not exported and f.name != 'main' and f.name not in declared:
            src.say('G5', src.line_of(f.start), "'%s' is used in this file alone, and is not static" % f.name, f.name)
        for m in [] if in_header else BLOCK_TYPE.finditer(src.code, f.open_at, f.close_at):
            src.say('H1', src.line_of(m.start()), 'a type is declared in a source file', f.name)


def check_outside(src, statements, functions, declared):
    code = src.code
    for begun, end in statements:
        text = ' '.join(code[begun:end].split())
        line = src.line_of(begun + len(code[begun:end]) - len(code[begun:end].lstrip()))
        if text:
            bare = re.sub(r'\[\[[^\]]*\]\]\s*', '', text)
            last_line = src.line_of(begun + len(code[begun:end].rstrip()))
            check_kind(src, (line, last_line), text, bare, declared)
            check_field_names(src, begun, end)
    check_prototypes(src, statements)
    check_defined(src, functions, declared)


def check_variables(src, line, text, in_header):
    first = DECLARES.match(text)
    prefix = re.split(r'[*(]', text[:first.start('name')], maxsplit=1)[0] if first else ''
    for k, piece in enumerate(split_top(text, ',')):
        declared = DECLARES.match(prefix + piece if k else piece)
        if not declared:
            continue
        name = declared.group('name')
        if in_header and ASSIGNS.search(piece) and not re.search(r'\bconstexpr\b', prefix):
            src.say('H1', line, "'%s' is defined in a header and is not constexpr" % name)
        if not constant_in(declared):
            if not CALL_MARK.match(prefix + piece if k else piece):
                src.say('G4', line, "'%s' is a global variable that is not constant" % name)
        elif not UPPER.match(name):
            src.say('V1', line, "the global constant '%s' is not in UPPER_CASE" % name)


def check_parameters(src, line, params, name, foreign=False):
    count = parameters(params)
    if count < 0:
        src.say('F5', line, 'a function that takes nothing takes void', name)
    elif count > src.limits['arguments'] and not foreign:
        src.say('F5', line, '%d arguments, and %d is the most' % (count, src.limits['arguments']), name)
    for piece in split_top(params, ',') if count > 0 else []:
        piece = re.sub(r'\[\[[^\]]*\]\]|\[[^\]]*\]', '', piece).strip()
        pointer = re.search(r'\(\s*\*\s*(?:(?:const|volatile)\s+)*(\w+)\s*\)', piece)
        words = re.findall(r'[A-Za-z_]\w*', piece)
        own = pointer.group(1) if pointer else words[-1] if len(words) > 1 else None
        kind = [word for word in words if word not in ('const', 'volatile')][:1]
        if not foreign and name not in src.public and (pointer or (kind and kind[0] in src.function_types)):
            src.say('V4', line, "the parameter '%s' is a pointer to a function" % own, name)
        if own and not SNAKE.match(own) and own not in KEYWORDS:
            src.say('V1', line, "the parameter '%s' is not in snake_case" % own, name)
        if re.match(r'(?:(?:const|volatile)\s+)*struct\s+\w+(?:\s+\w+)?\s*\Z', piece):
            src.say('F5', line, "the structure '%s' is a copy: give it through a pointer" % piece, name)


def check_result(src, line, text, function):
    bare = re.sub(r'\[\[[^\]]*\]\]', '', text)
    named = name_before_bracket(bare)
    head = bare[:named.start()].rstrip(' (') if named else ''
    is_variable = head.endswith('*') and ')' in named.group()
    if not named or is_variable or named.group(1) == 'main' or LABELS.search(text):
        return
    if re.search(r'\bvoid(?:\s+(?:const|volatile|static|inline|extern))*\Z', head) or re.search(r'\bnodiscard\b', text):
        return
    src.say('F7', line, "'%s' returns a value and is not [[nodiscard]]" % named.group(1), function or named.group(1))
