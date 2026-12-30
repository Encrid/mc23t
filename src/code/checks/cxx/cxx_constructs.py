# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""cxx_constructs reads the syntax trees of the sources of C++, and checks what
no text shows: each construct, and the calls of the whole project.

[style.cxx] of toolchain.toml lists the constructs that the guide allows, by
the names of clang. So a construct that nobody thought of is a fault too.

found_in    The faults, the functions, the calls of members and the files of 1
            tree. A header counts in each such tree, so main removes copies.
Reader      Walks the code of the project. A template counts where it stands,
            and not in each of its copies. An implicit part is no code of ours.
in_macro    The text of a macro of others belongs to them. cxx_style reads the
            macros of the project.
IMPLICIT    An attribute or a type: cxx_style reads their words. An
            initializer is a part of its constructor.
OF_OTHERS   A construct that is allowed only for a type of others.
MEMBERS     A type with a base of others has these. cxx_style checks them.
declared    The name of a function with its namespaces. The trees of C give the
            other functions, so a cycle through both languages shows.
own_calls   Only the library calls a function of a type with a base of others.
"""
from pathlib import Path

from building.build_setup import ready
from building.c.syntax_tree_steps import each
from checks.c.call_graph import defined, faults, graph_of, has_body, line_of, offset_of
from checks.cxx.files_of_artifacts import library_headers, unread
from core.arguments import arguments
from core.file_classes import CODE, none_of, taken
from core.report import report
from core.settings import tools_table
from syntax.c.syntax_tree import is_macro, project_path

READS = ((CODE,), ('cxx',))
ALLOWED = frozenset(tools_table()['style']['cxx']['constructs'])
IMPLICIT = ('Attr', 'Type', 'Comment', 'CXXCtorInitializer')
OF_OTHERS = ('CXXFunctionalCastExpr', 'CXXTemporaryObjectExpr', 'CXXNewExpr')
RECORDS = ('CXXRecordDecl', 'ClassTemplateSpecializationDecl')
FUNCTIONS = ('FunctionDecl', 'CXXMethodDecl', 'CXXConstructorDecl', 'CXXDestructorDecl', 'CXXConversionDecl')
MEMBERS = ('CXXMethodDecl', 'CXXConstructorDecl', 'AccessSpecDecl', 'CXXThisExpr')
HOLDERS = ('LinkageSpecDecl', 'NamespaceDecl')
NAMED = (*FUNCTIONS, *RECORDS, *HOLDERS, 'FunctionTemplateDecl', 'ClassTemplateDecl')


def children(node):
    return [one for one in node.get('inner', []) if isinstance(one, dict) and one.get('kind')]


def in_macro(node):
    return is_macro(node.get('range', {}).get('begin', {})) or is_macro(node.get('loc', {}))


def is_of_others(node, kind):
    if kind == 'CXXNewExpr':
        return bool(node.get('isPlacement'))
    return node.get('castKind', 'ConstructorConversion') == 'ConstructorConversion'


class Reader:
    def __init__(self, root):
        self.root, self.path = root, None
        self.faults, self.functions, self.names, self.calls = [], [], {}, []

    def declared(self, node, spaces, derived=False):
        kind, name = node['kind'], node.get('name', '')
        if kind in FUNCTIONS:
            self.names[node.get('id')] = ('::'.join([*spaces, name]),
                                          kind == 'FunctionDecl' and node.get('storageClass') == 'static', derived)
        elif name and kind in ('NamespaceDecl', *RECORDS):
            spaces, derived = [*spaces, name], bool(node.get('bases'))
        for one in children(node):
            if one['kind'] in NAMED:
                self.declared(one, spaces, derived)

    def read(self, node, derived=False):
        kind = node['kind']
        if node.get('isImplicit') or 'TemplateInstantiationPattern' in node or kind.endswith(IMPLICIT):
            return
        derived = bool(node.get('bases')) if kind in RECORDS else derived or 'parentDeclContextId' in node
        if not in_macro(node) and kind not in ALLOWED and not (kind in MEMBERS and derived) \
                and not (kind in OF_OTHERS and is_of_others(node, kind)):
            self.faults.append((self.path, offset_of(node), kind))
        if kind in FUNCTIONS and has_body(node):
            name, static, _ = self.names.get(node.get('id'), (node.get('name', ''), False, False))
            self.functions.append((self.path, name, static, offset_of(node), self.references(node, [])))
        for one in children(node):
            self.read(one, derived)

    def references(self, node, found):
        kind, to = node['kind'], node.get('referencedDecl', {})
        if kind == 'DeclRefExpr' and to.get('kind') in FUNCTIONS:
            found.append((self.names.get(to.get('id'), (to.get('name'), False))[0], offset_of(node)))
        elif kind == 'MemberExpr' and node.get('referencedMemberDecl') in self.names:
            found.append((self.names[node['referencedMemberDecl']][0], offset_of(node)))
            self.calls += [(self.path, *reversed(found[-1]))] * self.names[node['referencedMemberDecl']][2]
        for one in children(node):
            self.references(one, found)
        return found


def found_in(root, _, tree):
    reader, waiting, seen = Reader(root), children(tree), set()
    for node in waiting:
        reader.declared(node, [])
    while waiting:
        node = waiting.pop(0)
        reader.path = project_path(node.get('loc', {}), root)
        if reader.path:
            seen.add(reader.path)
            reader.read(node)
        elif node['kind'] in HOLDERS:
            waiting += children(node)
    return [reader.faults, reader.functions, reader.calls, sorted(seen)]


def own_calls(trees):
    owned = {name for _, functions, *_ in trees for _, name, *_ in functions}
    return [(path, at, 'V2', "'%s' is for the library: call the function of ours that it calls" % name)
            for _, _, calls, _ in trees for path, at, name in calls if name in owned]


def main():
    args = arguments()
    paths = taken(args.root, *READS)
    if not paths:
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    root, texts = Path(values['root']), {}
    trees = [found for found, _ in each(config, values, found_in, language='cxx')]
    of_c = each(config, values, lambda top, path, tree: defined(top, tree))
    nodes, edges = graph_of([(functions, None) for _, functions, *_ in trees] + of_c)
    placed = [(path, at, 'X1', 'the construct %s is not in the list of the guide' % kind)
              for one, *_ in trees for path, at, kind in one] + own_calls(trees)
    seen = {path for *_, files in trees for path in files}
    placed += unread(args, config, paths, seen) + library_headers(config, values, paths)
    found = {(path, line_of(root, path, at, texts), rule, what) for path, at, rule, what in placed}
    found |= {fault[:4] for fault in faults(root, nodes, edges) if fault[0] in paths}
    return report(['%s:%d: %s %s' % fault for fault in sorted(found)],
                  len(seen))
