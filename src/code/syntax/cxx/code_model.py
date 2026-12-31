# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""code_model writes a syntax tree of C++ in the forms of C, so the model of C
reads it.

ALIKE       The kinds of C++ that mean the same as a kind of C. A template
            writes its parameter as a kind of its own.
Names       The whole name of each thing of a tree, with its namespaces. An
            instance of a template has its arguments in its name.
given       The names of the functions, by the id of each declaration.
known       The names of the types. clang can leave the namespace out.
numbers     The values of the enumerations. A type names the constant, and an
            argument of a template has only the number.
typed       A type with whole names and with numbers.
flattened   The declarations in the namespaces, and each instance of a
            template in place of the template.
as_loop     The loop over an array is a for loop with 2 addresses.
as_c        A type with a base has no fields here: the library demands it, and
            its 1 field is no row.
"""
import re

from syntax.c import code_model as c

RECORDS = ('CXXRecordDecl', 'ClassTemplateSpecializationDecl')
METHODS = ('CXXMethodDecl', 'CXXConstructorDecl', 'CXXDestructorDecl', 'CXXConversionDecl')
FUNCTIONS = ('FunctionDecl', *METHODS)
TEMPLATES = ('ClassTemplateDecl', 'FunctionTemplateDecl')
SPACES = ('NamespaceDecl', 'LinkageSpecDecl')
ALIKE = {**dict.fromkeys(RECORDS, 'RecordDecl'), **dict.fromkeys(METHODS, 'FunctionDecl'),
         **dict.fromkeys(('CXXStaticCastExpr', 'CXXReinterpretCastExpr', 'CXXConstCastExpr', 'CXXFunctionalCastExpr'),
                         'CStyleCastExpr'),
         **dict.fromkeys(('MaterializeTemporaryExpr', 'CXXBindTemporaryExpr', 'SubstNonTypeTemplateParmExpr'),
                         'ParenExpr'),
         'CXXMemberCallExpr': 'CallExpr', 'CXXForRangeStmt': 'ForStmt'}
WHOLE = re.compile(r'(?:\b[A-Za-z_]\w*::)*\b[A-Za-z_]\w*')
ENDED = re.compile(r'\b(\d+)[UL]+\b')


def parts_in(node):
    return [one for one in node.get('inner', []) if isinstance(one, dict)]


def is_instance(node):
    return any(one.get('kind') == 'TemplateArgument' for one in parts_in(node))


def flattened(nodes):
    left = [((), node) for node in reversed(nodes)]
    while left:
        spaces, node = left.pop()
        kind, name = node.get('kind'), node.get('name', '')
        inner = (*spaces, name) if name else spaces
        if kind in SPACES:
            yield spaces, {key: node.get(key, '') for key in ('kind', 'id', 'name')}
            left += [(inner, one) for one in reversed(parts_in(node))]
        elif kind in TEMPLATES:
            yield from ((spaces, one) for one in parts_in(node) if one.get('kind') in FUNCTIONS + RECORDS
                        and is_instance(one))
        elif not node.get('isImplicit'):
            yield spaces, node
            if kind in RECORDS and name:
                left += [(inner, one) for one in reversed(parts_in(node)) if one.get('kind') in RECORDS + METHODS
                         and one.get('name')]


class Names:
    def __init__(self, rows):
        self.given, self.known, self.numbers = {}, {}, {}
        parents = {node.get('id'): (*spaces, node.get('name', '')) for spaces, node in rows}
        for spaces, node in rows:
            whole = '::'.join((*parents.get(node.get('parentDeclContextId'), spaces), node.get('name', '')))
            if node.get('kind') in RECORDS:
                self.known[whole] = whole.rpartition('::')[2]
            elif node.get('kind') == 'EnumDecl':
                self.counted(whole, parts_in(node))
        for spaces, node in rows:
            whole = '::'.join((*parents.get(node.get('parentDeclContextId'), spaces), node.get('name', '')))
            self.given[node.get('id')] = whole + self.arguments(node, spaces)

    def counted(self, whole, rows):
        last = -1
        for one in (one for one in rows if one.get('kind') == 'EnumConstantDecl'):
            stated = [part['value'] for part in parts_in(one) if 'value' in part]
            last = int(stated[0]) if stated else last + 1
            self.numbers['%s::%s' % (whole, one['name'])] = str(last)

    def arguments(self, node, spaces):
        given = [str(one['value']) if 'value' in one else self.plain(one.get('type', {}).get('qualType', ''), spaces)
                 for one in parts_in(node) if one.get('kind') == 'TemplateArgument']
        return '<%s>' % ', '.join(given) if given else ''

    def plain(self, text, spaces=()):
        return c.plain_type(self.typed(text, spaces), {})

    def typed(self, text, spaces):
        def whole(found):
            word = found.group()
            near = ['::'.join((*spaces[:n], word)) for n in range(len(spaces), -1, -1)]
            for one in near:
                if one in self.known or one in self.numbers:
                    return self.numbers.get(one, one)
            alike = [one for one, short in self.known.items() if short == word]
            return alike[0] if len(alike) == 1 else word
        return ENDED.sub(r'\1', WHOLE.sub(whole, text))


def as_loop(node):
    parts = node['inner']
    body = {'kind': 'CompoundStmt', 'range': parts[-1].get('range', {}), 'inner': parts[-2:]}
    return dict(node, inner=[{'kind': 'CompoundStmt', 'inner': parts[:4]}, {}, *parts[4:6], body])


def as_set(node):
    one = node['inner'][0]
    while parts_in(one):
        one = one['inner'][0]
    return dict(node, kind='BinaryOperator', opcode='=', inner=node['inner'][1:]) \
        if one.get('referencedDecl', {}).get('name') == 'operator=' and len(node['inner']) == 3 else node


def in_form_of_c(node, spaces, names):
    kind = node.get('kind')
    node = as_loop(node) if kind == 'CXXForRangeStmt' else as_set(node) if kind == 'CXXOperatorCallExpr' else dict(node)
    copied = kind == 'CXXConstructExpr' and len(parts_in(node)) == 1
    node['kind'] = 'ParenExpr' if copied else ALIKE.get(node.get('kind'), node.get('kind', ''))
    if 'type' in node:
        node['type'] = {key: names.typed(text, spaces) for key, text in node['type'].items() if key.endswith('Type')}
    if 'referencedDecl' in node:
        one = node['referencedDecl']
        node['referencedDecl'] = dict(one, kind=ALIKE.get(one.get('kind'), one.get('kind')),
                                      name=names.given.get(one.get('id'), one.get('name')))
    node['inner'] = [one for one in parts_in(node)
                     if one.get('kind') not in METHODS and not (one.get('kind') in RECORDS and one.get('name'))]
    return node


def in_forms_of_c(node, spaces, names):
    whole = [node]
    left = [whole]
    while left:
        rows = left.pop()
        rows[:] = [in_form_of_c(one, spaces, names) if one else one for one in rows]
        left += [one['inner'] for one in rows if one]
    return whole[0]


def as_c(tree):
    rows = list(flattened(parts_in(tree)))
    names, found = Names(rows), []
    for spaces, node in (row for row in rows if row[1].get('kind') not in SPACES):
        one = in_forms_of_c(node, spaces, names)
        if node.get('kind') in FUNCTIONS + RECORDS + ('VarDecl', 'TypedefDecl') and node.get('name'):
            one['name'] = names.given[node['id']]
        if node.get('bases'):
            one['inner'] = [part for part in one['inner'] if part.get('kind') != 'FieldDecl']
        found.append(one)
    return {'inner': found, 'sizes': {names.plain(name): size for name, size in tree.get('sizes', {}).items()}}


def model_of(root, path, tree):
    return c.model_of(root, path, as_c(tree))
