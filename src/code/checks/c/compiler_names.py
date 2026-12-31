# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""compiler_names checks A4 and A5 with the names that the compilers of all
targets know.

A name with 2 underscores at its start belongs to the compiler, or to a library
below ours. So it is an extension, if it is no macro of the language or of a
target. A list of the refused ones would always lack the next one.

NAMED         The names that A4 allows, and the 1 that only require can use,
              since only it stops the process on purpose.
INTRINSICS    The types and the functions of A5 with such a name.
LANGUAGE      The names of the language that no compiler shows as a macro.
ELSEWHERE     The older spellings, and the words of A2 in C++.
INSIDE        A header of the system can hold such a name for itself. The
              repair is the public function, and no builtin of the list.
of_processor  The compilers of 1 system give such a macro for a part of its
              processors, or only a flag for a feature gives it.
              Our own targets decide first. The words of `__has_` ask the
              compiler.
macros_stated A project can give a macro with a flag. Its settings show that.
bare_blocks   Code for 1 processor needs an #else, or the other targets get
              nothing. A block with only an #include needs none.
"""
import json
import re

from building.build_setup import ready
from building.c.predefined_macros import all_macros
from building.c.system_names import names_inside
from building.project_parts import artifacts
from core.arguments import arguments
from core.file_classes import CODE, none_of, taken
from core.languages import language_named
from core.report import report
from core.settings import tools_table
from syntax.c.branches import chains_in
from syntax.c.c_source import Source, file_scope
from syntax.cxx.cxx_source import CxxSource, functions_of

READS = ((CODE,), ('c', 'cxx'))
NAMED = {'__asm__', '__builtin_align_up', '__builtin_align_down', '__builtin_convertvector', '__builtin_add_overflow',
         '__builtin_sub_overflow', '__builtin_mul_overflow', '__builtin_popcountg', '__builtin_clzg', '__builtin_ctzg'}
STOPS, REQUIRES = '__builtin_trap', re.compile(r'(?:\w+_)?require\Z')
INTRINSICS = re.compile(r'__m\d+[a-z]*|__mmask\d+|__rdtscp?|__cpuid(?:_count|ex)?|__get_cpuid\w*|__crc32c?[bhwd]|'
                        r'__(?:dmb|dsb|isb|yield|wfe|sev)|__has_\w+')
LANGUAGE = {'__func__', '__FILE__', '__LINE__', '__DATE__', '__TIME__', '__VA_ARGS__', '__VA_OPT__'}
ELSEWHERE = {'c': {'__attribute__', '__declspec'},
             'cxx': {'__attribute__', '__declspec', '__typeof__', '__typeof', '__auto_type'}}
NAME, ATTRIBUTE = re.compile(r'(?<!\w)__\w+'), re.compile(r'\[\[.*?\]\]', re.S)
RESERVED = re.compile(r'__(?!has_)|_M_')
REFUSED = '%s:%d: A4 the extension %s is not in the list of A4, and no target has a macro with this name'
INSIDE = '%s:%d: A4 %s is a name inside of the library of the system: use its public function'
HEADER = re.compile(r'^\s*#\s*include\s*<([^>]+)>', re.M)
GIVEN = re.compile(r'"-D(\w+)')
BARE = '%s:%d: A5 this #if asks %s, which only some processors have: write an #else with the portable code'
UNKNOWN = '%s:%d: A5 no compiler of a target gives the macro %s: name it in the settings, or remove it'


def of_processor(name, macros):
    rows = [rows for rows in (macros.targets, macros.others) if any(name in names for names in rows.values())]
    systems = {}
    for triple, names in (rows[0] if rows else {}).items():
        systems.setdefault(triple.partition('-')[2], set()).add(name in names)
    return any(len(one) > 1 for one in systems.values()) or not rows and name in macros.featured


def is_unknown(name, known):
    return bool(RESERVED.match(name)) and name not in known


def extensions(path, text, known):
    language = language_named(path)
    src = CxxSource(path, text) if language == 'cxx' else Source(path, text)
    functions, _ = functions_of(src) if language == 'cxx' else file_scope(src)
    stopping = [(one.open_at, one.close_at) for one in functions if REQUIRES.match(one.name)]
    words = ATTRIBUTE.sub(lambda match: re.sub(r'[^\n]', ' ', match.group()), src.words)
    return [(path, src.line_of(match.start()), match.group()) for match in NAME.finditer(words)
            if match.group() not in known | ELSEWHERE[language] and not INTRINSICS.fullmatch(match.group())
            and not (match.group() == STOPS and any(begin < match.start() < end for begin, end in stopping))]


def bare_blocks(path, text, macros, known):
    ours = set(re.findall(r'^[ \t]*#[ \t]*define[ \t]+(\w+)', text, re.M))
    chains = [(one.at, sorted(one.names - ours)) for one in chains_in(path, text)]
    bare = [(at, [name for name in names if of_processor(name, macros)]) for at, names in chains]
    return [BARE % (path, at, ' and '.join(names)) for at, names in bare if names] + [
        UNKNOWN % (path, at, name) for at, names in chains for name in names if is_unknown(name, known)]


def macros_stated(config):
    lists = [one.get('defines', []) for one in artifacts(config)]
    return GIVEN.findall(json.dumps(config)) + [re.split('\\W', text)[0] for one in lists for text in one]


def main():
    args = arguments()
    paths = taken(args.root, *READS)
    if not paths:
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    macros, bare, named, headers = all_macros(tools_table(), values), [], [], set()
    known = NAMED.union(LANGUAGE, macros.known(), macros_stated(config))
    for path in paths:
        text = (args.root / path).read_text(encoding='utf-8')
        named += extensions(path, text, known)
        bare += bare_blocks(path, text, macros, known)
        headers.update(HEADER.findall(text))
    inside = names_inside(tools_table(), values, {name for _, _, name in named}, headers)
    return report([(INSIDE if one[2] in inside else REFUSED) % one for one in named] + bare, len(paths))
