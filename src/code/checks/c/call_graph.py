# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""call_graph checks C4 and A6 on the calls of the whole project: no function
calls itself, and only the files of the start take memory.

It reads the syntax trees of clang, since a call through 3 files shows in no
text.

references  An address of a function counts as a call. Else a table of
            functions could hide a cycle.
JUMPS       A C library can give setjmp another name, for example _setjmpex.
key_of      2 files can each have a static function with 1 name, so the file
            is a part of its key.
"""
import fnmatch
from pathlib import Path

from building.build_setup import ready
from building.c.syntax_tree_steps import each
from core.arguments import arguments
from core.file_classes import CODE, none_of, taken
from core.report import report
from syntax.c.syntax_tree import project_path

READS = ((CODE,), ('c',))
JUMPS = ('setjmp', 'longjmp', '_setjmp', '_longjmp', 'sigsetjmp', 'siglongjmp', '__sigsetjmp', '__builtin_setjmp',
         '__builtin_longjmp', '_setjmp3', '_setjmpex', '__mingw_setjmp', '__mingw_longjmp', '__intrinsic_setjmp',
         '__intrinsic_setjmpex')
ALLOCATES = ('malloc', 'calloc', 'realloc', 'aligned_alloc', 'free', 'strdup', 'strndup')


def offset_of(node):
    begin = node.get('range', {}).get('begin', {})
    return (begin.get('expansionLoc') or begin).get('offset', 0)


def references(node, found):
    if node.get('kind') == 'DeclRefExpr' and node.get('referencedDecl', {}).get('kind') == 'FunctionDecl':
        found.append((node['referencedDecl'].get('name'), offset_of(node)))
    for one in node.get('inner', []):
        if isinstance(one, dict):
            references(one, found)
    return found


def has_body(node):
    return any(isinstance(one, dict) and one.get('kind') == 'CompoundStmt' for one in node.get('inner', []))


def defined(root, tree):
    functions = []
    for node in tree.get('inner', []):
        if node.get('kind') != 'FunctionDecl' or node.get('isImplicit') or not has_body(node):
            continue
        path = project_path(node.get('loc', {}), root)
        if path:
            functions.append((path, node['name'], node.get('storageClass') == 'static', offset_of(node),
                              references(node, [])))
    return functions


def key_of(path, name, static):
    return '%s:%s' % (path, name) if static else name


def graph_of(files):
    nodes, statics = {}, set()
    for functions, _ in files:
        for path, name, static, at, calls in functions:
            nodes[key_of(path, name, static)] = (path, name, at, calls)
            if static:
                statics.add((path, name))
    edges = {key: [(key_of(path, callee, (path, callee) in statics), callee, at) for callee, at in calls]
             for key, (path, name, _, calls) in nodes.items()}
    return nodes, edges


def cycles(nodes, edges):
    index, low, stack, held, found, counter = {}, {}, [], set(), [], [0]

    def visit(key):
        index[key] = low[key] = counter[0]
        counter[0] += 1
        stack.append(key)
        held.add(key)
        for callee, _, _ in edges[key]:
            if callee not in nodes:
                continue
            if callee not in index:
                visit(callee)
                low[key] = min(low[key], low[callee])
            elif callee in held:
                low[key] = min(low[key], index[callee])
        if low[key] == index[key]:
            group = []
            while True:
                one = stack.pop()
                held.discard(one)
                group.append(one)
                if one == key:
                    break
            if len(group) > 1 or any(callee == key for callee, _, _ in edges[key]):
                found.append(sorted(group))

    for key in sorted(nodes):
        if key not in index:
            visit(key)
    return found


def allocating(nodes, edges):
    reach = {key for key in nodes if any(name in ALLOCATES for _, name, _ in edges[key])}
    grown = True
    while grown:
        grown = False
        for key in nodes:
            if key not in reach and any(callee in reach for callee, _, _ in edges[key]):
                reach.add(key)
                grown = True
    return reach


def line_of(root, path, at, texts):
    if path not in texts:
        texts[path] = (root / path).read_bytes()
    return texts[path].count(b'\n', 0, at) + 1


def faults(root, nodes, edges, init):
    found, texts = [], {}
    for group in cycles(nodes, edges):
        for key in group:
            path, name, at, _ = nodes[key]
            others = [nodes[one][1] for one in group if one != key]
            what = "'%s' calls itself" % name if not others else "'%s' calls itself through %s" % (name,
                                                                                                   ', '.join(others))
            found.append((path, line_of(root, path, at, texts), 'C4', what, name))
    reach = allocating(nodes, edges)
    for key, (path, name, _, _) in nodes.items():
        started = any(fnmatch.fnmatch(path, glob) for glob in init)
        for callee, called, at in edges[key]:
            line = line_of(root, path, at, texts)
            if called in JUMPS:
                found.append((path, line, 'C4', "'%s' calls %s" % (name, called), name))
            elif not started and called in ALLOCATES:
                found.append((path, line, 'A6', "'%s' calls %s, and its file is not in [check] init" % (name, called),
                              name))
            elif not started and callee in reach and any(fnmatch.fnmatch(nodes[callee][0], glob) for glob in init):
                found.append((path, line, 'A6', "'%s' calls '%s', which takes memory, and its file is not in "
                                                "[check] init" % (name, called), name))
    return sorted(set(found))


def main():
    args = arguments()
    if not taken(args.root, *READS):
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    root = Path(values['root'])
    files = each(config, values, lambda top, path, tree: defined(top, tree))
    nodes, edges = graph_of(files)
    init = config.get('check', {}).get('init', [])
    report(['%s:%d: %s %s' % fault[:4] for fault in faults(root, nodes, edges, init)],
           len({node[0] for node in nodes.values()}))
