# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""declarations checks what the text of a declaration shows: the types, their
names, the functions and the arguments.

is_callback  A library gives the type of its callback. The file shows that when
             it only gives the function as a value and never calls it.
check_heads  tree_rules reads each variable and each typedef in the syntax
             tree. So only the types with a body and the functions are left.
types_declared  A typedef that holds a type is 1 fault, and tree_rules has it.
check_prototypes  A name with __asm__ belongs to the system. Its arguments and
             its letters are no choice of ours.
"""
import re

from core.languages import HEADERS
from core.text_splitting import split_top
from syntax.c.c_source import (ASSIGNS, KEYWORDS, LABELS, SNAKE, TYPE, UPPER, enumerators_in, fields_in,
                               parameters, places_of_words, prototype_in, statement_before, without_inner)

ENUM = re.compile(r'\benum\b[^{};()]*\{([^{}]*)\}')
NEXT_ARGUMENT = re.compile(r'\s*[,})]')
CHAIN = re.compile(r'(?:->\s*\w+\s*(?:\[[^\]]*\]\s*)*){3}')
HIDDEN = re.compile(r'\btypedef\b[^;(){}]*\*\s*\w+\s*;')


def check_enums(src):
    for m in ENUM.finditer(src.code):
        items = [item for item in m.group(1).split(',') if item.strip()]
        valued = [ASSIGNS.search(item) is not None for item in items]
        if any(valued) and not all(valued) and valued != [True] + [False] * (len(items) - 1):
            src.say('V5', src.line_of(m.start()), 'only some elements of the enumeration have a value')


def check_hidden(src):
    for m in HIDDEN.finditer(src.code):
        src.say('V4', src.line_of(m.start()), 'a type hides a pointer')
    for m in CHAIN.finditer(without_inner(src.code)):
        src.say('V4', src.line_of(m.start()), 'more than 2 levels of dereference in one expression')


def check_heads(src, line, text):
    if prototype_in(text) and not src.path.endswith(HEADERS):
        src.say('H1', line, 'a function is declared in a source file')
    check_result(src, line, text, None)


def types_declared(src):
    return [m for m in TYPE.finditer(src.code) if (m['tag'] or m['end'] == '{')
            and not re.match(r'\s*typedef\b', statement_before(src.code, m.start()))]


def check_tagged_types(src, functions):
    for m in [] if src.path.endswith(HEADERS) else types_declared(src):
        inside = next((f.name for f in functions if f.open_at < m.start() < f.close_at), None)
        src.say('H1', src.line_of(m.start()), 'a type is declared in a source file', inside)


def check_tags(src):
    for m in TYPE.finditer(src.code):
        if m['tag'] and not SNAKE.match(m['tag']):
            src.say('V1', src.line_of(m.start('tag')), "the tag '%s' is not in snake_case" % m['tag'])


def check_field_names(src):
    for at, name in fields_in(src.code):
        if not SNAKE.match(name):
            src.say('V1', src.line_of(at), "the field '%s' is not in snake_case" % name)
    for at, name in enumerators_in(src.code):
        if not UPPER.match(name):
            src.say('V1', src.line_of(at), "'%s', of an enum, is not in UPPER_CASE" % name)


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


def check_outside(src, statements, functions, declared):
    code = src.code
    for begun, end in statements:
        text = code[begun:end]
        check_heads(src, src.line_of(begun + len(text) - len(text.lstrip())), text)
    check_tagged_types(src, functions)
    check_field_names(src)
    check_prototypes(src, statements)
    check_defined(src, functions, declared)


def check_parameters(src, line, params, name, foreign=False):
    count = parameters(params)
    if count < 0:
        src.say('F5', line, 'a function that takes nothing takes void', name)
    elif count > src.limits['arguments'] and not foreign:
        src.say('F5', line, '%d arguments, and %d is the most' % (count, src.limits['arguments']), name)
    for piece in split_top(params, ',') if count > 0 else []:
        piece = re.sub(r'\[\[[^\]]*\]\]|\[[^\]]*\]', '', without_inner(piece)).strip()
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
    named = prototype_in(text)
    if not named or named.group(1) == 'main' or LABELS.search(text):
        return
    head = named.string[:named.start()].rstrip(' \n(')
    if re.search(r'\bvoid(?:\s+(?:const|volatile|static|inline|extern))*\Z', head) or re.search(r'\bnodiscard\b', text):
        return
    src.say('F7', line, "'%s' returns a value and is not [[nodiscard]]" % named.group(1), function or named.group(1))
