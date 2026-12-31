# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""declared_names checks what a file of Slang declares outside of the code that
runs: the names, the variables, the arguments and the generic parameters.

given_names   An interface of the standard library gives the names of its
              functions. An extension that adds this interface holds only them.
              So each other name in snake case stays a rule for the project.
check_value   A shader parameter is an input that the program of the processor
              sets, and groupshared is the memory of 1 group. Neither has
              `static`. A `static` that is not constant is state.
TYPE_NAME     The form of each type. `let n : int` in a generic is a value.
KNOWN         A statement that names no variable.
"""
import re

from core.text_splitting import split_top
from syntax.c.c_source import ASSIGNS, SNAKE, UPPER, parameters
from syntax.slang.slang_source import LEADS, outside_brackets

TYPE_NAME = re.compile(r'[a-z_][a-z0-9_]*_t\Z')
FORMS = {SNAKE: 'is not in snake_case', UPPER: 'is not in UPPER_CASE',
         TYPE_NAME: 'is not in snake_case with _t at the end'}
TYPES = ('struct', 'class', 'interface', 'enum')
KNOWN = re.compile(r'\s*%s(?:import|__include|module|implementing|using|static_assert|get|set|ref)\b' % LEADS)
NAMED = re.compile(r'\s*%s(?:(?:typealias|associatedtype|struct|class|interface|enum)\s+(\w+)|typedef\b.*?(\w+)\s*\Z)'
                   % LEADS, re.S)
LOOSE_POINTER = re.compile(r'\w\*+\s|\s\*+\s')
GENERIC = re.compile(r'\s*<([^{};]*?)>\s*(?:[(:{]|where\b|\Z)')
LONE_GENERIC = re.compile(r'\b(?:extension|__generic)\s*<([^{};<>]*(?:<[^<>]*>[^{};<>]*)*)>')
BASES = re.compile(r':\s*([\w\s,.&]+)')


def last_word(text):
    words = re.findall(r'[A-Za-z_]\w*', re.sub(r'\[[^\[\]]*\]', '', text))
    return words[-1] if len(words) > 1 or re.search(r':\s*\w', text) else None


def name_and_head(piece):
    head = piece[:ASSIGNS.search(piece).start()] if ASSIGNS.search(piece) else piece
    before, colon, _ = head.partition(':')
    words = re.findall(r'[A-Za-z_]\w*', re.sub(r'\[[^\[\]]*\]', '', before))
    return (words[-1] if len(words) > 1 or colon and words else None), before


def say_name(src, line, what, name, form=SNAKE, rule='V1'):
    if name and not form.match(name):
        src.say(rule, line, "%s '%s' %s" % (what, name, FORMS[form]))


def given_names(parts):
    found = set()
    for part in (one for one in parts if one.kind == 'extension'):
        bases = BASES.search(part.head)
        words = re.findall(r'\w+', bases.group(1)) if bases else []
        if words and not any(SNAKE.match(word) for word in words):
            found |= {id(one) for one in parts if part.begun < one.begun < part.end}
    return found


def check_arguments(src, line, params):
    count = parameters(params)
    if count < 0:
        src.say('F5', line, 'a function that takes nothing takes void')
    elif count > src.limits['arguments']:
        src.say('F5', line, '%d arguments, and %d is the most' % (count, src.limits['arguments']))
    for piece in split_top(params, ',') if count > 0 else []:
        name, head = name_and_head(piece)
        say_name(src, line, 'the parameter', name)
        if LOOSE_POINTER.search(head):
            src.say('V3', line, 'the pointer symbol belongs on the name')


def check_generic(src, part, line):
    start = part.begun + part.head.find(part.name) + len(part.name)
    found = [GENERIC.match(src.names, start, part.open_at)] if part.kind != 'extension' else []
    found += LONE_GENERIC.finditer(src.names, part.begun, part.open_at)
    for piece in [piece for one in found if one for piece in split_top(one.group(1), ',')]:
        words = re.findall(r'[A-Za-z_]\w*', re.split('[:=]', piece)[0])
        kinds = [word for word in words if word not in ('each', 'typename')]
        say_name(src, line, 'the generic parameter', words[-1] if words else None,
                 TYPE_NAME if len(kinds) == 1 else SNAKE)


def check_value(src, part, line):
    for n, piece in enumerate(split_top(part.head, ',')):
        name, head = name_and_head('x ' + piece if n else piece)
        first = part.head.split('=')[0]
        static, constant = re.search(r'\bstatic\b', first), re.search(r'\bconst\b', first)
        if not name:
            src.say('L1', line, 'the check does not know this declaration')
        elif constant and (static or not part.level):
            say_name(src, line, 'the constant', name, UPPER)
        else:
            say_name(src, line, 'the variable', name)
        if static and not constant:
            src.say('G4', line, "'%s' is a global variable that is not constant" % name)
        if LOOSE_POINTER.search(head):
            src.say('V3', line, 'the pointer symbol belongs on the name')


def check_statement(src, part, line, given):
    named, bare = NAMED.match(part.head), outside_brackets(part.head)
    called = re.search(r'(\w+)\s*\(', part.head[:len(bare.split('=')[0])])
    if KNOWN.match(part.head):
        return
    if named:
        if not given:
            say_name(src, line, 'the type', named.group(1) or named.group(2), TYPE_NAME)
    elif called and called.start(1) == len(bare[:called.end(1)].rstrip()) - len(called.group(1)):
        inside = part.head[called.end():part.head.rfind(')')]
        if not given:
            say_name(src, line, 'the function', called.group(1), rule='F2')
        check_arguments(src, line, inside)
    else:
        check_value(src, part, line)


def check_part(src, part, given):
    line = src.line_of(part.begun)
    if part.kind == 'statement':
        check_statement(src, part, line, given)
    elif part.kind == 'function':
        if not given:
            say_name(src, line, 'the function', part.name, rule='F2')
        check_generic(src, part, line)
        check_arguments(src, line, part.params)
    elif part.kind == 'subscript':
        check_arguments(src, line, part.params)
    elif part.kind == 'extension':
        check_generic(src, part, line)
    elif part.kind not in ('accessor', 'unknown'):
        if not given or part.kind not in TYPES:
            say_name(src, line, 'the %s' % part.kind, part.name, TYPE_NAME if part.kind in TYPES else SNAKE)
        check_generic(src, part, line)
    for item in split_top(src.code[part.open_at + 1:part.end], ',') if part.kind == 'enum' else []:
        say_name(src, line, 'the item of an enum', item.split('=')[0].strip(), UPPER)


def check_names(src, parts):
    given = given_names(parts)
    for part in parts:
        check_part(src, part, id(part) in given)
