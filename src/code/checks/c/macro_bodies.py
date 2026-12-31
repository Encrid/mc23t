# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""macro_bodies checks the text of each #define, since it is code too.

No statement of a function shows it. A macro of a public header can have no use
in the project, and then no syntax tree has it.

The words of A2 to A5 have checks of their own, which read the macros with the
code.

NDEBUG  It turns each assert off. compiler_flags reads it in the commands.
"""
import re

from checks.c.directives import last_line
from checks.c.function_bodies import ENDLESS, is_endless, nested_ternary
from checks.c.line_layout import LOOSE
from syntax.c.c_source import closing

NDEBUG = re.compile(r'\s*#\s*define\s+NDEBUG\b')
GOTO = re.compile(r'\bgoto\b')
LOOP = re.compile(r'\b(for|while)\s*(?=\()')


def bodies(src):
    lines = src.macros.split('\n')
    for n in src.directives:
        if src.word_at(n) == 'define':
            yield n, '\n'.join(lines[n - 1:last_line(src, n)])


def check_macros(src):
    for n, body in bodies(src):
        def say(rule, found, what, line=n, text=body):
            src.say(rule, line + text.count('\n', 0, found), what)
        if NDEBUG.match(src.directives[n]):
            src.say('F8', n, 'NDEBUG turns each assert off, and only the release build of the tools gives it')
        for m in GOTO.finditer(body):
            say('C3', m.start(), 'goto')
        for at, line in enumerate(body.split('\n')):
            loose = LOOSE.search(line)
            if loose:
                src.say('A2', n + at, "'%s' has no fixed width: use a type such as int32_t or size_t" % loose.group())
        for m in LOOP.finditer(body):
            if is_endless(m.group(1), body[m.end():closing(body, m.end()) + 1]):
                say('C5', m.start(), ENDLESS)
        if nested_ternary(body):
            say('C2', body.index('?'), 'nested or chained ternaries')
