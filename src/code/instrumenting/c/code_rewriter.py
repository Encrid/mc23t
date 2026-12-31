# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""code_rewriter makes a changed copy of the code for a run that counts, fails or
measures calls.

copy_area  The folders of the tests that a layer changes go into the copy too.
           A file that another language wrote there stays.
AREA       A kind of wasm links this file, and names it at the top of the copy.
headed     A layer changes only a source. So a call that it must reach, and
           that stands in a header, is a fault.
Where      The place of a node of the tree. top is the start of the
           declaration outside of all types, and start is the one of the
           function. The first name is the owner, so a lambda belongs to its
           function. A pointer of the file belongs to its variable.
switched   Declares the wrappers after the last #include, so no header sees
           them. The name of the call then changes before each function.
told_apart     1 macro can make 2 functions, and no line stands between them.
GIVES_POINTER
           A function whose result is a pointer to a function, as signal. The
           text before its first ( is not the result.
POINTER    A library can load its calls at the start, and keeps each one in a
           variable. Such a variable counts as the function.
layered    A layer is its blocks, each with its place, and the text for the end
           of the file. A file can have the layers of 2 tools.
called_by  In a template of C++, a call names a function that nobody chose yet.
declaration
           The types of a function, and the namespace of C++ that it is in.
versions_of
           A name of C++ can have more than 1 declaration, as memchr in glibc.
           The second one has the key `<name> 1`. Each one gets a wrapper with
           its name, so the compiler chooses it as it chooses the function.
signed     Copies the types as the declaration spells them, so a typedef keeps
           its meaning on each target.
"""
import hashlib
import json
import re
import typing
from pathlib import Path

from core.folders import SOURCE
from core.own_writes import copied_file, copied_folder, text_written
from core.report import die
from core.settings import tools_table
from core.text_splitting import split_top
from instrumenting.branch_places import AREA_FILE
from syntax.c.syntax_tree import KEPT, TOPS, is_macro, project_path

RUNTIME = (SOURCE / 'instrumenting' / 'runtime' / 'c').as_posix()
SHARED = hashlib.sha256(b''.join(path.read_bytes() for path in (
    Path(__file__), SOURCE / 'core' / 'text_splitting.py'))).hexdigest()
OPENS = ('if', 'ifdef', 'ifndef')
DIRECTIVE = re.compile(rb'[ \t]*#[ \t]*(\w+)')
GIVES_POINTER = re.compile(r'[^(]*\(\s*\*')
POINTER = re.compile(r'(.+?)\(\s*\*\s*\)\s*\((.*)\)')
NULLABILITY = re.compile(r'\b_(?:Nonnull|Nullable_result|Nullable|Null_unspecified)\b'
                         r'|__attribute__\(\((?:cdecl|stdcall|fastcall|thiscall)\)\)')
ON_TOP = re.compile(r'(?:\s*\b(?:const|volatile|restrict|__restrict)\b)+$|^(?:const|volatile) (?!.*[*&])')
DECLARED = '[[maybe_unused]] static typeof(*%(n)s) %(p)s%(n)s;\n'
SAVED = '#pragma push_macro("%(n)s")\n#undef %(n)s\n'
NAMED = '#define %(n)s %(p)s%(n)s\n'
COUNTING = 'c23b_l_'
SPACES = ('NamespaceDecl',)
CLASSES = ('CXXRecordDecl', 'ClassTemplateSpecializationDecl', 'ClassTemplatePartialSpecializationDecl')
OUTSIDE = (*SPACES, *CLASSES, 'TranslationUnitDecl', 'LinkageSpecDecl', 'ClassTemplateDecl')
OWNERS = ('FunctionDecl', 'CXXMethodDecl', 'CXXConstructorDecl', 'CXXDestructorDecl', 'CXXConversionDecl',
          'VarDecl', 'FieldDecl')
WRITER = r'''#ifndef __wasm__
#pragma clang diagnostic ignored "-Wshadow"
#include "%(runtime)s/counts.h"
[[gnu::constructor]] static void %(p)sbegin(void)
{
    char %(p)sname[] = "began %(name)s";
    const char *%(p)sinto = getenv("C23_LEAKS");

    if (%(p)sinto)
        c23_counts_put_line(%(p)sinto, %(p)sname, sizeof(%(p)sname) - 1);
}

[[gnu::destructor]] static void %(p)swrite(void)
{
    char %(p)sline[C23_COUNTS_ROOM(%(length)du, %(slots)du)];

    c23_counts_write(%(p)sline, "%(name)s", %(p)s%(kept)s, %(slots)du);
}
#endif
'''
AREA = '''#include "%s/%s"
[[gnu::section("c23b"), gnu::used]] static const unsigned c23b_no_branches[1] = {};
[[gnu::section("c23l"), gnu::used]] static const long long c23b_no_counts[1] = {};
''' % (RUNTIME, tools_table()['counting_code']['files'][0])


def mark_of(names, callbacks=(), own=''):
    return hashlib.sha256(json.dumps([SHARED, own, sorted(names), sorted(callbacks)]).encode()).hexdigest()[:16]


def headed(root, files, counted):
    hits = {(where, placing((root / where).read_bytes(), at)[0], name) for (path, *_, spots), _ in files
            for where, at, name in spots if name in counted or path.startswith('src/')}
    if hits:
        die('a wrapper stands only in a source, and these headers call what it must count or refuse:\n%s'
            % '\n'.join('%s:%d: %s' % hit for hit in sorted(hits)))


def united(root, files, counted=()):
    headed(root, files, counted)
    hits = {}
    for (path, used, declared, ends, places, _), parts in files:
        _, was, known, at, more, _ = hits.get(path, (path, [], {}, {}, [], parts))
        hits[path] = path, sorted(set(was) | set(used)), {**declared, **known}, {**ends, **at}, \
            sorted(set(more) | set(map(tuple, places))), parts
    for path, _, _, _, places, _ in hits.values():
        told_apart(path, (root / path).read_bytes(), places)
    return [(one[:5], one[5]) for one in hits.values()]


def told_apart(path, text, places):
    owners = {}
    for name, owner, start, _ in places:
        if owners.setdefault((name, start), owner) != owner:
            die('%s:%d: 1 declaration or macro makes %s and %s, and both use %s, so no wrapper can tell them apart'
                % (path, placing(text, start)[0], owners[name, start], owner, name))


def numbered(places):
    return {key: number for number, key in enumerate(sorted({(name, owner) for name, owner, _, _ in places}))}


def prefix_of(prefix, number):
    return '%s%d_' % (prefix, number)


def wrappers_declared(text, places, rows, prefix):
    at = min([included(text), *(top for _, _, _, top in places)])
    return [(at, ''.join(DECLARED % {'n': name, 'p': prefix_of(prefix, number)}
                         for (name, _), number in rows.items()))]


def switched(text, places, rows, prefix, counted):
    (at, block), = wrappers_declared(text, places, rows, prefix)
    names = sorted({name for name, _ in rows})
    return [(at, block + ''.join(SAVED % {'n': name} for name in names)),
            *((start, '#undef %s\n' % name + NAMED % {
                'n': name, 'p': prefix_of(COUNTING if name in counted else prefix, rows[name, owner])})
              for name, owner, start, _ in places)]


def copy_area(root, where, more=()):
    text_written(where / AREA_FILE, AREA)
    for folder in sorted({Path(path).parent.as_posix() for path in more if not path.startswith(TOPS)}):
        copied_folder(root / folder, where / folder, dirs_exist_ok=True, copy_function=copied_once)


def copied_once(source, target):
    if not Path(target).is_file():
        copied_file(source, target, 'times')


def plain(kind):
    return kind.get('desugaredQualType', kind.get('qualType', ''))


def spelled(text):
    return ' '.join(NULLABILITY.sub('', text).split())


def declaration(node, typedefs, space=''):
    whole = plain(node.get('type', {}))
    returned = whole.split('(', 1)[0].strip() + (' (*)' if GIVES_POINTER.match(whole) else '')
    parameters = [one.get('type', {}) for one in node.get('inner', [])
                  if isinstance(one, dict) and one.get('kind') == 'ParmVarDecl']
    return (typedefs.get(returned, returned), [plain(one) for one in parameters], '...' in whole,
            [spelled(one.get('qualType', '')) for one in parameters], space)


def pointed(node):
    match = POINTER.fullmatch(spelled(plain(node.get('type', {}))))
    if not match:
        return None
    parameters = [part.strip() for part in split_top(match.group(2), ',') if part.strip() not in ('', 'void')]
    return (match.group(1).strip(), parameters, '...' in parameters, parameters, '')


def called_by(node, declared):
    if node.get('kind') == 'UnresolvedLookupExpr':
        return node.get('name')
    named = node.get('referencedDecl', {}) if node.get('kind') == 'DeclRefExpr' else {}
    if named.get('kind') == 'FunctionDecl' or (named.get('kind') == 'VarDecl' and named.get('name') in declared):
        return named.get('name')
    return None


def types_of(declared, typedefs):
    names = []
    for name in declared[1]:
        while name in typedefs and typedefs[name] != name:
            name = typedefs[name]
        names.append(ON_TOP.sub('', name))
    return names


def versions_of(name, declared):
    names = name, *('%s %d' % (name, at) for at in range(1, len(declared)))
    return [declared[one] for one in names if one in declared]


class Where(typing.NamedTuple):
    space: str = ''
    inside: str = ''
    start: int | None = None
    top: int | None = None
    owner: str | None = None


class Uses:
    def __init__(self, root, path, names):
        self.root, self.path, self.names = root, path, names
        self.used, self.defined, self.places, self.spots = set(), set(), set(), set()
        self.declared, self.ends, self.typedefs, self.spaces, self.classes = {}, {}, {}, {}, {}

    def called(self, name, begin, where):
        path = project_path(begin, self.root, None)
        if path == self.path:
            self.used.add(name)
            self.places.update([(name, where.owner, where.start, where.top)] if where.owner else ())
        elif project_path(begin, self.root, KEPT):
            self.spots.add((path, expanded_at(begin), name))

    def declares(self, node, space):
        name, home = node['name'], self.spaces.get(node.get('parentDeclContextId'), space)
        if self.declared.setdefault(name, declaration(node, self.typedefs, home))[-1] != home:
            die('%s: 2 functions have the name %s, and a call is counted and refused by its name' % (self.path, name))
        told = declaration(node, self.typedefs, home)
        known = versions_of(name, self.declared)
        if all(types_of(one, self.typedefs) != types_of(told, self.typedefs) for one in known):
            self.declared['%s %d' % (name, len(known))] = told
        body = any(isinstance(one, dict) and one.get('kind') == 'CompoundStmt' for one in node.get('inner', []))
        if body and project_path(node.get('loc', {}), self.root, None) == self.path:
            self.defined.add(name)
            end = node.get('range', {}).get('end', {})
            self.ends[name] = (end['expansionLoc'] if is_macro(end) else end).get('offset', 0)

    def entered(self, node, where):
        kind, name, begin = node.get('kind'), node.get('name'), node.get('range', {}).get('begin', {})
        if where.start is None:
            where = where._replace(start=expanded_at(begin), top=expanded_at(begin) if where.top is None else where.top)
        if kind in SPACES:
            space = '%s::%s' % (where.space, name) if where.space else name or ''
            self.spaces[node.get('id')] = space
            where = where._replace(space=space)
        elif kind in CLASSES:
            inside = '%s::%s' % (where.inside, name) if where.inside else name or ''
            self.classes[node.get('id')] = inside
            where = where._replace(inside=inside)
        elif name and not where.owner and kind in OWNERS:
            inside = self.classes.get(node.get('parentDeclContextId'), where.inside)
            return where._replace(owner=('%s::%s' % (inside, name) if inside else name).replace(' ', '_'))
        return where._replace(start=None, top=where.top if kind in CLASSES else None) \
            if kind in OUTSIDE and not where.owner else where

    def walk(self, top):
        waiting = [(top, Where())]
        while waiting:
            node, where = waiting.pop()
            where = self.entered(node, where)
            self.read(node, where)
            waiting += [(one, where) for one in reversed(node.get('inner', [])) if isinstance(one, dict) and one]

    def read(self, node, where):
        kind, name = node.get('kind'), node.get('name')
        if called_by(node, self.declared) in self.names:
            self.called(called_by(node, self.declared), node.get('range', {}).get('begin', {}), where)
        elif kind == 'TypedefDecl' and name not in self.typedefs:
            self.typedefs[name] = plain(node.get('type', {}))
        elif kind == 'VarDecl' and name in self.names and name not in self.declared and pointed(node):
            self.declared[name] = pointed(node)
        elif kind == 'FunctionDecl' and name in self.names and not node.get('isImplicit'):
            self.declares(node, where.space)


def expanded_at(begin):
    return begin.get('expansionLoc', begin).get('offset', 0)


def found(root, path, top, names, callbacks=()):
    uses = Uses(root, path, names)
    uses.walk(top)
    named = uses.used - (uses.defined - set(callbacks))
    return path, sorted(named), uses.declared, {name: uses.ends[name] for name in named & uses.defined}, \
        sorted(one for one in uses.places if one[0] in named - uses.defined), sorted(uses.spots)


def directive(line):
    match = DIRECTIVE.match(line)
    if match:
        return match.group(1).decode('ascii', 'replace')
    return '' if not line.strip() else None


def included(text):
    lines = text.split(b'\n')
    marks = [directive(line) for line in lines]
    end = max((n for n, mark in enumerate(marks) if mark == 'include'), default=-1)
    closes, opened = {}, []
    for n, mark in enumerate(marks):
        if mark in OPENS:
            opened.append(n)
        elif mark == 'endif':
            closes[opened.pop()] = n
    for start in sorted((start for start, close in closes.items() if start < end < close), reverse=True):
        if None in marks[start:closes[start]]:
            break
        end = closes[start]
    return sum(len(line) + 1 for line in lines[:end + 1])


def signed(name, declared, prefix, several=False):
    _, _, variadic, parameters, _ = declared
    if variadic:
        die('%s takes a list of arguments of no fixed length' % name)
    arguments = ', '.join('typeof(%s) a%d' % (one, n) for n, one in enumerate(parameters)) or 'void'
    call = '(%s)(%s)' % (name, ', '.join('a%d' % n for n in range(len(parameters))))
    asked = '(%s)' if several else '((typeof(*%s) *)nullptr)'
    result = '%s(%s)' % (asked % name, ', '.join('(%s){}' % one for one in parameters))
    return 'static typeof(%s) %s%s(%s)\n{\n' % (result, prefix, name, arguments), call


def each_signed(name, declared, prefix):
    known = versions_of(name, declared)
    return [signed(name, one, prefix, len(known) > 1) for one in known]


def placing(text, at):
    return text.count(b'\n', 0, at) + 1, at - (text.rfind(b'\n', 0, at) + 1) + 1


def blocks_of(text, layer):
    joined = {}
    for at, block in layer[0]:
        joined[at] = joined.get(at, '') + block
    return [(at, '\n' * (text[max(0, at - 1):at] not in (b'', b'\n')) + block + '#line %d\n' % placing(text, at)[0])
            for at, block in sorted(joined.items())]


def layered(text, layer):
    out, last = b'', 0
    for at, block in blocks_of(text, layer):
        out += text[last:at] + block.encode()
        last = at
    return out + text[last:] + b'\n' + layer[1].encode()


def writer(values):
    return WRITER % dict(values, runtime=RUNTIME)
