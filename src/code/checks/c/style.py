# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""style checks each file of C against src/guidelines/coding_style.md and
src/guidelines/coding_style_c.md. A fault names its rule.

It hides the text of each comment, string and character first, so no rule reads
it. It reads text and no syntax tree, so it needs no build. A part that needs
the types is left to a person, and the guide names each one.

file_faults  Gives the faults of 1 text. It needs no file, so a test calls it
             with a text that it makes.
OUTSIDE      A name that a header declares with extern. A source can define it
             with no static.
prototypes   Reads all headers first. G5 needs each name that a header
             declares, V4 the types of the callbacks and the public functions.
"""
import re

from checks.c import atomics_and_extensions
from checks.c.declarations import check_enums, check_hidden, check_outside, check_tags
from checks.c.directives import check_directives, check_guard, check_includes
from checks.c.function_bodies import check_function
from checks.c.line_layout import check_lines
from checks.c.macro_bodies import check_macros
from checks.c.older_spellings import check_older
from core.arguments import arguments
from core.file_classes import CODE, none_of, taken
from core.headers import header_of
from core.languages import HEADERS
from core.report import report
from core.settings import config_of
from instrumenting.counting_code import is_counting
from syntax.c.c_source import Source, TYPED_POINTER, file_scope

READS = ((CODE,), ('c',))
OUTSIDE = re.compile(r'\bextern\b[^;(]*?\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*(?:__asm__\s*\([^)]*\)\s*)?;')
PROTOTYPE = re.compile(r'\A\s*(?!typedef\b|static_assert\b)[^(={]*?\b([A-Za-z_]\w*)\s*\(')


def check_layout(src, functions):
    known = (src.text.startswith('/*') and 1) + (header_of(src.path, src.text) is not None)
    for start, end, _ in src.comments[known:]:
        near = [f.name for f in functions if src.line_of(f.start) - 1 <= end and start <= src.line_of(f.close_at)]
        src.say('F6', start, 'a comment that is not the legal notice or the header', near[0] if near else None)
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


def file_faults(path, text, declared, limits, types, public):
    src = Source(path, text, limits, types)
    src.public = public
    types.update(TYPED_POINTER.findall(src.code))
    functions, statements = file_scope(src)
    check_lines(src)
    check_file(src, functions)
    check_outside(src, statements, functions, declared)
    check_tags(src, statements)
    atomics_and_extensions.advanced_faults(src, functions, statements)
    check_older(src)
    check_macros(src)
    for f in functions:
        check_function(src, f)
    return src.found


def prototyped(src):
    for begun, end in file_scope(src)[1]:
        named = PROTOTYPE.search(re.sub(r'\[\[[^\]]*\]\]', '', src.code[begun:end]))
        if named:
            yield named.group(1)


def prototypes(root, paths):
    names, types, public = set(), set(), set()
    for path in paths:
        if path.endswith(HEADERS):
            src = Source(path, (root / path).read_text(encoding='utf-8'))
            names.update(re.findall(r'\b([A-Za-z_]\w*)\s*\(', src.code))
            types.update(TYPED_POINTER.findall(src.code))
            names.update(OUTSIDE.findall(src.code))
            if path.startswith('include/'):
                public.update(prototyped(src))
    return names, types, public


def main():
    root = arguments().root
    config = config_of(root)
    paths = taken(root, *READS)
    declared, types, public = prototypes(root, paths)
    found = []
    for path in paths:
        found += file_faults(path, (root / path).read_text(encoding='utf-8'), declared, config['style']['c'], types,
                             public)
    found = sorted((fault for fault in found if fault[2] != 'G4' or not is_counting(root, fault[0])),
                   key=lambda fault: fault[:4])
    report(['%s:%d: %s %s' % fault[:4] for fault in found], len(paths), absent=none_of(READS[1]))
