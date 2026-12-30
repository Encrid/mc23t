# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""bases_of_others checks each type that has a base of a library:
src/guidelines/code.md, A base of others.

No setting names a library. A base or a macro is of others if the project does
not declare it.

divided     The types with a base of others. A base of the project is a fault.
stands_at   A macro of others stands at the type or at the function, so the
            library demands it in this form. It then gives the name and the
            keyword of the type too.
pieces_of   The pieces of a type: its fields and its functions.
CALL        1 call. Its arguments give values, and decide nothing.
check_call  The base can have 1 call too, of its function with the same name.
            It stands before ours, after it, or in its arguments.
demanded    The places that keep the form of the library: the head of the type,
            and the head of each of its functions.
"""
import re

from syntax.c.c_source import closing

MACRO = re.compile(r'\s*([A-Z][A-Z0-9_]*)\b\s*(\(?)')
ACCESS = re.compile(r'\s*(?:public|private|protected)\s*:(?!:)')
CALL = re.compile(r'(?:return\s*\(?\s*)?((?:\w+\s*(?:<[^<>;]*>\s*)?::\s*)*)(\w+)\s*(?:<[^<>;]*>\s*)?\(')
DECIDES = re.compile(r'\?|&&|\|\||\{|(?<![=!<>])=(?!=)|\+\+|--')
OUTSIDE = re.compile(r'\b(\w+)\s*::\s*(~?\w+)\s*(\()')
FIELD = re.compile(r'\s*(?:const\s+)?(?:struct\s+)?[\w:]+(?:\s+const)?\s*\*\s*(?:const\s+)?\w+\s*\Z')


def base_names(record):
    names = [re.sub(r'<.*', '', one, flags=re.S) for one in re.split(r',(?![^<]*>)', record.bases)]
    return [re.findall(r'\w+', one)[-1] for one in names if re.search(r'\w', one)]


def divided(src, own_types):
    found = []
    for one in src.records:
        names = base_names(one)
        ours = [name for name in names if name in own_types]
        if ours:
            src.say('V2', src.line_of(one.begun), "the base '%s' of '%s' is of the project: put it in a field"
                    % (ours[0], one.name))
        elif names:
            found.append(one)
    return found


def stands_at(src, start, stop, macros):
    text, at, found = src.names[start:stop], 0, False
    while True:
        access, macro = ACCESS.match(text, at), MACRO.match(text, at)
        if access:
            at = access.end()
        elif macro and macro.group(1) not in macros:
            found, at = True, closing(text, macro.end() - 1) + 1 if macro.group(2) else macro.end()
        else:
            return found, start + at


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


def check_call(src, one, name, open_at, end, own):
    text, line = src.names[open_at + 1:end], src.line_of(open_at)
    calls = [part.strip() for part in text.split(';') if part.strip()]
    ours = 0
    for part in calls:
        call = CALL.match(part)
        stop = closing(part, call.end() - 1) if call else 0
        inside = part[call.end():stop] if call else ''
        if not call or part[stop + 1:].strip(' )') or DECIDES.search(inside):
            src.say('V2', line, "a function of '%s' does more than 1 call of a function of ours" % one.name)
            return
        ours += not (call.group(1) and call.group(2) == name) and call.group(2) in own
    if ours != 1 or len(calls) > 2:
        src.say('V2', line, "a function of '%s' does not give its call to 1 function of ours" % one.name)


def check_builder(src, one, head, open_at, end):
    line, fields = src.line_of(open_at), [one.names[begun:last] for begun, stop, last in pieces_of(one) if not stop]
    if src.names[open_at + 1:end].strip():
        src.say('V2', line, "the constructor of '%s' only gives the base its arguments" % one.name)
    given = head.partition(')')[2].partition(':')[2]
    first = re.match(r'\s*(?:\w+\s*::\s*)*(\w+)', given)
    if given.strip() and (not first or re.search(r'\)\s*,', given)
                          or any(re.search(r'\b%s\s*\Z' % first.group(1), field) for field in fields)):
        src.say('V2', line, "the constructor of '%s' sets a field: a function of ours sets it" % one.name)


def check_item(src, one, item, macros, own):
    begun, open_at, end = item
    mark, start = stands_at(src, begun, open_at or end, macros)
    head = src.names[start:open_at or end]
    line = src.line_of(start + len(head) - len(head.lstrip()))
    if not head.strip():
        return 0
    called = re.search(r'(~?\w+)\s*\(', head)
    if re.match(r'\s*(?:struct|union|class|enum|typedef|using|friend)\b', head):
        src.say('V2', line, "'%s' holds a type" % one.name)
    elif not called:
        if not FIELD.match(head) or open_at:
            src.say('V2', line, "a field of '%s' that is not a pointer to our context" % one.name)
        return 1
    elif called.group(1) == one.name:
        if open_at:
            check_builder(src, one, head, open_at, end)
    elif not re.search(r'\boverride\b', head) and not mark:
        src.say('V2', line, "the library does not demand '%s' of '%s'" % (called.group(1), one.name))
    elif open_at:
        check_call(src, one, called.group(1), open_at, end, own)
    return 0


def check_type(src, one, macros, own):
    line = src.line_of(one.begun)
    mark = stands_at(src, one.first, one.begun, macros)[0]
    if not one.final and not mark:
        src.say('V2', line, "'%s' has a base of others and is not final" % one.name)
    if one.word != 'struct' and not mark:
        src.say('V2', line, "write struct for '%s'" % one.name)
    if not mark and not re.fullmatch(r'[a-z_][a-z0-9_]*_t', one.name):
        src.say('V1', line, "the type '%s' is not in snake_case with _t at the end" % one.name)
    fields = sum(check_item(src, one, item, macros, own) for item in pieces_of(one))
    if fields > 1:
        src.say('V2', line, "'%s' has %d fields, and it has 1: the pointer to our context" % (one.name, fields))


def outside_bodies(src, names):
    for m in OUTSIDE.finditer(src.names):
        end = closing(src.names, m.start(3))
        after = re.match(r'\s*(?:const\s*)?(?::[^;{}]*)?\{', src.names[end + 1:])
        if m.group(1) in names and after:
            yield m, end + after.end(), closing(src.names, end + after.end())


def check_others(src, facts):
    found = divided(src, facts.types)
    for one in found:
        check_type(src, one, facts.macros, facts.functions)
        src.demanded.append((one.begun, one.open_at))
        for begun, open_at, end in pieces_of(one):
            src.demanded.append((begun, open_at or end))
            if open_at and not re.search(r'\b%s\s*\(' % one.name, src.names[begun:open_at]):
                src.bodies.append((one.name, begun, open_at, end, 1))
    for m, open_at, end in outside_bodies(src, facts.others):
        begun = max(src.names.rfind(char, 0, m.start()) for char in ';}') + 1
        src.demanded.append((begun, open_at))
        src.bodies.append((m.group(1), begun, open_at, end, 0))
        one = facts.others[m.group(1)]
        if m.group(2) == m.group(1):
            check_builder(src, one, src.names[m.end(3):open_at], open_at, end)
        else:
            check_call(src, one, m.group(2), open_at, end, facts.functions)
    return found
