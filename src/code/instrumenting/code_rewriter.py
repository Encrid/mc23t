# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""code_rewriter makes a changed copy of the code for a run that counts, fails or
measures calls.

settled    Moves only the files that changed. zig sees a new file as a change,
           also if its bytes are the same.
placing    Gives a function a new name after the last #include, so no header
           sees it.
GIVES_POINTER
           A function whose result is a pointer to a function, as signal. The
           text before its first ( is not the result.
POINTER    A library can load its calls at the start, and keeps each one in a
           variable. Such a variable counts as the function.
layered    A layer is its blocks, each with its place, and the text for the end
           of the file. A file can have the layers of 2 tools.
signed     Copies the types as the declaration spells them, so a typedef keeps
           its meaning on each target.
"""
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

from core.folders import SOURCE
from core.report import die
from core.text_splitting import split_top
from syntax.c.syntax_tree import TOPS, is_macro, project_path

RUNTIME = (SOURCE / 'instrumenting' / 'runtime').as_posix()
SHARED = hashlib.sha256(b''.join(path.read_bytes() for path in (
    Path(__file__), Path(__file__).parents[1] / 'core' / 'text_splitting.py'))).hexdigest()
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


def tree(values, run):
    return Path(values['build']) / run / 'tree'


def new_tree(values, run):
    return Path(values['build']) / run / 'tree.new'


def settled(values, run):
    fresh, where = new_tree(values, run), tree(values, run)
    kept = {path.relative_to(fresh).as_posix() for path in fresh.rglob('*') if path.is_file()}
    folders = {path.relative_to(fresh).as_posix() for path in fresh.rglob('*') if path.is_dir()}
    for path in sorted(where.rglob('*'), reverse=True) if where.is_dir() else []:
        name = path.relative_to(where).as_posix()
        if path.is_file() and name not in kept:
            path.unlink()
        elif path.is_dir() and name not in folders and not any(path.iterdir()):
            path.rmdir()
    for name in sorted(folders):
        (where / name).mkdir(parents=True, exist_ok=True)
    for name in sorted(kept):
        old, new = where / name, fresh / name
        if old.is_dir():
            shutil.rmtree(old)
        if old.is_file() and old.read_bytes() == new.read_bytes():
            continue
        old.parent.mkdir(parents=True, exist_ok=True)
        os.replace(new, old)
    shutil.rmtree(fresh)


def mark_of(names, callbacks=()):
    return hashlib.sha256(json.dumps([SHARED, sorted(names), sorted(callbacks)]).encode()).hexdigest()[:16]


def united(files):
    hits = {}
    for (path, used, declared, ends), parts in files:
        _, was, known, at, _ = hits.get(path, (path, [], {}, {}, parts))
        hits[path] = path, sorted(set(was) | set(used)), {**declared, **known}, {**ends, **at}, parts
    return [(one[:4], one[4]) for one in hits.values()]


def copy_area(root, where, more=()):
    shutil.rmtree(where, ignore_errors=True)
    where.mkdir(parents=True)
    (where / 'c23b_area.c').write_text(AREA, encoding='utf-8')
    for top in ('src', 'include'):
        if (root / top).is_dir():
            shutil.copytree(root / top, where / top)
    for folder in sorted({Path(path).parent.as_posix() for path in more if not path.startswith(TOPS)}):
        shutil.copytree(root / folder, where / folder, dirs_exist_ok=True)


def plain(kind):
    return kind.get('desugaredQualType', kind.get('qualType', ''))


def spelled(text):
    return ' '.join(NULLABILITY.sub('', text).split())


def declaration(node, typedefs):
    whole = plain(node.get('type', {}))
    returned = whole.split('(', 1)[0].strip() + (' (*)' if GIVES_POINTER.match(whole) else '')
    parameters = [one.get('type', {}) for one in node.get('inner', [])
                  if isinstance(one, dict) and one.get('kind') == 'ParmVarDecl']
    return (typedefs.get(returned, returned), [plain(one) for one in parameters], '...' in whole,
            [spelled(one.get('qualType', '')) for one in parameters])


def pointed(node):
    match = POINTER.fullmatch(spelled(plain(node.get('type', {}))))
    if not match:
        return None
    parameters = [part.strip() for part in split_top(match.group(2), ',') if part.strip() not in ('', 'void')]
    return (match.group(1).strip(), parameters, '...' in parameters, parameters)


def found(root, path, top, names, callbacks=()):
    used, defined, declared, ends, typedefs = set(), set(), {}, {}, {}

    def walk(node):
        kind, name = node.get('kind'), node.get('name')
        if kind == 'DeclRefExpr':
            referenced = node.get('referencedDecl', {})
            name = referenced.get('name') if referenced.get('kind') in ('FunctionDecl', 'VarDecl') else None
            if referenced.get('kind') == 'VarDecl' and name not in declared:
                name = None
            if name in names and project_path(node.get('range', {}).get('begin', {}), root, None) == path:
                used.add(name)
        elif kind == 'TypedefDecl':
            typedefs.setdefault(name, plain(node.get('type', {})))
        elif kind == 'VarDecl' and name in names and pointed(node):
            declared.setdefault(name, pointed(node))
        elif kind == 'FunctionDecl' and name in names and not node.get('isImplicit'):
            declared.setdefault(name, declaration(node, typedefs))
            body = any(isinstance(one, dict) and one.get('kind') == 'CompoundStmt' for one in node.get('inner', []))
            if body and project_path(node.get('loc', {}), root, None) == path:
                defined.add(name)
                end = node.get('range', {}).get('end', {})
                ends[name] = (end['expansionLoc'] if is_macro(end) else end).get('offset', 0)
        for one in node.get('inner', []):
            if isinstance(one, dict) and one:
                walk(one)
    walk(top)
    named = used - (defined - set(callbacks))
    return path, sorted(named), declared, {name: ends[name] for name in named & defined}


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
    _, _, variadic, parameters = declared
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
