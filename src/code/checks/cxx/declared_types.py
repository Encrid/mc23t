# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""declared_types checks the structures, the enumerations, the templates and the
concepts of a file of C++.

check_fields    A structure holds fields only. A field has no type of its own
                there, no value and no function.
check_template  Each type parameter has its concept in the clause requires. The
                clause has a line of its own.
SHORT           A concept in the place of `typename` hides the clause.
VALUE           A value parameter is an integer or an item of an enumeration.
check_constant_if  Its condition reads a parameter of its template. Else the
                build knows the answer, and #if shows it.
"""
import re

from checks.cxx.project_facts import named_template
from core.text_splitting import split_top
from syntax.c.c_source import ASSIGNS, SNAKE, closing

TYPE_NAME = re.compile(r'[a-z_][a-z0-9_]*_t\Z')
ENUM = re.compile(r'\benum\b(\s+class\b|\s+struct\b)?\s*(\w*)\s*(:(?!:)[^{;]*)?([{;])')
SHORT = re.compile(r'\s*(\w+)\s+\w+\s*\Z')
VALUE = re.compile(r'\s*(?:const\s+)?(?:bool|char|int|\w+_t)\s+\w+\s*\Z')
TOLD = re.compile(r'\b(?:struct|union|class)\s+(\w+)\s*;')
REPEATED = re.compile(r'\b(struct|union|enum)\s+(\w+_t)\b(?=\s*[*)&,>]|\s+(?!final\b)\w)')


def check_fields(src, one):
    for piece in split_top(src.names[one.open_at + 1:one.close_at], ';'):
        at = one.open_at + 1 + src.names[one.open_at + 1:one.close_at].find(piece)
        line = src.line_of(at + len(piece) - len(piece.lstrip()))
        bare = re.sub(r'\[\[[^\]]*\]\]|\balignas\s*\([^()]*(?:\([^()]*\)[^()]*)*\)', '', piece).strip()
        if re.match(r'(?:struct|union|enum|class)\b[^;]*\{', bare) or re.match(r'typedef\b', bare):
            src.say('V2', line, "'%s' holds a type: declare it at the level of the file" % one.name)
        elif re.match(r'static\b', bare):
            src.say('V2', line, "'%s' holds a static variable or function" % one.name)
        elif ASSIGNS.search(bare) or re.search(r'\w\s*\{', bare) and '(' not in bare:
            src.say('V2', line, "a field of '%s' has a value: give it when you make the variable" % one.name)
        elif re.search(r'\(', bare) and not re.search(r'\(\s*\*', bare):
            src.say('V2', line, "'%s' holds a function: a structure holds fields only" % one.name)


def check_records(src, others):
    for one in src.records:
        line = src.line_of(one.begun)
        if one in others:
            continue
        if not TYPE_NAME.match(one.name):
            src.say('V1', line, "the type '%s' is not in snake_case with _t at the end" % one.name)
        check_fields(src, one)
    for m in re.finditer(r'\b(struct|union)\s*(?:\[\[[^\]]*\]\]\s*)*\{', src.names):
        src.say('V1', src.line_of(m.start()), 'a %s with no name' % m.group(1))
    for m in re.finditer(r'\btypedef\s+(?:struct|union|enum)\b', src.names):
        src.say('V1', src.line_of(m.start()), 'a second name for a type: give the name to the type itself')
    for m in TOLD.finditer(src.names):
        if not SNAKE.match(m.group(1)):
            src.say('V1', src.line_of(m.start()), "the type '%s' is not in snake_case" % m.group(1))
    for m in REPEATED.finditer(src.names):
        src.say('V1', src.line_of(m.start()), 'the keyword %s before the name of a type' % m.group(1))


def check_enumerations(src):
    for m in ENUM.finditer(src.names):
        line = src.line_of(m.start())
        if not m.group(1):
            if m.group(4) == '{' or m.group(3):
                src.say('V1', line, 'an enum with no class: write enum class name_t : uint32_t')
            continue
        if not TYPE_NAME.match(m.group(2)):
            src.say('V1', line, "the type '%s' is not in snake_case with _t at the end" % m.group(2))
        if not m.group(3):
            src.say('V1', line, "'%s' has no width" % m.group(2))


def check_parameter(src, line, piece, clause, concept, facts):
    named = re.fullmatch(r'\s*typename\s+(\w+)\s*', piece)
    short = SHORT.match(piece)
    if '=' in piece:
        src.say('A4', line, 'a template with a default argument: each use writes it')
    elif re.search(r'\btemplate\b', piece):
        src.say('A4', line, 'a template as the argument of a template')
    elif named:
        if not TYPE_NAME.match(named.group(1)):
            src.say('V1', line, "the type parameter '%s' is not in snake_case with _t at the end" % named.group(1))
        if not concept and named.group(1) not in re.findall(r'\w+', clause):
            src.say('A4', line, "the type parameter '%s' has no concept in the clause requires" % named.group(1))
    elif short and short.group(1) in facts.concepts:
        src.say('A4', line, 'a concept in the place of typename: write the clause requires')
    elif not VALUE.match(piece):
        src.say('A4', line, "the parameter '%s' is no type and no integer" % ' '.join(piece.split()))


def check_template(src, one, facts):
    line, clause = src.line_of(one.start), one.requires.group(1) if one.requires else ''
    concept = re.match(r'\s*concept\b', src.names[one.end:])
    if not one.params.strip():
        src.say('A4', line, 'a specialization: give the function its own name')
        return
    for piece in split_top(one.params, ','):
        check_parameter(src, line, piece, clause, concept, facts)
    if clause:
        at = one.requires.start(1)
        column = at - (src.names.rfind('\n', 0, at) + 1)
        alone = not src.names[at - column:at].strip()
        if not alone or column != 4 + indent_of(src, line):
            src.say('L3', line, 'the clause requires is on the line after template, 1 level deeper')
    name, after = named_template(src, one)
    if name and re.match(r'\s*<', src.names[src.names.find(name, one.end) + len(name):]):
        src.say('A4', line, "a specialization of '%s'" % name)


def indent_of(src, line):
    return len(src.lines[line - 1]) - len(src.lines[line - 1].lstrip())


def check_constant_if(src):
    for m in re.finditer(r'\bif\s+constexpr\s*(\()', src.names):
        held = src.names[m.end():closing(src.names, m.start(1))]
        near = [one for one in src.templates if one.end < m.start() < body_end(src, one)]
        words = {re.findall(r'\w+', ' ' + piece)[-1] for one in near for piece in split_top(one.params or '_', ',')}
        if not words & set(re.findall(r'\w+', held)):
            src.say('A4', src.line_of(m.start()), 'if constexpr with a condition that reads no parameter of a template')


def body_end(src, one):
    open_at = src.names.find('{', one.end)
    return closing(src.names, open_at) if open_at >= 0 else one.end


def check_declared(src, facts, others):
    check_records(src, others)
    check_enumerations(src)
    check_constant_if(src)
    for one in src.templates:
        check_template(src, one, facts)
    for m in re.finditer(r'\btemplate\b(?!\s*<)', src.names):
        src.say('A4', src.line_of(m.start()), 'an explicit instantiation: a use makes the copy')
    for name, start, _ in src.concepts:
        if not SNAKE.match(name) or name.endswith('_t'):
            src.say('V1', src.line_of(start), "the concept '%s' is in snake_case, with no _t at the end" % name)
