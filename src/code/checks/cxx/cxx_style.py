# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""cxx_style checks the text of each file of C++: src/guidelines/coding_style.md
and src/guidelines/coding_style_cxx.md. A fault names its rule.

It needs no build. cxx_constructs reads the syntax trees. The checks of C read
the lines, the statements and the names, with the limits of C.

read_all       Reads all files first, since a file uses the names of others.
               The headers of C give names too. The checks of C judge them.
file_faults_of  Gives the faults of 1 file.
OWN            The rows of the older spellings that C++ has in another form.
BodyWalk       A function in a type starts 1 level deeper.
check_shared   A header that C and C++ both read holds no body of a function.
"""
import re

from checks.c.atomics_and_extensions import advanced_faults
from checks.c.declarations import check_outside
from checks.c.function_bodies import Walk, block_of, check_body, check_function
from checks.c.line_layout import check_lines
from checks.c.macro_bodies import check_macros
from checks.c.older_spellings import check_older
from checks.c.style import check_file, prototypes
from checks.cxx.adapter_classes import check_classes, is_demanded
from checks.cxx.declared_types import check_declared
from checks.cxx.project_facts import Facts, overloads
from checks.cxx.refused_words import check_words
from checks.cxx.uses_in_code import check_uses
from core.arguments import arguments
from core.c.includes import includers
from core.file_classes import CODE, none_of, taken
from core.languages import HEADERS, language_named
from core.report import report
from core.settings import config_of
from syntax.c.c_source import Function, Source, file_scope
from syntax.cxx.cxx_source import CxxSource, functions_of

READS = ((CODE,), ('cxx',))
OWN = ('N10', 'N11')


class BodyWalk(Walk):
    def __init__(self, src, f, level):
        super().__init__(src, f)
        self.blocks = [block_of(level + 1, level, 0, False, False)]


def headers_of_c(root):
    return [path for path in taken(root, (CODE,), ('c',)) if path.endswith(HEADERS)]


def read_all(root, paths, limits, of_c=()):
    facts, found = Facts(), []
    for path in of_c:
        facts.add_file(CxxSource(path, (root / path).read_text(encoding='utf-8')))
    for path in paths:
        found.append(CxxSource(path, (root / path).read_text(encoding='utf-8'), limits, facts.function_types))
        facts.add_file(found[-1])
    for src in found:
        facts.demanded.update(one.name for one in src.records if is_demanded(src, one, facts))
    return facts, found


def check_held_bodies(src):
    for name, begun, open_at, end, level in src.bodies:
        held = Function(name, begun, '', open_at, end, src.names[begun:open_at], False)
        check_body(src, held, BodyWalk(src, held, level))


def check_spaces(src):
    for m in re.finditer(r'\b(?:template|requires)[(<]', src.names):
        src.say('L3', src.line_of(m.start()), 'no space after a keyword')
    for m in re.finditer(r'(?<=\w)< +(?=[\w:])|(?<=[\w*]) +>(?=[(>\s])(?=\(|>)', src.names):
        src.say('L3', src.line_of(m.start()), 'a space beside the arguments of a template')
    for m in re.finditer(r'\w\s+::|::\s', src.names):
        if not re.search(r'\b(?:return|case)\Z', src.names[max(m.start() - 7, 0):m.start() + 1]):
            src.say('L3', src.line_of(m.start()), 'a space at ::')
    for m in re.finditer(r'\bfor\s*\([^();]*?(\S?)(?<!:):(?!:)(\S?)', src.names):
        if m.group(1) or m.group(2):
            src.say('L3', src.line_of(m.start()), "no space on both sides of ':'")


def file_faults_of(src, facts):
    src.demanded, src.bodies, src.public = [], [], facts.public
    src.bases = facts.demanded
    classes = check_classes(src, facts)
    check_words(src)
    check_held_bodies(src)
    src.without(classes, src.bodies)
    src.functions, statements = functions_of(src)
    src.declarations = facts.places[src.path]
    check_lines(src)
    check_file(src, src.functions)
    check_outside(src, statements, src.functions, facts.declared)
    advanced_faults(src, src.functions, statements)
    check_older(src, OWN)
    check_macros(src)
    check_spaces(src)
    check_declared(src, facts, classes)
    check_uses(src, facts)
    for f in src.functions:
        check_function(src, f)
    return src.found


def check_shared(root):
    both = taken(root, (CODE,), ('c', 'cxx'))
    found = []
    for path, sources in includers(root, both, HEADERS).items():
        if path.endswith('.h') and {language_named(one) for one in sources} == {'c', 'cxx'}:
            src = Source(path, (root / path).read_text(encoding='utf-8'))
            found += [(path, src.line_of(f.start), 'H5', "'%s' has a body in a header of C and C++" % f.name, f.name)
                      for f in file_scope(src)[0]]
    return found


def main():
    root = arguments().root
    paths = taken(root, *READS)
    facts, sources = read_all(root, paths, config_of(root)['style']['c'], headers_of_c(root) if paths else ())
    declared, types, public = prototypes(root, taken(root, (CODE,), ('c', 'cxx')) if paths else [])
    facts.declared, facts.public = declared, facts.public | public
    facts.function_types.update(types)
    found = [fault for src in sources for fault in file_faults_of(src, facts)]
    judged = set(paths)
    found += [fault for fault in overloads(facts) if fault[0] in judged]
    found += check_shared(root) if paths else []
    report(['%s:%d: %s %s' % fault[:4] for fault in sorted(set(fault[:4] for fault in found))], len(paths),
           absent=none_of(READS[1]))
