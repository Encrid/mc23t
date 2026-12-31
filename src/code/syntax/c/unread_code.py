# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""unread_code compares 1 syntax tree with what the checks that read text find
in the same files.

A check of the text that does not see a function says nothing about it, and
that looks like good code. The compiler sees each function. So a body or a
structure that only the tree has is a fault.

bodies_in     The places of the opening brackets in the tree. A function that a
              macro writes has none in our text. The names in a structure
              belong to it.
is_of_c       C++ reads a header of C too. The checks of C read a structure
              there, and no list of the text has its name. A part that only C++
              has makes it a structure of C++, and that is a fault there.
read_bodies   The same places in the text. A place of clang counts bytes. The
              name of the file tells which checks read it.
"""
import functools
from pathlib import Path

from core.languages import language_named
from syntax.c.c_source import Source, file_scope
from syntax.c.syntax_tree import children, is_macro, project_path
from syntax.cxx.cxx_source import CxxSource, functions_of

INSIDE = ('NamespaceDecl', 'LinkageSpecDecl', 'FunctionTemplateDecl', 'ClassTemplateDecl')
FUNCTIONS = ('FunctionDecl', 'CXXMethodDecl', 'CXXConstructorDecl', 'CXXDestructorDecl', 'CXXConversionDecl')
RECORDS = ('CXXRecordDecl', 'ClassTemplatePartialSpecializationDecl', 'ClassTemplateSpecializationDecl')
OF_C = ('FieldDecl', 'IndirectFieldDecl', 'EnumDecl', 'CXXRecordDecl', 'StaticAssertDecl')
UNREAD = "X3 no check of the text finds '%s': write %s"
HEAD, NAMED = 'its head as 1 type, 1 name and its parameters', 'it as struct, its name and its fields'


def is_of_c(node):
    waiting = [node]
    for one in waiting:
        if one.get('bases') or one.get('tagUsed') == 'class' or one.get('hasInClassInitializer'):
            return False
        parts = [part for part in children(one) if not part.get('isImplicit')
                 and not part['kind'].endswith(('Attr', 'Comment'))] if one['kind'] == 'CXXRecordDecl' else []
        if any(part['kind'] not in OF_C for part in parts):
            return False
        waiting += parts
    return node['kind'] == 'CXXRecordDecl'


def begin_in(node, root):
    begin = node.get('range', {}).get('begin', {})
    return (None, 0) if is_macro(begin) or 'offset' not in begin else (project_path(begin, root), begin['offset'])


def bodies_in(root, tree):
    waiting, found = children(tree), []
    while waiting:
        node = waiting.pop()
        if node['kind'] in INSIDE:
            waiting += children(node)
        elif node['kind'] in FUNCTIONS and not node.get('isImplicit'):
            found += [(*begin_in(one, root), node.get('name', ''), HEAD) for one in children(node)
                      if one['kind'] in ('CompoundStmt', 'CXXTryStmt')]
        elif node['kind'] in RECORDS and node.get('completeDefinition') and not is_macro(node.get('loc', {})):
            path, _ = begin_in(node, root)
            if node.get('name') and path and not (language_named(path) == 'c' and is_of_c(node)):
                found.append((path, node['loc'].get('offset', 0), node['name'], NAMED))
    return {one for one in found if one[0]}


@functools.lru_cache(maxsize=256)
def read_bodies(path, _):
    data, language = path.read_bytes(), language_named(path.name)
    text = data.decode('utf-8').replace('\r\n', '\n')
    src = CxxSource(path.as_posix(), text) if language == 'cxx' else Source(path.as_posix(), text)
    functions, _ = functions_of(src) if language == 'cxx' else file_scope(src)
    records = src.records if language == 'cxx' else ()
    return {one.open_at for one in functions}, {one.name_at for one in records}, data


def unread_in(root, tree):
    found = []
    for path, at, name, how in sorted(bodies_in(root, tree)):
        whole = Path(root) / path
        functions, records, data = read_bodies(whole, whole.stat().st_mtime_ns)
        place = len(data[:at].decode('utf-8').replace('\r\n', '\n'))
        if place not in (functions if how == HEAD else records):
            found.append((path, at, UNREAD % (name, how)))
    return found
