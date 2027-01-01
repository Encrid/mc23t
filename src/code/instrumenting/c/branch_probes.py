# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""branch_probes finds each place in a syntax tree that needs a probe: a
condition, a label or a function.

DECIDED      A condition that the build decides gets no probe, since no case
             can change it.
UNMEASURED   A constant part never runs, so nothing in it is a branch.
around       The texts that C++ needs around a part of the code.
constant     A file with a condition in a part that never runs.
placed_in    A label gets a block of its own around its probe. That is no
             statement alone, so the label must stand in a block.
is_named     The build finds each name of an enumeration that has no label. So
             such a switch has no way past its labels. A type that the tree
             does not show as an enumeration has one, also if it is unknown.
falling      Each `[[fallthrough]]` since the last label. It goes only if the
             next label gets a probe. A macro that writes more than this word
             cannot lose it, so the label gets no probe then, and has a line.
is_logical   The parts of && and || count, and not the whole.
Step         1 node that waits, with all that its place in the tree gives it.
now          The step that is read. later() puts the next ones before each step
             that waits already, so the steps come in the order of the text.
"""
import functools
import re
import typing

from instrumenting.c import fault_switches
from syntax.c.syntax_tree import VALUES, children, is_macro, project_path

DECIDED = {'IfStmt': 0, 'WhileStmt': 0, 'DoStmt': 1, 'ConditionalOperator': 0, 'ForStmt': 2}
LOGICAL = ('&&', '||')
UNMEASURED = ('ConstantExpr', 'UnaryExprOrTypeTraitExpr', 'GenericSelectionExpr', 'StaticAssertDecl', 'EnumDecl')
LITERALS = ('IntegerLiteral', 'CharacterLiteral', 'FloatingLiteral', 'CXXBoolLiteralExpr', 'CXXNullPtrLiteralExpr')
JOINS = ('ParenExpr', 'ImplicitCastExpr', 'CStyleCastExpr', 'ConditionalOperator')
SIGNS = ('!', '~', '-', '+', '*', '/', '%', '<<', '>>', '&', '|', '^', '<', '>', '<=', '>=', '==', '!=', '&&', '||')
WRAPPERS = ('ParenExpr', 'ImplicitCastExpr')


def byte_of(loc, end, root):
    if not loc:
        return None, None
    if is_macro(loc):
        loc = loc['expansionLoc']
        if loc.get('isMacroArgExpansion') or 'offset' not in loc:
            return 'macro', project_path(loc, root)
    if 'offset' not in loc:
        return None, None
    return loc['offset'] + (loc.get('tokLen', 0) if end else 0), project_path(loc, root)


def stripped(node):
    while node.get('kind') in WRAPPERS or (node.get('kind') == 'UnaryOperator' and node.get('opcode') == '!'):
        inner = [kid for kid in node.get('inner', []) if isinstance(kid, dict) and kid]
        if not inner:
            return node
        node = inner[0]
    return node


LABELS = ('CaseStmt', 'DefaultStmt', 'LabelStmt')
ENUM, LAST = re.compile(r'\benum\b'), re.compile(r'\w+$')


def is_reference(kind):
    return kind.get('desugaredQualType', kind['qualType']).endswith('&')


def is_logical(node):
    node = stripped(node)
    return node.get('kind') == 'BinaryOperator' and node.get('opcode') in LOGICAL


def labels_from(node):
    while isinstance(node, dict) and node.get('kind') in LABELS:
        yield node
        node = node.get('inner', [None])[-1]


def own_labels(node):
    found, waiting = set(), [node]
    while waiting:
        one = waiting.pop()
        found |= {one.get('kind')} & {*LABELS}
        waiting += [part for part in one.get('inner', [])
                    if isinstance(part, dict) and part.get('kind') != 'SwitchStmt']
    return found


def names_of_enums(top):
    found, waiting = set(), [top]
    while waiting:
        one = waiting.pop()
        found |= {one.get('name')} if one.get('kind') in ('EnumDecl', VALUES) else set()
        waiting += children(one)
    return found - {None}


def child(raw, index):
    one = raw[index] if len(raw) > index else None
    return one if isinstance(one, dict) and one else None


def parents_of(top):
    parents, calls, stack = {}, {}, [(top, None)]
    while stack:
        node, parent = stack.pop()
        parents[node.get('id')] = parent
        for side in ('begin', 'end'):
            loc = node.get('range', {}).get(side)
            if is_macro(loc):
                call = (loc['expansionLoc'].get('_file'), loc['expansionLoc'].get('offset'))
                token = (loc.get('spellingLoc', {}).get('_file'), loc.get('spellingLoc', {}).get('offset'))
                calls.setdefault(call, {}).setdefault(node.get('id'), set()).add(token)
        stack.extend((one, node.get('id')) for one in node.get('inner', []) if isinstance(one, dict) and one)
    return parents, calls


class Step(typing.NamedTuple):
    node: dict
    inside: bool
    depth: float
    held: list
    parents: dict
    calls: dict
    templates: tuple


class Probing:
    unmeasured, joins = UNMEASURED, JOINS

    def __init__(self, root, cut_files=()):
        self.root = root
        self.cuts = fault_switches.Marks(cut_files, self.spelled)
        self.edits = {}
        self.around = {}
        self.constant = {}
        self.skips = {}
        self.texts = {}
        self.now, self.waiting = None, []
        self.constants = set()
        self.decided = {}
        self.written = 0
        self.placed_in = set()
        self.falling = []
        self.top = {}

    def start(self, top):
        self.top = top
        self.waiting.append(Step(top, False, 0, [], {}, {}, ()))
        while self.waiting:
            self.now = self.waiting.pop()
            self.cuts.held = self.now.held
            self.read(self.now.node, self.now.inside, self.now.depth)
        self.now = None

    def later(self, nodes, **changed):
        self.waiting += [self.now._replace(node=one, **changed) for one in reversed(nodes)
                         if isinstance(one, dict) and one]

    @functools.cached_property
    def enums(self):
        return names_of_enums(self.top)

    def spelled(self, node):
        loc = node.get('range', {}).get('begin')
        return project_path(loc.get('spellingLoc', {}), self.root) if is_macro(loc) else None

    def add(self, path, key, edit):
        self.edits.setdefault(path, {})[key] = edit

    def skip(self, loc, kind):
        at, path = byte_of(loc, False, self.root)
        loc = loc.get('expansionLoc', loc) if isinstance(loc, dict) else {}
        at = loc.get('offset', 0) if not isinstance(at, int) else at
        if path and isinstance(at, int):
            self.skips.setdefault(path, {})[at] = kind

    def read(self, node, inside, depth):
        kind = node.get('kind')
        if kind == 'VarDecl' and node.get('constexpr') and not is_reference(node['type']):
            self.constants.add(node.get('id'))
        if kind == 'VarDecl' and self.cuts.headers and not inside:
            self.cuts.declared(node, byte_of(node.get('loc'), False, self.root)[1])
        if kind == 'FunctionDecl' and self.cuts.headers:
            self.cuts.note_asked(node, byte_of(node.get('loc'), False, self.root)[1])
        if inside and self.cuts.headers:
            self.cuts.watched(node)
        stored = node.get('storageClass') == 'static' or node.get('constexpr')
        if kind in self.unmeasured or (kind == 'VarDecl' and stored):
            return
        raw = node.get('inner', [])
        if kind == 'FunctionDecl':
            return self.function(node, raw, depth)
        arms, held = self.cuts.arms(node, raw), self.cuts.held
        joining = kind == 'BinaryOperator' and node.get('opcode') in LOGICAL
        if inside and kind in DECIDED:
            self.condition(child(raw, self.placed(node)), depth)
        elif inside and joining:
            for at, operand in enumerate(raw[:2]):
                self.cuts.held = held + arms.get(at, [])
                self.condition(operand, depth + 1)
        elif inside and kind in ('CaseStmt', 'DefaultStmt'):
            self.label(node, raw)
        elif inside and kind == 'SwitchStmt':
            self.past(node, raw)
        elif inside and kind == 'AttributedStmt' and any(one.get('kind') == 'FallThroughAttr' for one in raw):
            self.falling.append((node, depth))
        elif kind == 'CompoundStmt':
            self.placed_in |= {one.get('id') for part in raw for one in labels_from(part)}
        for at, one in reversed([*enumerate(raw)]):
            self.later([one], depth=depth + 1, held=held + arms.get(at, []))

    def placed(self, node):
        return DECIDED[node['kind']]

    def function(self, node, raw, depth):
        body = next((one for one in raw if isinstance(one, dict) and one.get('kind') == 'CompoundStmt'), None)
        begin = body.get('range', {}).get('begin') if body else None
        at, path = byte_of(begin, False, self.root)
        if self.inward(begin):
            return
        if at == 'macro' or is_macro(begin):
            self.skip(begin, 'function')
        if not isinstance(at, int) or not path or is_macro(begin):
            return
        named = byte_of(node.get('loc'), False, self.root)[0]
        self.add(path, ('function', at), ('function', at + 1, named if isinstance(named, int) else at))
        parents, calls = parents_of(body)
        self.falling = []
        self.later([body], inside=True, depth=depth + 1, parents=parents, calls=calls)

    def inward(self, begin):
        if not is_macro(begin):
            return False
        spelled, call = begin.get('spellingLoc', {}), begin['expansionLoc']
        path = project_path(spelled, self.root)
        if not path or path != project_path(call, self.root) or 'offset' not in spelled or 'offset' not in call:
            return False
        self.written += 1
        self.add(path, ('macro', call['offset'], self.written), ('macro', spelled['offset'] + 1, call['offset'],
                                                                 self.written))
        return True

    def label(self, node, raw):
        falling, self.falling = self.falling, []
        begin = node.get('range', {}).get('begin')
        shown, path = byte_of(begin, False, self.root)
        if node['kind'] == 'CaseStmt':
            first = child(raw, 0) or {}
            at, path = byte_of(first.get('range', {}).get('end'), True, self.root)
            at = self.called(path, at) if is_macro(first['range']['end']) and isinstance(at, int) and path else at
        else:
            at = shown + len('default') if isinstance(shown, int) else shown
        if is_macro(begin) or 'macro' in (at, shown):
            self.skip(begin, 'case')
        elif node.get('id') not in self.placed_in:
            self.skip(begin, 'alone')
        elif any(self.partial(one) for one, _ in falling):
            self.skip(begin, 'joined')
        elif isinstance(at, int) and isinstance(shown, int) and path:
            for one, depth in falling:
                self.unsaid(one, depth)
            self.add(path, ('case', at), ('case', at, shown))
            self.cuts.keep(path, ('case', at))

    def is_named(self, node):
        kind = node.get('type', {})
        text = kind.get('desugaredQualType', kind.get('qualType', ''))
        return bool(ENUM.search(text) or self.enums & {*LAST.findall(text)})

    def past(self, node, raw):
        body, asked = raw[-1], stripped(raw[-2])
        block, begin = (one.get('range', {}).get('begin') for one in (body, node))
        (at, path), (shown, _) = (byte_of(one, False, self.root) for one in (block, begin))
        if body.get('kind') != 'CompoundStmt' or self.is_named(asked) or 'DefaultStmt' in own_labels(body):
            return
        if is_macro(block) or 'macro' in (at, shown):
            self.skip(begin, 'switch')
        elif isinstance(at, int) and isinstance(shown, int) and path:
            self.add(path, ('past', at), ('past', at + 1, shown))
            self.cuts.keep(path, ('past', at))

    def unsaid(self, node, depth):
        begin, path = self.edge(node.get('range', {}).get('begin'), False)
        end, last = self.edge(node.get('range', {}).get('end'), True)
        if isinstance(begin, int) and isinstance(end, int) and path and path == last:
            end = self.called(path, end) if is_macro(node['range']['end']) else end
            self.add_around(path, 'unsaid', begin, end, depth)

    def add_around(self, path, kind, begin, end, depth):
        self.around.setdefault(path, {})[kind, begin, end] = (kind, begin, end, depth)

    def condition(self, node, depth):
        if not isinstance(node, dict) or not node or is_logical(node):
            return
        ends = node.get('range', {})
        begin, path = self.edge(ends.get('begin'), False)
        end, last = self.edge(ends.get('end'), True)
        fixed = self.fixed(node)
        if 'macro' in (begin, end) or (not fixed and self.partial(node)):
            return self.skip(ends.get('begin') if is_macro(ends.get('begin')) else ends.get('end'), 'condition')
        if not isinstance(begin, int) or not isinstance(end, int) or not path or path != last:
            return
        end = self.called(path, end) if is_macro(ends.get('end')) else end
        if fixed:
            return self.decided.setdefault(path, set()).add((begin, end))
        self.add(path, ('condition', begin, end), ('condition', begin, end, depth))
        self.cuts.keep(path, ('condition', begin, end), node)

    def fixed(self, node):
        waiting = [node]
        while waiting:
            one = waiting.pop()
            parts = [] if self.is_fixed(one) else self.joined(one)
            if parts is None:
                return False
            waiting += parts
        return True

    def is_fixed(self, node):
        named = node.get('referencedDecl', {})
        return node.get('kind') in LITERALS or node.get('kind') == 'DeclRefExpr' and (
            named.get('kind') == 'EnumConstantDecl' or named.get('id') in self.constants)

    def joined(self, node):
        kind, sign = node.get('kind'), node.get('opcode')
        joins = kind in self.joins or kind == 'BinaryOperator' and sign in SIGNS or (
            kind == 'UnaryOperator' and sign in SIGNS and sign not in ('*', '&'))
        return joins and children(node) or None

    def edge(self, loc, end):
        at, path = byte_of(loc, end, self.root)
        if at == 'macro' and 'offset' in loc['expansionLoc']:
            return byte_of(loc['expansionLoc'], end, self.root)
        return at, path

    def partial(self, node):
        inner, held = parents_of(node)
        mine = {call: set().union(*found.values()) for call, found in held.items()}
        above, at = set(), self.now.parents.get(node.get('id'))
        while at and at not in above:
            above.add(at)
            at = self.now.parents.get(at)
        return any(one not in inner and (one not in above or not seen <= mine[call])
                   for call in mine for one, seen in self.now.calls[call].items())

    def called(self, path, at):
        text = self.texts.setdefault(path, (self.root / path).read_bytes())
        start = at
        while text[at:at + 1] in (b' ', b'\t'):
            at += 1
        if text[at:at + 1] != b'(':
            return start
        level = 0
        while at < len(text):
            level += {b'(': 1, b')': -1}.get(text[at:at + 1], 0)
            at += 1
            if not level:
                return at
        return start


def walked(root, path, found, cut_files=()):
    probing = Probing(root, cut_files)
    probing.start(found)
    return probing
