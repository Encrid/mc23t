# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import fnmatch
import re

from checks.c import advanced
from checks.c.bodies import check_function
from checks.c.declarations import check_enums, check_hidden, check_outside
from checks.c.directives import check_directives, check_guard, check_includes
from checks.c.limits import FUNCTION_TYPES, LIMITS
from checks.c.lines import check_lines
from core import exceptions
from core.arguments import arguments
from core.files import header
from core.report import report
from core.settings import config_of
from syntax.c.source import TYPED_POINTER, Source, c_files, file_scope

HEADER = re.compile(r'/\*\n' + header('**') + r'\*/\n')
RULES = ('O1', 'O2', 'O3', 'O4', 'G1', 'G2', 'G3', 'G4', 'G5', 'F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8', 'L1',
         'L2', 'L3', 'L4', 'L5', 'L6', 'V1', 'V2', 'V3', 'V4', 'V5', 'C1', 'C2', 'C3', 'C5', 'A1', 'A2', 'A3', 'A4',
         'A5', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6')
ELSEWHERE = ('C4', 'A6', 'P2', 'P3', 'P4', 'P5', 'P6', 'P7', 'P8')
CHECKED = re.compile(r'[a-z]+(?:-[A-Za-z0-9_.]+)+\Z')


def check_layout(src, functions):
    notice = HEADER.match(src.text)
    if not notice:
        src.say('G1', 1, 'the file does not start with the legal notice')
    for start, end, _ in src.comments[1 if notice else 0:]:
        near = [f.name for f in functions if src.line_of(f.start) - 1 <= end and start <= src.line_of(f.close_at)]
        src.say('F6', start, 'a comment that is not the legal notice', near[0] if near else None)
    if len(functions) > LIMITS['functions']:
        src.say('O3', src.line_of(functions[LIMITS['functions']].start),
                'the file has %d functions, and %d is the most' % (len(functions), LIMITS['functions']))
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


def file_faults(path, text, declared):
    src = Source(path, text)
    FUNCTION_TYPES.update(TYPED_POINTER.findall(src.code))
    functions, statements = file_scope(src)
    check_lines(src)
    check_file(src, functions)
    check_outside(src, statements, functions, declared)
    advanced.advanced_faults(src, functions, statements)
    for f in functions:
        check_function(src, f)
    return src.found


def prototypes(root, paths):
    names = set()
    for path in paths:
        if path.endswith('.h'):
            src = Source(path, (root / path).read_text(encoding='utf-8'))
            names.update(re.findall(r'\b([A-Za-z_]\w*)\s*\(', src.code))
            FUNCTION_TYPES.update(TYPED_POINTER.findall(src.code))
            names.update(re.findall(r'\bextern\b[^;(]*?\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*;', src.code))
    return names


def main():
    root = arguments().root
    config = config_of(root)
    LIMITS.update(config['style'])
    paths = c_files(root)
    declared = prototypes(root, paths)
    listed, faults = exceptions.listed(style_exceptions(exceptions.entries_of(config, 'style', root)), 'style', RULES)
    found = []
    for path in paths:
        found += file_faults(path, (root / path).read_text(encoding='utf-8'), declared)
    found.sort(key=lambda fault: fault[:4])
    kept = ['%s:%d: %s %s' % (path, line, rule, what) for path, line, rule, what, function in found
            if not excused(listed, rule, path, function)]
    report(kept + faults + exceptions.stale(listed), len(paths))


def style_exceptions(entries):
    return [entry for entry in entries
            if entry.get('rule') not in ELSEWHERE and not CHECKED.match(str(entry.get('rule')))]


def excused(listed, rule, path, function):
    found = False
    for entry in listed:
        where, _, name = entry['path'].partition(':')
        if entry['rule'] == rule and fnmatch.fnmatch(path, where) and name in ('', function or ''):
            found = exceptions.used(entry)
    return found
