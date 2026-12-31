# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""uses_in_code checks how the code of C++ uses what the project declares: its
functions, its templates, its structures and its variables.

check_qualifiers  A call with no qualifier takes the namespace of an argument.
check_template_arguments  A template with no arguments at its use lets the
                  compiler choose them.
check_values      The values of a structure have the names of its fields. An
                  array takes its values by position.
check_casts       A type before a bracket is a functional cast, or a list of
                  values with no `=`.
check_constants   A variable that stays has `constexpr` or `constinit`, so no
                  code runs before main.
check_given       The value of a parameter shows in each call, and a structure
                  goes through a pointer.
"""
import re

from core.text_splitting import split_top
from syntax.c.c_source import ASSIGNS, closing, statement_before

NUMBERS = r'float|double|bool|char|int|short|long|unsigned|signed|\w+_t'
CAST = re.compile(r'(?<![\w.:>])(%s)\s*([({])' % NUMBERS)
OF_TYPE = re.compile(r'\s*(?:\w+::)*\*|\s*\)\s*\(')
WHOLE = re.compile(r'(?<![\w.])(?<!->)(\w+)\b(?!\s*<)')
LIKE_CALL = re.compile(r'(?<![\w.])(\w+)\s+(\w+)\s*\(')
ENDED = re.compile(r'[^()]*(?:\([^()]*\)[^()]*)*\)\s*;')
LISTED = re.compile(r'(?<![\w.])((?:\w+::)*\w+)(?:<[^<>;{}()]*>)?\s+[*\s]*(\w+)\s*(?:\[[^\]]*\]\s*)*\{')
VALUED = re.compile(r'(?<![\w.])(\w+)(?:<[^<>;{}()]*>)?\s+(\w+)\s*((?:\[[^\]]*\]\s*)*)=\s*(\{)')
STAYS = re.compile(r'(?m)(?:^|(?<=[;{}]))[ \t]*(?:\[\[[^\]]*\]\]\s*)*'
                   r'(?=[^;{}()=]*\b(?:static|thread_local)\b)([^;{}()=]*?\b\w+\s*(?:\[[^\]]*\]\s*)*)(?=[;={])')


def check_qualifiers(src, facts):
    for m in re.finditer(r'(?<![\w.:~])([A-Za-z_]\w*)\s*\(', src.names):
        name = m.group(1)
        spaces = {one for one in facts.qualified.get(name, ()) if one.split('::')[-1] not in facts.types}
        left = statement_before(src.names, m.start()) if spaces else ''
        if not spaces or re.search(r'(?:->|::)\s*\Z', left):
            continue
        before = re.search(r'([\w>*\]]+)\s*[*&\s]*\Z', left)
        declares = before and before.group(1) not in ('return', 'else', 'do', 'case') and re.search(
            r'[\w>\]]\s+[*&]*\Z|[*&]\Z', left)
        if not declares:
            src.say('G5', src.line_of(m.start()), "'%s' with no qualifier: write %s::%s"
                    % (name, sorted(spaces)[0], name))


def check_template_arguments(src, facts):
    declared = {src.names.find(name, one.end) for one in src.templates for name in src.generics}
    for m in WHOLE.finditer(src.names):
        if (m.group(1) in facts.generics or m.group(1) in src.generics) and m.start() not in declared:
            src.say('A4', src.line_of(m.start()), "'%s' with no template arguments" % m.group(1))


def inside_of(text):
    return text[1:closing(text, 0)].strip() if text.startswith('{') else ''


def items_named(text, dimensions):
    inside = [inside_of(text.strip())]
    for _ in range(dimensions):
        inside = [inside_of(piece.strip()) for one in inside for piece in split_top(one, ',') if piece.strip()]
    return all(not one or one.startswith('.') for one in inside)


def check_values(src, facts):
    for m in VALUED.finditer(src.names):
        text = src.names[m.start(4):closing(src.names, m.start(4)) + 1]
        if m.group(1) in facts.structs and not items_named(text, m.group(3).count('[')):
            what = "the values of '%s' have no names: write {.field = value}" % m.group(2)
            src.say('V2', src.line_of(m.start()), what)


def check_casts(src, facts):
    named = {one.name_at for one in src.records}
    for m in CAST.finditer(src.names):
        before = statement_before(src.names, m.start())
        if re.search(r'\b(?:struct|union|class|enum|concept|sizeof|alignof)\s+\Z|[:<]\s*\Z|\)\s*->\s*\Z', before) \
                or m.group(2) == '(' and OF_TYPE.match(src.names, m.end()) or m.start() in named:
            continue
        if m.group(1) not in facts.demanded:
            src.say('A6', src.line_of(m.start()), "'%s%s': write static_cast, or = {.field = value}" % m.groups())
    for m in LISTED.finditer(src.names):
        if m.group(1).split('::')[-1] in facts.structs and m.group(2) not in ('final', 'override', 'const'):
            src.say('V2', src.line_of(m.start()), "'%s' has its values with no =" % m.group(2))
    for m in LIKE_CALL.finditer(src.names):
        if m.group(1) in facts.structs and ENDED.match(src.names, m.end()) \
                and any(f.open_at < m.start() < f.close_at for f in src.functions):
            src.say('V2', src.line_of(m.start()), "'%s' looks like a call: write = {}" % m.group(2))


def check_constants(src):
    for m in STAYS.finditer(src.names):
        if re.search(r'\b(?:const|thread_local)\b', m.group(1)) and not re.search(
                r'\b(?:constexpr|constinit|extern|operator|typedef)\b', m.group(1)):
            line = src.line_of(m.start(1) + len(m.group(1)) - len(m.group(1).lstrip()))
            src.say('G4', line, 'a variable that stays has no constexpr and no constinit')


def check_given(src, facts):
    for name, at, params in src.declarations:
        for piece in split_top(params, ','):
            words = re.findall(r'\w+', re.sub(r'\[\[[^\]]*\]\]|<[^<>]*>', '', piece))
            if ASSIGNS.search(piece):
                src.say('F5', src.line_of(at), "'%s' gives a value to a parameter: each call writes it" % name)
            kinds = [word for word in words[:-1] or words if word != 'const']
            if kinds and kinds[-1] in facts.structs and not re.search(r'[*\[&]', piece):
                what = "'%s' takes a copy of '%s': give it through a pointer" % (name, kinds[-1])
                src.say('F5', src.line_of(at), what)


def check_uses(src, facts):
    check_qualifiers(src, facts)
    check_template_arguments(src, facts)
    check_values(src, facts)
    check_casts(src, facts)
    check_constants(src)
    check_given(src, facts)
