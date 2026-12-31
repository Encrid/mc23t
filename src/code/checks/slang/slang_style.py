# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""slang_style checks each file of Slang against src/guidelines/coding_style.md
and src/guidelines/coding_style_slang.md. A fault names its rule.

slangc gives no syntax tree that a program can read, so this reads the text.
The rules on the lines and on the statements are those of C, and the same code
and the same limits check them.

shader_faults  Gives the faults of 1 text. It needs no file.
ShaderWalk     A function of a type starts 1 level deeper.
check_places   A piece of code that the reader does not know is a fault.
check_calls    slangc finds a recursion that an entry point reaches. This finds
               the others. It leaves the functions that share a name to slangc,
               since only their types tell them apart.
CALLS          A name behind a dot is a function of a type. So it cannot call a
               function that stands in no type.
check_opening  slangc reads a pragma that turns a warning off, and then a
               compile with -warnings-as-errors ends with 0.
"""
import re

from checks.c.declarations import check_enums, check_hidden
from checks.c.directives import check_directives
from checks.c.function_bodies import ENDLESS, Walk, block_of, check_body, is_endless
from checks.c.line_layout import check_lines
from checks.slang.declared_names import LOOSE_POINTER, check_names
from core.arguments import arguments
from core.file_classes import CODE, none_of, taken
from core.headers import header_of
from core.report import report
from core.settings import config_of
from syntax.c.c_source import SNAKE, UPPER, tokens_of
from syntax.slang.slang_source import RUNS, SlangSource, parted

READS = ((CODE,), ('slang',))
CALLS = re.compile(r'(?:(\.|->)\s*|(?<!\w))([A-Za-z_]\w*)\s*(?:<[\w\s,.:<>]*>\s*)?\(')
OPENS = re.compile(r'\s*(?:__exported\s+)?(?:module|import|implementing|__include|using)\b')
SILENT = re.compile(r'\s*#\s*pragma\s+warning\b')


class ShaderWalk(Walk):
    def __init__(self, src, part):
        super().__init__(src, part)
        self.blocks = [block_of(part.level + 1, part.level, 0, False, False)]
        self.tokens = tokens_of(self.code, part.open_at + 1, part.close_at)

    def bound(self, kind, head, n):
        if is_endless(kind, head):
            self.say_at('C5', n, ENDLESS)

    def declaration(self, declares, text, n, end):
        super().declaration(declares, text, n, end)
        name, constant = declares.group('name'), re.search(r'\bconst\b', text[:declares.start('name')])
        if not SNAKE.match(name) and not (constant and UPPER.match(name)):
            self.say_at('V1', n, "'%s' is not in snake_case" % name)
        if LOOSE_POINTER.search(text.split('=')[0]):
            self.say_at('V3', n, 'the pointer symbol belongs on the name')


def check_comments(src):
    known = (src.text.startswith('/*') and 1) + (header_of(src.path, src.text) is not None)
    for start, _, _ in src.comments[known:]:
        src.say('F6', start, 'a comment that is not the legal notice or the header')


def check_after(src, part):
    after = src.line_of(part.end) + 1
    gap = 0
    while after + gap <= len(src.lines) and not src.lines[after + gap - 1].strip():
        gap += 1
    if after + gap <= len(src.lines) and gap != (src.lines[after + gap - 1].strip()[:1] != '}'):
        src.say('G2', after, '%d empty lines after a function, and it is one, or none before a bracket' % gap)


def check_places(src, parts):
    ended = 0
    for part in parts:
        n = src.line_of(part.begun)
        column = part.begun - (src.code.rfind('\n', 0, part.begun) + 1)
        if part.kind == 'unknown':
            src.say('L1', n, 'the check does not know this code, so it reads nothing in it')
        if n == ended:
            src.say('L1', n, 'more than one declaration on the line')
        elif not src.lines[n - 1][:column].strip() and column != 4 * part.level:
            src.say('L2', n, 'indented by %d, and its level is %d' % (column, part.level))
        ended = src.line_of(part.end) if part.open_at is None or part.kind in RUNS else n
        if part.open_at is not None and part.kind != 'unknown':
            check_brackets(src, part)


def check_brackets(src, part):
    last = src.line_of(part.end)
    if src.lines[last - 1].strip() not in ('}', '};'):
        src.say('L4', last, 'a closing bracket is alone on its line')
    elif len(src.lines[last - 1]) - len(src.lines[last - 1].lstrip()) != 4 * part.level:
        src.say('L2', last, 'a closing bracket is not at the level of what it closes')
    if part.kind not in RUNS and not src.lines[src.line_of(part.open_at) - 1].rstrip().endswith('{'):
        src.say('L4', src.line_of(part.open_at), 'an opening bracket is not at the end of its line')


def called_through(calls, name):
    found, waiting = set(), [name]
    while waiting:
        fresh = calls.get(waiting.pop(), set()) - found
        found |= fresh
        waiting += fresh
    return found


def check_calls(src, functions):
    names = [part.name for part in functions]
    inner = {part.name for part in functions if part.level}
    calls = {part.name: {name for dot, name in CALLS.findall(src.names, part.open_at, part.end)
                         if not dot or name in inner} for part in functions if names.count(part.name) == 1}
    for part in functions:
        if part.name in called_through(calls, part.name):
            src.say('C4', src.line_of(part.begun), "'%s' calls itself, directly or through others" % part.name)


def check_opening(src, parts):
    for n, line in src.directives.items():
        if SILENT.match(line):
            src.say('A4', n, 'a #pragma changes the warnings')
    first = next((part.begun for part in parts if not OPENS.match(part.head)), len(src.code))
    late = [part.begun for part in parts if part.begun > first and OPENS.match(part.head)]
    late += [src.text.find(line) for line in src.directives.values()
             if re.match(r'\s*#\s*include\b', line) and src.text.find(line) > first]
    for at in late:
        src.say('H6', src.line_of(at), 'an import or an include after a declaration')


def check_bodies(src, parts):
    for m in re.finditer(r'=>\s*\{', src.names):
        src.say('F4', src.line_of(m.start()), 'a lambda with a block: make it a function, so that its lines count')
    src.flowing()
    for part in (one for one in parts if one.kind in RUNS):
        part.close_at = part.end
        check_body(src, part, ShaderWalk(src, part))
        check_after(src, part)


def shader_faults(path, text, limits):
    src = SlangSource(path, text, limits)
    parts = list(parted(src))
    functions = [part for part in parts if part.kind == 'function']
    if len(functions) > limits['functions']:
        src.say('O3', src.line_of(functions[limits['functions']].begun),
                'the file has %d functions, and %d is the most' % (len(functions), limits['functions']))
    check_comments(src)
    check_lines(src)
    check_directives(src)
    check_enums(src)
    check_hidden(src)
    check_places(src, parts)
    check_names(src, parts)
    check_calls(src, functions)
    check_opening(src, parts)
    check_bodies(src, parts)
    return src.found


def main():
    root = arguments().root
    limits, paths = config_of(root)['style']['c'], taken(root, *READS)
    found = [fault[:4] for path in paths
             for fault in shader_faults(path, (root / path).read_text(encoding='utf-8'), limits)]
    report(['%s:%d: %s %s' % fault for fault in sorted(set(found))], len(paths), absent=none_of(READS[1]))
