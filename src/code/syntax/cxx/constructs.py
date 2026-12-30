# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""constructs takes from 1 syntax tree of C++ what the rules of the constructs
need: the refused constructs, the functions and their calls.

found_in    The faults, the functions and the calls of members of 1 tree. A
            header counts in each such tree, so the check removes copies.
Reader      Walks the code of the project. A template counts where it stands,
            and not in each of its copies. An implicit part is no code of ours.
in_macro    The text of a macro of others belongs to them. cxx_style reads the
            macros of the project.
IMPLICIT    An attribute or a type: cxx_style reads their words. An
            initializer is a part of its constructor.
OF_OTHERS   A construct that is allowed only for a class of an adapter.
MEMBERS     A class of an adapter has these. cxx_style checks them. The tree
            shows its base, and no mark, so the check asks the text for the
            marks.
declared    The name of a function with its namespaces. The trees of C give the
            other functions, so a cycle through both languages shows.
            A body outside of its class has the name of its first declaration.
"""
from core.settings import tools_table
from syntax.c.called_names import has_body
from syntax.c.code_model import offset_of
from syntax.c.syntax_tree import children, is_macro, project_path

ALLOWED = frozenset(tools_table()['style']['cxx']['constructs'])
IMPLICIT = ('Attr', 'Type', 'Comment', 'CXXCtorInitializer')
OF_OTHERS = ('CXXFunctionalCastExpr', 'CXXTemporaryObjectExpr', 'CXXNewExpr')
RECORDS = ('CXXRecordDecl', 'ClassTemplateSpecializationDecl')
FUNCTIONS = ('FunctionDecl', 'CXXMethodDecl', 'CXXConstructorDecl', 'CXXDestructorDecl', 'CXXConversionDecl')
MEMBERS = ('CXXMethodDecl', 'CXXConstructorDecl', 'AccessSpecDecl', 'CXXThisExpr')
DERIVED = '*'
HOLDERS = ('LinkageSpecDecl', 'NamespaceDecl')
NAMED = (*FUNCTIONS, *RECORDS, *HOLDERS, 'FunctionTemplateDecl', 'ClassTemplateDecl')


def in_macro(node):
    return is_macro(node.get('range', {}).get('begin', {})) or is_macro(node.get('loc', {}))


def is_of_others(node, kind):
    if kind == 'CXXNewExpr':
        return bool(node.get('isPlacement'))
    return node.get('castKind', 'ConstructorConversion') == 'ConstructorConversion'


def owner_of(node, name):
    return DERIVED if node.get('bases') else name


class Reader:
    def __init__(self, root):
        self.root, self.path = root, None
        self.faults, self.functions, self.names, self.calls = [], [], {}, []

    def declared(self, node, spaces, owner=''):
        kind, name = node['kind'], node.get('name', '')
        if kind in FUNCTIONS:
            static = kind == 'FunctionDecl' and node.get('storageClass') == 'static'
            self.names[node.get('id')] = ('::'.join([*spaces, name]), static, owner) if kind == 'FunctionDecl' \
                else self.names.get(node.get('previousDecl'), ('::'.join([*spaces, name]), static, owner))
        elif name and kind in ('NamespaceDecl', *RECORDS):
            spaces, owner = [*spaces, name], owner_of(node, name)
        for one in children(node):
            if one['kind'] in NAMED:
                self.declared(one, spaces, owner)

    def read(self, node, owner=''):
        kind = node['kind']
        if node.get('isImplicit') or 'TemplateInstantiationPattern' in node or kind.endswith(IMPLICIT):
            return
        owner = owner_of(node, node.get('name', '')) if kind in RECORDS else self.names.get(
            node.get('id'), ('', False, owner))[2]
        if not in_macro(node) and kind not in ALLOWED and not (kind in OF_OTHERS and is_of_others(node, kind)):
            self.faults.append((self.path, offset_of(node), kind, owner if kind in MEMBERS else ''))
        if kind in FUNCTIONS and has_body(node):
            name, static, _ = self.names.get(node.get('id'), (node.get('name', ''), False, ''))
            self.functions.append((self.path, name, static, offset_of(node), self.references(node, [])))
        for one in children(node):
            self.read(one, owner)

    def references(self, node, found):
        kind, to = node['kind'], node.get('referencedDecl', {})
        if kind == 'DeclRefExpr' and to.get('kind') in FUNCTIONS:
            found.append((self.names.get(to.get('id'), (to.get('name'), False))[0], offset_of(node)))
        elif kind == 'MemberExpr' and node.get('referencedMemberDecl') in self.names:
            found.append((self.names[node['referencedMemberDecl']][0], offset_of(node)))
            self.calls.append((self.path, *reversed(found[-1]), self.names[node['referencedMemberDecl']][2]))
        for one in children(node):
            self.references(one, found)
        return found


def found_in(root, _, tree):
    reader, waiting = Reader(root), children(tree)
    for node in waiting:
        reader.declared(node, [])
    while waiting:
        node = waiting.pop(0)
        reader.path = project_path(node.get('loc', {}), root)
        if reader.path:
            reader.read(node)
        elif node['kind'] in HOLDERS:
            waiting += children(node)
    return [reader.faults, reader.functions, reader.calls]
