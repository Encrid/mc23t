# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""project_facts holds what all files of C++ of a project declare. A check of 1
file needs it, since a source uses the types of the headers.

types      Each structure and each enumeration, with no namespace.
structs    The structures. A use of one names its fields.
macros     The macros of the project. Each other macro is of others.
functions  The functions of the project.
qualified  For each function in a namespace: the namespaces that declare it.
generics   The types, the functions and the variables that are templates.
signature  The types of the parameters. 2 of them for 1 name are an overload.
demanded   The classes that a library demands.
"""
import re

from checks.c.style import prototyped
from core.text_splitting import split_top
from syntax.c.c_source import closing, without_inner
from syntax.cxx.cxx_source import functions_of

ENUM = re.compile(r'\benum\s+(?:class\s+)?(\w+)')
DEFINED = re.compile(r'\s*#\s*define\s+(\w+)')
DECLARED = re.compile(r'([A-Za-z_]\w*)\s*(\()')
SECOND = re.compile(r'\btypedef\s+(struct|union|enum)\b[^;{}]*(?:(\{)|\b(\w+)\s*;)')
NAMED = re.compile(r'\s*(?:(?:struct|union)\s+(\w+)|[^;{}()=]*?\b(\w+)\s*(?:[;=({]|\[))')


def named_template(src, one):
    text = src.names[one.end:]
    text = re.sub(r'\[\[[^\]]*\]\]', lambda m: ' ' * len(m.group()), text[:text.find('{') + 1 or len(text)])
    found = NAMED.match(text)
    return (found.group(1) or found.group(2), one.end + found.end()) if found else (None, one.end)


def second_names(src):
    for m in SECOND.finditer(src.names):
        after = re.match(r'\s*(\w+)\s*;', src.names[closing(src.names, m.start(2)) + 1:]) if m.group(2) else None
        name = m.group(3) or after and after.group(1)
        if name:
            yield m.group(1), name


def signature(params):
    found = []
    for piece in split_top(params, ','):
        words = re.sub(r'\[\[[^\]]*\]\]|=.*|\b(?:struct|union|enum)\b', '', without_inner(piece), flags=re.S).strip()
        inner = re.search(r'\(\s*\*\s*(?:const\s+)?(\w+)\s*\)', words)
        name = inner or re.search(r'(?<=[\s*&])(\w+)\s*(?:\[[^\]]*\]\s*)*\Z', words)
        short = words[:name.start(1)] + words[name.end(1):] if name else words
        found.append(re.sub(r'\s+', '', re.sub(r'\bconst\b(?=\s*\Z)', '', short)))
    return ','.join(found)


def given_in(src, f):
    opened = src.names.find('(', f.name_at)
    return src.names[opened + 1:closing(src.names, opened)]


class Facts:
    def __init__(self):
        self.types, self.structs, self.macros, self.functions = set(), set(), set(), set()
        self.qualified, self.generics, self.concepts, self.demanded = {}, set(), set(), set()
        self.declared, self.function_types, self.public = set(), set(), set()
        self.signatures, self.places = {}, {}

    def add_file(self, src):
        self.types |= {one.name for one in src.records} | set(ENUM.findall(src.names))
        self.structs |= {one.name for one in src.records if one.word != 'union'}
        seconds = list(second_names(src))
        self.types |= {name for _, name in seconds}
        self.structs |= {name for word, name in seconds if word == 'struct'}
        self.concepts |= {name for name, _, _ in src.concepts}
        self.macros |= {m.group(1) for line in src.directives.values() for m in [DEFINED.match(line)] if m}
        src.generics = {named_template(src, one)[0] for one in src.templates} - self.concepts - {None}
        self.generics |= set() if src.is_source else src.generics
        self.add_functions(src)
        if src.path.startswith('include/'):
            self.public.update(prototyped(src))

    def add_functions(self, src):
        functions, statements = functions_of(src)
        found = [(f.name, f.name_at, given_in(src, f), f.start, f.space) for f in functions if not f.macro]
        for begun, end in statements:
            text = re.sub(r'\[\[[^\]]*\]\]', lambda m: ' ' * len(m.group()), src.code[begun:end])
            m = DECLARED.search(text)
            if m and not re.match(r'\s*(?:typedef|static_assert|using)\b', text) and '=' not in text[:m.start()] \
                    and re.search(r'\w[\s*]+\Z', text[:m.start()]):
                params = src.names[begun + m.end():begun + closing(text, m.start(2))]
                found.append((m.group(1), begun + m.start(), params,
                              begun, ''))
        self.places[src.path] = [(name, at, params) for name, at, params, *_ in found]
        for name, at, params, begun, before in found:
            spaces = [space for space, _, open_at, end in src.spaces if open_at < at < end] + [before] * bool(before)
            static = bool(re.search(r'\bstatic\b', src.names[begun:at]))
            self.functions.add(name)
            if any(spaces):
                self.qualified.setdefault(name, set()).add('::'.join(filter(None, spaces)))
            self.signatures.setdefault((src.path if static else '', '::'.join(spaces), name), {}).setdefault(
                signature(params), []).append((src.path, src.line_of(at)))


def overloads(facts):
    for (_, space, name), found in sorted(facts.signatures.items()):
        if len(found) > 1:
            for path, line in [places[0] for places in found.values()][1:]:
                whole = '::'.join(filter(None, (space, name)))
                yield path, line, 'F2', "a second function '%s' with other arguments" % whole, name
