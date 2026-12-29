# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import re

from checks.c import style
from checks.c.style import Source, checked_files
from core import exceptions, shared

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


def found_in(path, text):
    code = Source(path, text).plain
    found = []
    for rule, (older, newer) in OLDER.items():
        for m in re.finditer(older, code, re.M):
            line = code.count('\n', 0, m.start()) + 1
            found.append((path, line, rule, ' '.join(m.group(0).split()), newer))
    return found


def excused(listed, path, rule):
    found = False
    for entry in listed:
        if entry['rule'] == rule and exceptions.is_path(entry, path):
            found = exceptions.used(entry)
    return found


def main():
    style.configure(shared.arguments().root)
    paths = checked_files()
    listed, faults = exceptions.listed(exceptions.entries_of(style.CONFIG, 'c23', style.ROOT), 'c23', OLDER)
    found = [fault for path in paths for fault in found_in(path, (style.ROOT / path).read_text(encoding='utf-8'))]
    kept = ['%s:%d: %s %s  ->  %s' % fault for fault in found if not excused(listed, fault[0], fault[2])]
    shared.report(kept + faults + exceptions.stale(listed), len(paths))


if __name__ == '__main__':
    main()
