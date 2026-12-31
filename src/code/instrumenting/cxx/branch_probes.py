# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""branch_probes finds the places of C++ that need a probe. C finds the rest.

A template is measured where it stands, and not in each use of it. So a
template that nobody uses is not reached.

MADE        The mark of a use of a template. It repeats the code of the
            template.
FUNCTIONS   A function that the compiler writes has no text, and no probe.
NEVER       These parts only state a condition for the compiler.
JOINS       The casts of C++ change no constant into a variable.
loop        A loop over an array has 1 condition: an item is left.
selected    if constexpr needs a constant. So the probe stands before the
            constant, and each use of the template runs it.
consteval   The copy writes constexpr in its place. A call at run time can then
            reach the branches.
refused     The copy cannot measure these parts, so the run stops.
"""
import re

from core.report import die
from instrumenting.c import branch_probes
from instrumenting.c.branch_probes import DECIDED, LOGICAL, byte_of, child, parents_of
from instrumenting.c.code_rewriter import placing
from syntax.c.called_names import type_of
from syntax.c.syntax_tree import children

MADE = 'TemplateInstantiationPattern'
FUNCTIONS = ('FunctionDecl', 'CXXMethodDecl', 'CXXConstructorDecl', 'CXXDestructorDecl', 'CXXConversionDecl')
TEMPLATES = ('FunctionTemplateDecl', 'ClassTemplateDecl', 'VarTemplateDecl', 'ClassTemplatePartialSpecializationDecl')
NEVER = ('ConceptDecl', 'RequiresExpr', 'ConceptSpecializationExpr', 'CXXNoexceptExpr', 'TypeTraitExpr',
         'TemplateTypeParmDecl', 'NonTypeTemplateParmDecl', 'TemplateArgument')
JOINS = ('CXXStaticCastExpr', 'CXXFunctionalCastExpr')
ELSEWHERE = ('CXXDefaultArgExpr', 'CXXDefaultInitExpr')
HEADS = ('IfStmt', 'SwitchStmt', 'WhileStmt')
VECTORS = ('vector_type', 'vector_size')
CONSTEVAL = b'consteval'
WORD = re.compile(r'\w+')
SAYS = {'consteval': 'if consteval: no run reaches the part for the compiler, so write 2 functions',
        'variable': 'a variable in a condition: a probe needs an expression, so declare the variable before',
        'items': 'a loop over a class: the loop hides its condition, so use an index',
        'pack': 'a fold over && or ||: each item is a branch that the text does not show',
        'coroutine': 'a coroutine: the compiler writes its branches',
        'static': 'a static variable with a condition in its first value: write constinit'}


def nodes_in(node):
    waiting = [node]
    while waiting:
        one = waiting.pop()
        yield one
        waiting += children(one)


def is_branch(node):
    return node.get('kind') in DECIDED or (node.get('kind') == 'BinaryOperator' and node.get('opcode') in LOGICAL)


def is_vector(node):
    return any(word in type_of(node) for word in VECTORS)


class Probing(branch_probes.Probing):
    unmeasured = branch_probes.UNMEASURED + NEVER
    joins = branch_probes.JOINS + JOINS

    def __init__(self, root, cut_files=()):
        super().__init__(root, cut_files)
        self.refused = set()

    def refuse(self, node, why):
        at, path = self.edge(node.get('range', {}).get('begin'), False)
        if path and isinstance(at, int):
            self.refused.add((path, at, why))

    def settle(self, node):
        for one in filter(is_branch, nodes_in(node)):
            at, path = self.edge(one.get('range', {}).get('begin'), False)
            if path and isinstance(at, int):
                self.constant.setdefault(path, {})[at] = 'constant'

    def read(self, node, inside, depth):
        kind = node.get('kind')
        if MADE in node or kind in ELSEWHERE:
            return
        if kind in self.unmeasured or is_constant(node):
            self.settle(node)
            if kind == 'VarDecl' and node.get('constexpr') and not self.now.templates:
                super().read(node, inside, depth)
            return
        if kind in TEMPLATES:
            return self.template(node, depth)
        if kind in FUNCTIONS:
            return self.written_function(node, depth)
        if kind == 'FieldDecl' and node.get('hasInClassInitializer'):
            return self.within(children(node)[-1], depth)
        if inside:
            self.examine(node, kind)
        if kind == 'CXXForRangeStmt' and inside:
            return self.loop(node, depth)
        if kind == 'IfStmt' and node.get('isConstexpr') and inside:
            return self.selected(node, depth)
        super().read(node, inside, depth)

    def examine(self, node, kind):
        if kind == 'IfStmt' and node.get('isConsteval'):
            self.refuse(node, 'consteval')
        if (kind in HEADS and node.get('hasVar')) or (kind == 'ForStmt' and child(node.get('inner', []), 1)):
            self.refuse(node, 'variable')
        if kind == 'CXXFoldExpr' and node.get('opcode') in LOGICAL + (None,):
            self.refuse(node, 'pack')
        if kind == 'VarDecl' and node.get('storageClass') == 'static' and any(map(self.decides, nodes_in(node))):
            self.refuse(node, 'static')

    def decides(self, node):
        return is_branch(node) and not self.fixed(child(node['inner'], self.placed(node)) or {})

    def placed(self, node):
        if node['kind'] not in DECIDED:
            return 0
        return DECIDED[node['kind']] + (bool(node.get('hasInit')) if node['kind'] == 'IfStmt' else 0)

    def template(self, node, depth):
        inner = children(node)
        names = {one.get('name') for one in inner if one['kind'].endswith('ParmDecl')} - {None}
        for one in inner:
            if not one['kind'].endswith('Decl'):
                self.settle(one)
        self.later([one for one in inner if one['kind'].endswith('Decl')], inside=False, depth=depth + 1,
                   templates=(*self.now.templates, names))

    def within(self, node, depth):
        parents, calls = parents_of(node)
        self.later([node], inside=True, depth=depth + 1, parents=parents, calls=calls)

    def written_function(self, node, depth):
        if node.get('isImplicit') or node.get('explicitlyDefaulted'):
            return
        inner = children(node)
        if any(one['kind'] == 'CoroutineBodyStmt' for one in inner):
            self.refuse(node, 'coroutine')
        if node.get('immediate'):
            self.consteval(node)
        if self.cuts.headers and node['kind'] == 'FunctionDecl':
            self.cuts.note_asked(node, byte_of(node.get('loc'), False, self.root)[1])
        self.function(node, node.get('inner', []), depth)
        values = [part for one in inner for part in children(one) if one['kind'] == 'CXXCtorInitializer' or (
            one['kind'] == 'ParmVarDecl' and one.get('init'))]
        for part in reversed(values):
            self.within(part, depth)

    def consteval(self, node):
        begin, path = byte_of(node.get('range', {}).get('begin'), False, self.root)
        named = byte_of(node.get('loc'), False, self.root)[0]
        if not path or not isinstance(begin, int) or not isinstance(named, int):
            return
        text = self.texts.setdefault(path, (self.root / path).read_bytes())
        at = text.find(CONSTEVAL, begin, named)
        if at < 0:
            return self.skip(node.get('loc'), 'function')
        self.add_around(path, 'runtime', at, at + len(CONSTEVAL), 0)

    def loop(self, node, depth):
        raw = node.get('inner', [])
        held = children(child(raw, 1) or {})
        items = children(held[0])[0] if held and children(held[0]) else {}
        kind = type_of(held[0]).rstrip('&').rstrip() if held else ''
        begin, path = self.edge(items.get('range', {}).get('begin'), False)
        end, last = self.edge(items.get('range', {}).get('end'), True)
        if not kind.endswith(']') and kind != 'auto' and 'dependent' not in kind:
            self.refuse(node, 'items')
        elif not isinstance(begin, int) or not isinstance(end, int) or not path or path != last:
            self.skip(items.get('range', {}).get('begin'), 'condition')
        else:
            self.add(path, ('condition', begin, end), ('items', begin, end, depth))
        self.later([child(raw, 0), items, child(raw, len(raw) - 1)], depth=depth + 1)

    def selected(self, node, depth):
        raw = node.get('inner', [])
        at = self.placed(node)
        asked = child(raw, at)
        begin, path = self.edge(asked.get('range', {}).get('begin'), False)
        end, last = self.edge(asked.get('range', {}).get('end'), True)
        whole = isinstance(begin, int) and isinstance(end, int) and path and path == last
        self.later(raw[:at] + raw[at + 1:], depth=depth + 1)
        if whole and asked.get('kind') == 'ConstantExpr':
            self.decided.setdefault(path, set()).add((begin, end))
            self.settle(asked)
        elif whole:
            self.add_around(path, 'selected', begin, end, depth - 0.5)
            self.condition(asked, depth)
            self.later([asked], depth=depth + 1)
        else:
            self.skip(asked.get('range', {}).get('begin'), 'condition')

    def condition(self, node, depth):
        if not isinstance(node, dict) or not node or is_vector(node):
            return
        super().condition(node, depth)

    def is_named(self, node):
        return super().is_named(node) and not set().union(*self.now.templates) & set(WORD.findall(type_of(node)))

    def is_fixed(self, node):
        if node.get('kind') != 'UnaryExprOrTypeTraitExpr':
            return super().is_fixed(node)
        names = set().union(*self.now.templates)
        asked = [node.get('argType', {}).get('qualType', '')] + [type_of(one) for one in nodes_in(node)]
        return not any('dependent' in one or names & set(WORD.findall(one)) for one in asked)


def is_constant(node):
    return node.get('kind') == 'VarDecl' and (node.get('constexpr') or any(
        one['kind'] == 'ConstInitAttr' for one in children(node)))


def walked(root, path, found, cut_files=()):
    probing = Probing(root, cut_files)
    probing.start(found)
    if probing.refused:
        die('the run cannot measure these parts:\n%s' % '\n'.join(
            '%s:%d:%d: %s' % ((name,) + placing((root / name).read_bytes(), at) + (SAYS[why],))
            for name, at, why in sorted(probing.refused)))
    return probing
