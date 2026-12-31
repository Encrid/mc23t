# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""called_names takes the functions of 1 syntax tree of C, each with the names
that it calls.

references  An address of a function counts as a call. Else a table of
            functions could hide a cycle.
"""
from syntax.c.code_model import offset_of
from syntax.c.syntax_tree import project_path


def references(node, found):
    if node.get('kind') == 'DeclRefExpr' and node.get('referencedDecl', {}).get('kind') == 'FunctionDecl':
        found.append((node['referencedDecl'].get('name'), offset_of(node)))
    for one in node.get('inner', []):
        if isinstance(one, dict):
            references(one, found)
    return found


def has_body(node):
    return any(isinstance(one, dict) and one.get('kind') == 'CompoundStmt' for one in node.get('inner', []))


def defined(root, _, tree):
    functions = []
    for node in tree.get('inner', []):
        if node.get('kind') != 'FunctionDecl' or node.get('isImplicit') or not has_body(node):
            continue
        path = project_path(node.get('loc', {}), root)
        if path:
            functions.append((path, node['name'], node.get('storageClass') == 'static', offset_of(node),
                              references(node, [])))
    return functions
