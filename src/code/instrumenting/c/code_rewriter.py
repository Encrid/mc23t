# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""code_rewriter makes a changed copy of the code for a run that counts, fails or
measures calls.

copy_area  The folders of the tests that a layer changes go into the copy too.
           A file that another language wrote there stays.
headed     A layer changes only a source. So a call that it must reach, and
           that stands in a header, is a fault.
placing    Gives a function a new name after the last #include, so no header
           sees it.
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
signed     Copies the types as the declaration spells them, so a typedef keeps
           its meaning on each target.
"""
import hashlib
import json
import re
import shutil
from pathlib import Path

from core.folders import SOURCE
from core.report import die
from core.text_splitting import split_top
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
RENAME = '''[[maybe_unused]] static typeof(*%(n)s) %(p)s%(n)s;
#pragma push_macro("%(n)s")
#undef %(n)s
#define %(n)s %(p)s%(n)s
'''
WRITER = r'''#ifndef __wasm__
#include "%(runtime)s/counts.h"
[[gnu::destructor]] static void %(p)swrite(void)
{
    static char %(p)sline[C23_COUNTS_ROOM(%(length)du, %(slots)du)];
    int64_t %(p)scounts[%(slots)d];

    for (unsigned %(p)si = 0; %(p)si < %(slots)du; %(p)si++)
        %(p)scounts[%(p)si] = %(p)s%(kept)s[%(p)si];
    (void)c23_counts_keep(%(p)sline, "%(name)s", %(p)scounts, %(slots)du);
}
#endif
'''
AREA = r"""[[gnu::weak]] extern unsigned char __start_c23b[];
[[gnu::weak]] extern unsigned char __stop_c23b[];
[[gnu::weak]] extern unsigned char __start_c23l[];
[[gnu::weak]] extern unsigned char __stop_c23l[];
char c23b_plan[256];
struct {
    unsigned version;
    unsigned char *branches;
    unsigned char *branches_end;
    unsigned char *counts;
    unsigned char *counts_end;
    char *plan;
    unsigned room;
} c23b_branches = { 1u, __start_c23b, __stop_c23b, __start_c23l, __stop_c23l, c23b_plan, sizeof(c23b_plan) };
"""


def mark_of(names, callbacks=(), own=''):
    return hashlib.sha256(json.dumps([SHARED, own, sorted(names), sorted(callbacks)]).encode()).hexdigest()[:16]


def headed(root, files, counted):
    hits = {(where, placing((root / where).read_bytes(), at)[0], name) for (path, _, _, _, spots), _ in files
            for where, at, name in spots if name in counted or path.startswith('src/')}
    if hits:
        die('a wrapper stands only in a source, and these headers call what it must count or refuse:\n%s'
            % '\n'.join('%s:%d: %s' % hit for hit in sorted(hits)))


def united(root, files, counted=()):
    headed(root, files, counted)
    hits = {}
    for (path, used, declared, ends, _), parts in files:
        _, was, known, at, _ = hits.get(path, (path, [], {}, {}, parts))
        hits[path] = path, sorted(set(was) | set(used)), {**declared, **known}, {**ends, **at}, parts
    return [(one[:4], one[4]) for one in hits.values()]


def copy_area(root, where, more=()):
    (where / 'c23b_area.c').write_text(AREA, encoding='utf-8')
    for folder in sorted({Path(path).parent.as_posix() for path in more if not path.startswith(TOPS)}):
        shutil.copytree(root / folder, where / folder, dirs_exist_ok=True, copy_function=copied_once)


def copied_once(source, target):
    return target if Path(target).is_file() else shutil.copy2(source, target)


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


def found(root, path, top, names, callbacks=()):
    used, defined, declared, ends, typedefs, spots, spaces = set(), set(), {}, {}, {}, set(), {}

    def called(name, begin):
        where = project_path(begin, root, None)
        if where == path:
            used.add(name)
        elif project_path(begin, root, KEPT):
            spots.add((where, begin.get('expansionLoc', begin).get('offset', 0), name))

    def walk(node, space=''):
        kind, name = node.get('kind'), node.get('name')
        if called_by(node, declared) in names:
            called(called_by(node, declared), node.get('range', {}).get('begin', {}))
        elif kind == 'TypedefDecl':
            typedefs.setdefault(name, plain(node.get('type', {})))
        elif kind == 'VarDecl' and name in names and pointed(node):
            declared.setdefault(name, pointed(node))
        elif kind == 'FunctionDecl' and name in names and not node.get('isImplicit'):
            home = spaces.get(node.get('parentDeclContextId'), space)
            if declared.setdefault(name, declaration(node, typedefs, home))[-1] != home:
                die('%s: 2 functions have the name %s, and a call is counted and refused by its name' % (path, name))
            body = any(isinstance(one, dict) and one.get('kind') == 'CompoundStmt' for one in node.get('inner', []))
            if body and project_path(node.get('loc', {}), root, None) == path:
                defined.add(name)
                end = node.get('range', {}).get('end', {})
                ends[name] = (end['expansionLoc'] if is_macro(end) else end).get('offset', 0)
        elif kind == 'NamespaceDecl':
            space = '%s::%s' % (space, name) if space else name or ''
            spaces[node.get('id')] = space
        for one in node.get('inner', []):
            if isinstance(one, dict) and one:
                walk(one, space)
    walk(top)
    named = used - (defined - set(callbacks))
    return path, sorted(named), declared, {name: ends[name] for name in named & defined}, sorted(spots)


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


def signed(name, declared, prefix):
    _, _, variadic, parameters, _ = declared
    if variadic:
        die('%s takes a list of arguments of no fixed length' % name)
    arguments = ', '.join('typeof(%s) a%d' % (one, n) for n, one in enumerate(parameters)) or 'void'
    call = '(%s)(%s)' % (name, ', '.join('a%d' % n for n in range(len(parameters))))
    result = '((typeof(*%s) *)nullptr)(%s)' % (name, ', '.join('(%s){}' % one for one in parameters))
    return 'static typeof(%s) %s%s(%s)\n{\n' % (result, prefix, name, arguments), call


def placing(text, at):
    return text.count(b'\n', 0, at) + 1, at - (text.rfind(b'\n', 0, at) + 1) + 1


def blocks_of(text, layer):
    joined = {}
    for at, block in layer[0]:
        joined[at] = joined.get(at, '') + block
    return [(at, block + '#line %d\n' % (text.count(b'\n', 0, at) + 1)) for at, block in sorted(joined.items())]


def layered(text, layer):
    out, last = b'', 0
    for at, block in blocks_of(text, layer):
        out += text[last:at] + block.encode()
        last = at
    return out + text[last:] + b'\n' + layer[1].encode()


def writer(values):
    return WRITER % dict(values, runtime=RUNTIME)
