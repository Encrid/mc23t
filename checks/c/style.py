# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import fnmatch
import re

from checks.c import atomics_and_extensions
from checks.c.declarations import check_enums, check_hidden, check_outside
from checks.c.directives import check_directives, check_guard, check_includes
from checks.c.function_bodies import check_function
from checks.c.line_layout import check_lines
from checks.c.older_spellings import OLDER, check_older
from core import check_exceptions
from core.arguments import arguments
from core.report import report
from core.settings import config_of
from syntax.c.c_source import Source, TYPED_POINTER, c_files, file_scope

RULES = ('O1', 'O2', 'O3', 'O4', 'G2', 'G3', 'G4', 'G5', 'F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8', 'L1',
         'L2', 'L3', 'L4', 'L5', 'L6', 'V1', 'V2', 'V3', 'V4', 'V5', 'C1', 'C2', 'C3', 'C5', 'A1', 'A2', 'A3', 'A4',
         'A5', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6', *OLDER)
ELSEWHERE = ('G1', 'C4', 'A6', 'P2', 'P3', 'P4', 'P5', 'P6', 'P7', 'P8')
CHECKED = re.compile(r'[a-z]+(?:-[A-Za-z0-9_.]+)+\Z')


def check_layout(src, functions):
    for start, end, _ in src.comments[1 if src.text.startswith('/*') else 0:]:
        near = [f.name for f in functions if src.line_of(f.start) - 1 <= end and start <= src.line_of(f.close_at)]
        src.say('F6', start, 'a comment that is not the legal notice', near[0] if near else None)
    if len(functions) > src.limits['functions']:
        src.say('O3', src.line_of(functions[src.limits['functions']].start),
                'the file has %d functions, and %d is the most' % (len(functions), src.limits['functions']))
    for f in functions:
        after = src.line_of(f.close_at) + 1
        gap = 0
        while after + gap <= len(src.lines) and not src.lines[after + gap - 1].strip():
            gap += 1
        if after + gap <= len(src.lines) and gap != 1:
            src.say('G2', after, '%d empty lines after a function, and it is one' % gap, f.name)


def check_file(src, functions):
    check_layout(src, functions)
    check_directives(src)
    check_guard(src)
    check_enums(src)
    check_hidden(src)
    check_includes(src)


def file_faults(path, text, declared, limits, types):
    src = Source(path, text, limits, types)
    types.update(TYPED_POINTER.findall(src.code))
    functions, statements = file_scope(src)
    check_lines(src)
    check_file(src, functions)
    check_outside(src, statements, functions, declared)
    atomics_and_extensions.advanced_faults(src, functions, statements)
    check_older(src)
    for f in functions:
        check_function(src, f)
    return src.found


def prototypes(root, paths):
    names, types = set(), set()
    for path in paths:
        if path.endswith('.h'):
            src = Source(path, (root / path).read_text(encoding='utf-8'))
            names.update(re.findall(r'\b([A-Za-z_]\w*)\s*\(', src.code))
            types.update(TYPED_POINTER.findall(src.code))
            names.update(re.findall(r'\bextern\b[^;(]*?\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*;', src.code))
    return names, types


def main():
    root = arguments().root
    config = config_of(root)
    paths = c_files(root)
    declared, types = prototypes(root, paths)
    listed, faults = check_exceptions.listed(style_exceptions(check_exceptions.entries_of(config, 'style', root)),
                                             'style', RULES)
    found = []
    for path in paths:
        found += file_faults(path, (root / path).read_text(encoding='utf-8'), declared, config['style'], types)
    found.sort(key=lambda fault: fault[:4])
    kept = ['%s:%d: %s %s' % (path, line, rule, what) for path, line, rule, what, function in found
            if not excused(listed, rule, path, function)]
    report(kept + faults + check_exceptions.stale(listed), len(paths))


def style_exceptions(entries):
    return [entry for entry in entries
            if entry.get('rule') not in ELSEWHERE and not CHECKED.match(str(entry.get('rule')))]


def excused(listed, rule, path, function):
    found = False
    for entry in listed:
        where, _, name = entry['path'].partition(':')
        if entry['rule'] == rule and fnmatch.fnmatch(path, where) and name in ('', function or ''):
            found = check_exceptions.used(entry)
    return found
