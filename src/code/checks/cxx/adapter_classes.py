# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""adapter_classes checks each class that a library demands:
src/guidelines/code.md, The adapter of a library.

No setting names a library. A base or a macro is of others if the project does
not declare it.

is_demanded  A base of others, or a mark, makes a type such a class.
stands_at    A mark is a macro of others at a type, a function or a field. No
             empty line follows it: else the macro is a line of its own. A
             name in capitals before the last name is a type.
pieces_of    The pieces of a type: its fields and its functions.
PLAIN        A marked field: 1 type and 1 name. The constructor sets it.
SIZE         The size of an array can hold a call such as sizeof. The field is
             no function for that.
add_demanded  The places that keep the form of the library: the head of the
             type, and the head of each of its functions.
"""
import re

from checks.cxx.adapter_functions import check_builder, check_held
from syntax.c.c_source import closing, without_inner

MACRO = re.compile(r'\s*([A-Z][A-Z0-9_]*)\b\s*(\(?)')
ACCESS = re.compile(r'\s*(?:public|private|protected)\s*:(?!:)')
EMPTY_LINE = re.compile(r'\n[ \t]*\n')
LAST_NAME = re.compile(r'[\s*]*\w+\s*(?:\Z|[=\[,(]|:(?!:))')
CALLED = re.compile(r'(~?\w+)\s*\((?![^<>]*(?<!-)>)')
SIZE = re.compile(r'\[[^\]]*\]')
BEFORE_BRACKET = re.compile(r'(\w+)\s*\(')
OUTSIDE = re.compile(r'\b(\w+)\s*::\s*(~?\w+)\s*(\()')
FIELD = re.compile(r'\s*(?:const\s+)?(?:struct\s+)?[\w:]+(?:\s+const)?\s*\*\s*(?:const\s+)?\w+\s*\Z')
PLAIN = re.compile(r'(?!.*\b(?:static|mutable|constexpr|constinit|inline|friend|using|typedef|volatile)\b)'
                   r'\s*(?:[\w:]+\s+)*[\w:]+(?:\s*<.*>)?(?:\s+const\b)?[\s*]+(?:const\s+)?\w+'
                   r'\s*(?:\[[^\]]*\]\s*)*(?::\s*\w+\s*)?\Z', re.S)


def base_names(record):
    names = [re.sub(r'<.*', '', one, flags=re.S) for one in re.split(r',(?![^<]*>)', record.bases)]
    return [re.findall(r'\w+', one)[-1] for one in names if re.search(r'\w', one)]


def stands_at(src, start, stop, macros):
    text, at, marks = src.names[start:stop], 0, []
    while True:
        access, macro = ACCESS.match(text, at), MACRO.match(text, at)
        if access:
            at, marks = access.end(), []
        elif macro and macro.group(1) not in macros:
            end = closing(text, macro.end() - 1) + 1 if macro.group(2) else macro.end(1)
            gap = src.text[start + end:start + end + len(text[end:]) - len(text[end:].lstrip())]
            marks = [] if EMPTY_LINE.search(gap) else [*marks, (at, bool(macro.group(2)))]
            at = end
        else:
            break
    if marks and not macro and not marks[-1][1] and LAST_NAME.match(text, at):
        at = marks.pop()[0]
    return bool(marks) and not macro, start + at


def is_marked(src, one, facts):
    return stands_at(src, one.first, one.begun, facts.macros)[0]


def is_demanded(src, one, facts):
    names = base_names(one)
    return not facts.types.intersection(names) and (bool(names) or is_marked(src, one, facts))


def pieces_of(one):
    at = begun = one.open_at + 1
    while at < one.close_at:
        char = one.names[at]
        if char == ';':
            yield begun, None, at
            begun = at + 1
        elif char == '{':
            end = closing(one.names, at)
            yield begun, at, end
            begun = at = end + 1
            continue
        elif char in '([':
            at = closing(one.names, at)
        at += 1
    if one.names[begun:one.close_at].strip():
        yield begun, None, one.close_at


def check_field(src, one, head, line, mark, open_at):
    if mark and (open_at or not PLAIN.match(without_inner(head))):
        src.say('V2', line, "a marked field of '%s' is 1 type and 1 name, with no value" % one.name)
    elif not mark and (open_at or not FIELD.match(head)):
        src.say('V2', line, "a field of '%s' has no mark and is not the pointer to our context" % one.name)


def check_item(src, one, item, facts):
    begun, open_at, end = item
    mark, start = stands_at(src, begun, open_at or end, facts.macros)
    head = src.names[start:open_at or end]
    line = src.line_of(start + len(head) - len(head.lstrip()))
    if not head.strip():
        return 0
    called = CALLED.search(SIZE.sub('[]', without_inner(head.partition('=')[0])))
    if re.match(r'\s*(?:struct|union|class|enum|typedef|using|friend)\b', head):
        src.say('V2', line, "'%s' holds a type" % one.name)
    elif not called:
        check_field(src, one, head, line, mark, open_at)
        return not mark
    elif called.group(1) == one.name:
        if open_at:
            check_builder(src, one.name, start, (open_at, end), facts)
    elif not re.search(r'\boverride\b', head) and not mark:
        src.say('V2', line, "the library does not demand '%s' of '%s'" % (called.group(1), one.name))
    elif open_at:
        check_held(src, one.name, open_at, end, facts)
    return 0


def check_type(src, one, facts):
    line, mark = src.line_of(one.begun), is_marked(src, one, facts)
    if not one.final and not mark:
        src.say('V2', line, "'%s' is a class of an adapter and is not final" % one.name)
    if one.word != 'struct' and not mark:
        src.say('V2', line, "write struct for '%s'" % one.name)
    if not mark and not re.fullmatch(r'[a-z_][a-z0-9_]*_t', one.name):
        src.say('V1', line, "the type '%s' is not in snake_case with _t at the end" % one.name)
    fields = sum(check_item(src, one, item, facts) for item in pieces_of(one))
    if fields > 1:
        src.say('V2', line, "'%s' has %d fields with no mark, and only the pointer to our context has none"
                % (one.name, fields))


def outside_bodies(src, names):
    for m in OUTSIDE.finditer(src.names):
        end = closing(src.names, m.start(3))
        after = re.match(r'\s*(?:const\s*)?(?::[^;{}]*)?\{', src.names[end + 1:])
        if m.group(1) in names and after:
            yield m, end + after.end(), closing(src.names, end + after.end())


def add_demanded(src, one):
    src.demanded.append((one.begun, one.open_at))
    for begun, open_at, end in pieces_of(one):
        src.demanded.append((begun, open_at or end))
        if open_at and one.name not in BEFORE_BRACKET.findall(src.names, begun, open_at):
            src.bodies.append((one.name, begun, open_at, end, 1))


def check_classes(src, facts):
    for one in src.records:
        for name in facts.types.intersection(base_names(one)):
            src.say('V2', src.line_of(one.begun), "the base '%s' of '%s' is of the project: put it in a field"
                    % (name, one.name))
    found = [one for one in src.records if is_demanded(src, one, facts)]
    for one in found:
        check_type(src, one, facts)
        add_demanded(src, one)
    for m, open_at, end in outside_bodies(src, facts.demanded):
        begun = max(src.names.rfind(char, 0, m.start()) for char in ';}') + 1
        src.demanded.append((begun, open_at))
        src.bodies.append((m.group(1), begun, open_at, end, 0))
        if m.group(2) == m.group(1):
            check_builder(src, m.group(1), m.start(2), (open_at, end), facts)
        else:
            check_held(src, m.group(1), open_at, end, facts)
    return found
