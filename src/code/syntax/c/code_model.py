# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""code_model takes from each syntax tree what the rules of the data need, and
joins the trees of a project to 1 model.

NODE        The parts of a node that stay, each with its short name here.
model_of    The part of 1 tree: its functions, its types and its variables.
is_dead     Code after a condition that is always false never runs.
plain_type  A type with no const and no tag. The name of a typedef becomes the
            name of its structure, so 1 type has 1 name.
NAME        A type of C++ can have a namespace and the arguments of a template.
names_given The names of the parameters of a pointer to a function. clang does
            not give them, so they come from the text of its declaration. A
            type of others has no list.
size_name   A type with no tag has its place as its name.
record_of   The type of ours that a value holds itself, also in an array.
join_models A header is in many trees. Its functions and types come 1 time.
said        A fault names a template 1 time, and not each instance of it.
callees     A call means the function of its own tree, if another file has a
            static one of the same name.
"""
import collections
import dataclasses
import functools
import posixpath
import re
from pathlib import Path

from syntax.c.allocators import in_plain_calls
from syntax.c.syntax_tree import project_path

NODE = {'opcode': 'op', 'castKind': 'cast', 'isArrow': 'arrow', 'value': 'value', 'name': 'name'}
CARRIED = ('VarDecl', 'ParmVarDecl')
WORDS = re.compile(r'\b(?:const|volatile|restrict|struct|union|enum|_Nonnull|_Nullable)\b')
UNNAMED = re.compile(r'\((?:unnamed|anonymous)[^()]* at ([^()]+)\)')
NAME = r'\b[A-Za-z_][\w:]*(?:<(?:[^<>]|<(?:[^<>]|<[^<>]*>)*>)*>)?'
BASE = re.compile(r'(?:\([^()]*\)|%s)?' % NAME)
PARAMETER = re.compile(r'(?:^|(?<=[\s*]))(\w*)\s*(?:\[[^\]]*\]\s*)?$')


@dataclasses.dataclass(eq=False)
class Function:
    path: str
    name: str
    static: bool
    unit: str
    node: dict

    @property
    def said(self):
        return self.name.partition('<')[0]


def offset_of(node):
    begin = node.get('range', {}).get('begin', {})
    return (begin.get('expansionLoc') or begin).get('offset', 0)


def plain_type(text, names):
    text = re.sub(r'_Atomic\((.*?)\)', r'\1', text or '')
    text = ' '.join(WORDS.sub(' ', text).split())
    base, seen = BASE.match(text).group(), set()
    while base in names and base not in seen:
        seen.add(base)
        text = names[base] + text[len(base):]
        base = BASE.match(text).group()
    return text.replace(' *', '*').replace(' [', '[')


def type_names(tree):
    names = {}
    for node in tree.get('inner', []):
        if node.get('kind') == 'TypedefDecl' and 'name' in node:
            kind = node.get('type', {})
            text = ' '.join(WORDS.sub(' ', kind.get('desugaredQualType') or kind.get('qualType', '')).split())
            if re.fullmatch(r'\w[\w ]*[ *]*', text) and text != node['name']:
                names[node['name']] = text
    return names


def owned_name(node):
    kind = next((one for one in node.get('inner', []) if 'decl' in one), {})
    return kind['decl'].get('id') if kind.get('isTagOwned') or 'ownedTagDecl' in kind else None


def names_given(node, lists):
    kind = node.get('type', {}).get('qualType', '')
    path, at = node.get('_path'), offset_of(node)
    end = node.get('range', {}).get('end', {})
    end = end.get('expansionLoc') or end
    text = bytes_in(path)[at:end.get('offset', at) + end.get('tokLen', 0)].decode('utf-8', 'replace') if path else ''
    if '(' not in kind:
        return lists.get(plain_type(kind, {}).rstrip('*'))
    start, depth, parts = None, 0, []
    for n, one in enumerate(text):
        depth -= one == ')'
        if one == '(' and depth == 0:
            start, parts = n + 1, []
        elif one in ',)' and depth == (one == ',') and start is not None:
            parts.append(text[start:n])
            start = n + 1
        depth += one == '('
    return [named.group(1) if named else '' for named in (PARAMETER.search(one.strip()) for one in parts)]


def fields_of(node, names, lists, path, record, places):
    found = []
    for one in node.get('inner', []):
        if one.get('kind') == 'RecordDecl' and not one.get('name'):
            found += fields_of(one, names, lists, path, record, places)
        elif one.get('kind') == 'FieldDecl' and one.get('name'):
            places[one['id']] = [record, one['name']]
            kind = one.get('type', {})
            text = kind.get('desugaredQualType') or kind.get('qualType')
            found.append({'name': one['name'], 'type': plain_type(text, names), 'whole': text,
                          'const': kind.get('qualType', '').startswith('const '), 'at': offset_of(one),
                          'given': names_given(dict(one, _path=path), lists)})
    return found


def size_name(node, root):
    if node.get('name'):
        return node['name']
    loc = node['loc'].get('expansionLoc', node['loc'])
    path = Path(root) / loc['_file']
    line = line_in(path.parent, path.name, loc['offset']) if path.is_file() else 0
    return '(unnamed at %s:%d:%d)' % (loc['_file'], line, loc['col'])


def is_dead(node):
    inner = node.get('inner', [])
    while node.get('kind') != 'IfStmt' and len(inner) == 1 and node['kind'] in ('ParenExpr', 'ImplicitCastExpr'):
        node, inner = inner[0], inner[0].get('inner', [])
    return node.get('kind') == 'CXXBoolLiteralExpr' and not node.get('value') \
        or node.get('kind') == 'IntegerLiteral' and node.get('value') == '0'


def slim(node, names, places, lists, path):
    kind = node.get('type', {})
    row = {'kind': node.get('kind', ''), 'at': offset_of(node)}
    row.update({short: node[key] for key, short in NODE.items() if key in node})
    if kind:
        row['type'] = plain_type(kind.get('desugaredQualType') or kind.get('qualType'), names)
        row['const'] = 'const ' in kind.get('qualType', '')
    if row['kind'] in CARRIED:
        row['id'], row['given'] = node['id'], names_given(dict(node, _path=path), lists)
    if 'referencedDecl' in node:
        one = node['referencedDecl']
        row['to'] = [one.get('kind'), one.get('name'), one.get('id')]
    if node.get('referencedMemberDecl') in places:
        row['of'] = places[node['referencedMemberDecl']][0]
    inner = [one for one in node.get('inner', []) if isinstance(one, dict)]
    if row['kind'] == 'IfStmt' and is_dead(inner[0]):
        inner = inner[:1] + inner[2:]
    row['inner'] = [slim(one, names, places, lists, path) if one else {'kind': '', 'at': 0, 'inner': []}
                    for one in inner]
    return row


def model_of(root, path, tree):
    names, places, lists = type_names(tree), {}, {}
    known = names, places, lists
    found = {'unit': path, 'functions': [], 'types': {}, 'variables': []}
    typedefs = {owned_name(node): node['name'] for node in tree.get('inner', [])
                if node.get('kind') == 'TypedefDecl' and owned_name(node)}
    for node in tree.get('inner', []):
        where = project_path(node.get('loc', {}), root)
        if not where or node.get('isImplicit'):
            continue
        where = posixpath.normpath(where)
        kind, name = node.get('kind'), node.get('name') or typedefs.get(node.get('id'))
        if kind == 'RecordDecl' and name and node.get('completeDefinition'):
            found['types'][name] = {'path': where, 'at': offset_of(node),
                                    'size': tree['sizes'].get(size_name(node, root)),
                                    'fields': fields_of(node, names, lists, Path(root) / where, name, places)}
        elif kind == 'TypedefDecl' and '(' in node.get('type', {}).get('qualType', ''):
            lists[name] = names_given(dict(node, _path=Path(root) / where), {})
        elif kind == 'FunctionDecl' and any(one.get('kind') == 'CompoundStmt' for one in node.get('inner', [])):
            found['functions'].append([where, name, node.get('storageClass') == 'static',
                                       slim(node, *known, Path(root) / where)])
        elif kind == 'VarDecl':
            found['variables'].append([where, slim(node, *known, Path(root) / where)])
    return in_plain_calls(found)


def join_models(parts):
    functions, types, variables = {}, {}, {}
    for part in parts:
        for path, name, static, node in part['functions']:
            functions.setdefault((path, name, node['at']), Function(path, name, static, part['unit'], node))
        for name, one in part['types'].items():
            types.setdefault(name, one)
        for path, node in part['variables']:
            variables.setdefault((path, node.get('name')), (path, node))
    return list(functions.values()), types, list(variables.values())


@functools.lru_cache
def bytes_in(path):
    return path.read_bytes()


def line_in(root, path, at):
    return bytes_in(root / path).count(b'\n', 0, at) + 1


def record_of(kind, types):
    name = kind.partition('[')[0]
    return name if name in types else None


def callees(functions):
    named = collections.defaultdict(list)
    for one in functions:
        named[one.name].append(one)

    def found(name, start):
        mine = [one for one in named.get(name, ()) if one.path == start.path or one.unit == start.unit]
        return (mine or [one for one in named.get(name, ()) if not one.static])[:2]
    return found
