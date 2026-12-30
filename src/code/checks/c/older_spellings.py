# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""older_spellings holds each older spelling of C and the form of C23 for it.

OLDER  The table of the rules N1 to N13. The check reads the directives too,
       and no comment and no string.
"""
import re

OLDER = {
    'N1': (r'\bNULL\b', 'nullptr'),
    'N2': (r'#\s*include\s*<stdbool\.h>', 'nothing: bool, true and false are keywords'),
    'N3': (r'\b_Bool\b', 'bool'),
    'N4': (r'\b_Alignof\b', 'alignof'),
    'N5': (r'\b_Alignas\b', 'alignas'),
    'N6': (r'\b_Static_assert\b', 'static_assert'),
    'N7': (r'\b_Thread_local\b|\bTHREAD_LOCAL\b', 'thread_local'),
    'N8': (r'\b_Noreturn\b', '[[noreturn]]'),
    'N9': (r'\b__attribute__\b|\b__declspec\b', 'an attribute in brackets: [[gnu::...]], [[clang::...]]'),
    'N10': (r'\benum\s*(?::[^{;]*)?\{', 'a named enum with its width: enum name : uint32_t {'),
    'N11': (r'\benum\s+\w+\s*\{', 'the enum with its width stated: enum name : uint32_t {'),
    'N12': (r'\(void\)\s*[A-Za-z_]\w*\s*;', '[[maybe_unused]] where the parameter is declared'),
    'N13': (r'=\s*\{\s*0\s*\}\s*[;,]', '= {}'),
}


def check_older(src, left_out=()):
    for rule, (older, newer) in [row for row in OLDER.items() if row[0] not in left_out]:
        for m in re.finditer(older, src.plain, re.M):
            src.say(rule, src.plain.count('\n', 0, m.start()) + 1, '%s  ->  %s' % (' '.join(m.group().split()), newer))
