# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""unread_code compares 1 syntax tree with what the checks that read text find
in the same files.

A check of the text that does not see a function says nothing about it, and
that looks like good code. The compiler sees each function. So each part that
only the tree has is a fault.

The parts are a body, the head of a function, a type, a field, an enumerator
and a variable of a function.

tree_parts    The places of the parts in the tree. A part that a macro writes
              has none in our text. An other name for a type has no fault here,
              since tree_declarations reads it in the tree.
part_read     A body has the place of its opening bracket. A type of C and an
              enumeration have that of their keyword, and each other part has
              that of its name.
LOCAL         The variables that a line of a function declares. The head of a
              loop declares others, and no check of the text reads those.
is_of_c       C++ reads a header of C too. The checks of C read a structure
              there, and no list of the text has its name. A part that only C++
              has makes it a structure of C++, and that is a fault there.
Text          The same places in the text, from the functions that the checks
              use. A place of clang counts bytes. The name of the file tells
              which checks read it.
"""
import functools
from pathlib import Path

from core.languages import language_named
from syntax.c.c_source import (DECLARES, TYPE, Source, enumerators_in, fields_in, file_scope, prototype_in,
                               statement_end)
from syntax.c.syntax_tree import children, is_macro, project_path
from syntax.cxx.cxx_source import CxxSource, functions_of

INSIDE = ('NamespaceDecl', 'LinkageSpecDecl', 'FunctionTemplateDecl', 'ClassTemplateDecl')
FUNCTIONS = ('FunctionDecl', 'CXXMethodDecl', 'CXXConstructorDecl', 'CXXDestructorDecl', 'CXXConversionDecl')
CLASSES = ('CXXRecordDecl', 'ClassTemplatePartialSpecializationDecl', 'ClassTemplateSpecializationDecl')
OF_C = ('FieldDecl', 'IndirectFieldDecl', 'EnumDecl', 'CXXRecordDecl', 'StaticAssertDecl')
BLOCKS = ('CompoundStmt', 'CaseStmt', 'DefaultStmt', 'LabelStmt')
UNREAD = "X3 no check of the text finds '%s': write %s"
HEAD, NAMED = 'its head as 1 type, 1 name and its parameters', 'it as struct, its name and its fields'
SHAPE, LIST = 'it as struct, union or enum, its name and its body', 'it as 1 name in the list'
FIELD, LOCAL = 'it as 1 type and 1 name', 'its declaration as 1 type, 1 name and its value'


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


def type_in(node, root):
    path, at = begin_in(node, root)
    if node['kind'] in ('EnumDecl', 'RecordDecl') or language_named(path or '') == 'c' and is_of_c(node):
        return path, at, node.get('name', ''), SHAPE
    return path if node.get('name') else None, node['loc'].get('offset', 0), node.get('name', ''), NAMED


def place_named(node, root, how):
    loc = node.get('loc', {})
    known = node.get('name') and not is_macro(loc) and 'offset' in loc
    return project_path(loc, root) if known else None, loc.get('offset', 0), node.get('name', ''), how


def part_read(node, root, parent, above):
    kind = node['kind']
    if kind in FUNCTIONS:
        body = next((one for one in children(node) if one['kind'] in ('CompoundStmt', 'CXXTryStmt')), None)
        if body or kind == 'FunctionDecl':
            return (*begin_in(body, root), node.get('name', ''), HEAD) if body else place_named(node, root, HEAD)
    if (kind in CLASSES or kind == 'RecordDecl') and node.get('completeDefinition') or kind == 'EnumDecl' and any(
            one['kind'] == 'EnumConstantDecl' for one in children(node)):
        return None if is_macro(node.get('loc', {})) else type_in(node, root)
    if kind in ('FieldDecl', 'EnumConstantDecl'):
        return place_named(node, root, FIELD if kind == 'FieldDecl' else LIST)
    if kind == 'VarDecl' and parent == 'DeclStmt' and above in BLOCKS:
        return (*begin_in(node, root), node.get('name', ''), LOCAL)
    return None


def tree_parts(root, tree):
    waiting, found = [(node, '', '') for node in children(tree)], set()
    while waiting:
        node, parent, above = waiting.pop()
        if node.get('isImplicit') or not parent and node['kind'] not in INSIDE and not project_path(
                node.get('loc', {}).get('expansionLoc', node.get('loc', {})), root):
            continue
        part = part_read(node, root, parent, above)
        found |= {part} if part and part[0] else set()
        here = '' if node['kind'] in INSIDE else node['kind']
        waiting += [(one, here, parent) for one in children(node)]
    return found


class Text:
    def __init__(self, path):
        self.data, language = path.read_bytes(), language_named(path.name)
        text = self.data.decode('utf-8').replace('\r\n', '\n')
        src = CxxSource(path.as_posix(), text) if language == 'cxx' else Source(path.as_posix(), text)
        functions, statements = functions_of(src) if language == 'cxx' else file_scope(src)
        heads = [(begun, prototype_in(src.code[begun:end])) for begun, end in statements]
        self.code = src.code
        self.places = {
            HEAD: {one.open_at for one in functions} | {begun + named.start(1) for begun, named in heads if named},
            NAMED: {one.name_at for one in src.records} if language == 'cxx' else set(),
            SHAPE: {m.start() for m in TYPE.finditer(src.code)}, FIELD: {at for at, _ in fields_in(src.code)},
            LIST: {at for at, _ in enumerators_in(src.code)}}

    def finds(self, at, how):
        at = len(self.data[:at].decode('utf-8').replace('\r\n', '\n'))
        if how == LOCAL:
            whole = self.code[at:statement_end(self.code, at, len(self.code))]
            return DECLARES.match(' '.join(whole.split())) is not None
        return at in self.places[how]


@functools.lru_cache(maxsize=256)
def text_read(path, _):
    return Text(path)


def unread_in(root, tree):
    found = []
    for path, at, name, how in sorted(tree_parts(root, tree)):
        whole = Path(root) / path
        if not text_read(whole, whole.stat().st_mtime_ns).finds(at, how):
            found.append((path, at, UNREAD % (name, how)))
    return found
