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
LANGUAGE      The names of the language that no compiler shows as a macro.
ELSEWHERE     The older spellings, and the words of A2 in C++.
INSIDE        A header of the system can hold such a name for itself. The
              repair is the public function, and no builtin of the list.
of_processor  The compilers of 1 system give such a macro for a part of its
              processors, or only a flag for a feature gives it.
              Our own targets decide first. The words of `__has_` ask the
              compiler.
macros_stated A project can give a macro with a flag. Its settings show that.
asks_processor
              A macro of ours can have such a macro in its text, or stand in
              an #if of one. Then it asks the same.
bare_blocks   Code for 1 processor needs an #else, or the other targets get
              nothing. A block with only an #include needs none.
RESERVED      The names that a macro of ours never has. So the compiler gives
              such a macro, or a header that the code includes.
"""
import json
import re

from building.build_setup import ready
from building.c.intrinsic_names import intrinsics_in
from building.c.predefined_macros import all_macros
from building.c.system_names import macros_inside, names_inside
from building.project_parts import artifacts
from core.arguments import OF_BUILD, arguments
from core.file_classes import CODE, none_of, taken
from core.languages import language_named
from core.report import report
from core.settings import tools_table
from syntax.c.branches import chains_in, condition_names, macros_in
from syntax.c.c_source import Source, file_scope
from syntax.cxx.cxx_source import CxxSource, functions_of

READS = ((CODE,), ('c', 'cxx'))
NAMED = {'__asm__', '__builtin_align_up', '__builtin_align_down', '__builtin_convertvector', '__builtin_add_overflow',
         '__builtin_sub_overflow', '__builtin_mul_overflow', '__builtin_popcountg', '__builtin_clzg', '__builtin_ctzg'}
STOPS, REQUIRES = '__builtin_trap', re.compile(r'(?:\w+_)?require\Z')
LANGUAGE = {'__func__', '__FILE__', '__LINE__', '__DATE__', '__TIME__', '__VA_ARGS__', '__VA_OPT__'}
ELSEWHERE = {'c': {'__attribute__', '__declspec'},
             'cxx': {'__attribute__', '__declspec', '__typeof__', '__typeof', '__auto_type'}}
NAME, ATTRIBUTE = re.compile(r'(?<!\w)__\w+'), re.compile(r'\[\[.*?\]\]', re.S)
RESERVED = re.compile(r'__(?!has_)|_[A-Z]')
REFUSED = '%s:%d: A4 the extension %s is not in the list of A4, and no target has a macro with this name'
INSIDE = '%s:%d: A4 %s is a name inside of the library of the system: use its public function'
HEADER = re.compile(r'^\s*#\s*include\s*<([^>]+)>', re.M)
GIVEN = re.compile(r'"-D(\w+)')
BARE = '%s:%d: A5 this #if asks %s, which only some processors have: write an #else with the portable code'
UNKNOWN = ('%s:%d: A5 no compiler of a target gives the macro %s, and no header that the code includes has it: name it '
           'in the settings, or remove it')


def of_processor(name, macros):
    rows = [rows for rows in (macros.targets, macros.others) if any(name in names for names in rows.values())]
    systems = {}
    for triple, names in (rows[0] if rows else {}).items():
        systems.setdefault(triple.partition('-')[2], set()).add(name in names)
    return any(len(one) > 1 for one in systems.values()) or not rows and name in macros.featured


def asks_processor(name, macros, ours):
    left = [name]
    for one in left:
        left += sorted(ours.get(one, set()) - set(left))
    return any(of_processor(one, macros) for one in left)


def extensions(path, text, known):
    language = language_named(path)
    src = CxxSource(path, text) if language == 'cxx' else Source(path, text)
    functions, _ = functions_of(src) if language == 'cxx' else file_scope(src)
    stopping = [(one.open_at, one.close_at) for one in functions if REQUIRES.match(one.name)]
    words = ATTRIBUTE.sub(lambda match: re.sub(r'[^\n]', ' ', match.group()), src.words)
    return [(path, src.line_of(match.start()), match.group()) for match in NAME.finditer(words)
            if match.group() not in known | ELSEWHERE[language] and not match.group().startswith('__has_')
            and not (match.group() == STOPS and any(begin < match.start() < end for begin, end in stopping))]


def bare_blocks(path, text, macros, ours):
    bare = [(one.at, [name for name in sorted(one.names) if asks_processor(name, macros, ours)])
            for one in chains_in(path, text)]
    return [BARE % (path, at, ' and '.join(names)) for at, names in bare if names]


def macros_stated(config):
    lists = [one.get('defines', []) for one in artifacts(config)]
    return GIVEN.findall(json.dumps(config)) + [re.split('\\W', text)[0] for one in lists for text in one]


def main():
    args = arguments(*OF_BUILD)
    paths = taken(args.root, *READS)
    if not paths:
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    texts, tools = {path: (args.root / path).read_text(encoding='utf-8') for path in paths}, tools_table()
    macros, headers, ours = all_macros(tools, values), set(), {}
    known = NAMED.union(LANGUAGE, macros.known(), macros_stated(config))
    for path, text in texts.items():
        headers.update(HEADER.findall(text))
        for name, behind in macros_in(path, text).items():
            ours.setdefault(name, set()).update(behind)
    named = [one for path, text in texts.items() for one in extensions(path, text, known)]
    given = intrinsics_in(tools, values, {name for *_, name in named}, headers)
    named = [one for one in named if one[2] not in given]
    inside = names_inside(tools, values, {name for *_, name in named}, headers)
    asked = [(path, at, name) for path, text in texts.items() for at, name in condition_names(path, text)
             if RESERVED.match(name) and name not in known and name not in ours]
    held = macros_inside(tools, values, headers) if asked else set()
    return report([(INSIDE if one[2] in inside else REFUSED) % one for one in named]
                  + [fault for path, text in texts.items() for fault in bare_blocks(path, text, macros, ours)]
                  + [UNKNOWN % one for one in asked if one[2] not in held], len(paths))
