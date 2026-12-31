# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""fault_switches finds the branches that only a fault made on purpose can reach.
The report of the branches leaves them out.

Such a switch is a constant in the shipped build, and a variable in 1 build of
the tests.

cut_values  The name of a variable is no reason. Its value in each shipped
            build decides.
VARIES      A changed variable is no constant, so its branches stay.
sense       What a condition says about the switches. It is a list of steps: a
            value, and then the sign that joins the 1 or 2 values before it.
truth       True, False, or None if the switches do not decide it. A local
            variable that the code changes has no such value.
jumps       A block that always ends with a jump. The code after it is then as
            impossible as the switch itself.
"""

PLAIN = ('ParenExpr', 'ImplicitCastExpr', 'ConstantExpr')
JUMPS = ('ReturnStmt', 'BreakStmt', 'ContinueStmt', 'GotoStmt')
ARMS = {'IfStmt': (0, {1: True, 2: False}), 'ConditionalOperator': (0, {1: True, 2: False}),
        'WhileStmt': (0, {1: True}), 'ForStmt': (2, {3: True, 4: True})}
VARIES = 'varies'
WRITES = {'BinaryOperator': ('=',), 'UnaryOperator': ('&', '++', '--')}
SIGNS = {('UnaryOperator', '!'): 'not', ('BinaryOperator', '&&'): 'and', ('BinaryOperator', '||'): 'or'}
CALLED = 'bool (const char *)'


def bare(node):
    while isinstance(node, dict) and node.get('kind') in PLAIN and node.get('inner'):
        node = node['inner'][0]
    return node if isinstance(node, dict) else {}


def constant_of(node):
    node = bare(node)
    if node.get('kind') == 'CXXBoolLiteralExpr':
        return bool(node.get('value'))
    if node.get('kind') == 'IntegerLiteral':
        return int(node.get('value', '0')) != 0
    return None


def truth(sense, values, changed):
    held = [None]
    for kind, name in sense or ():
        if kind == 'cut':
            held.append(values.get(name))
        elif kind == 'local':
            held[-1] = None if name in changed else held[-1]
        elif kind == 'not':
            held[-1] = None if held[-1] is None else not held[-1]
        else:
            sides, ends = [held.pop(), held.pop()], kind == 'or'
            held.append(ends if ends in sides else None if None in sides else not ends)
    return held[-1]


def entered(node):
    waiting = [(node, False)]
    while waiting:
        one, inside = waiting.pop()
        kind = one.get('kind')
        if kind == 'LabelStmt' or (not inside and kind in ('CaseStmt', 'DefaultStmt')):
            return True
        waiting += [(part, inside or kind == 'SwitchStmt') for part in one.get('inner', []) if isinstance(part, dict)]
    return False


def jumps(node):
    if node.get('kind') == 'CompoundStmt':
        node = next((one for one in reversed(node.get('inner', [])) if isinstance(one, dict)), {})
    return node.get('kind') in JUMPS


class Marks:
    def __init__(self, headers, written_in=lambda node: None):
        self.headers, self.names, self.values = set(headers), {}, {}
        self.held, self.needs = [], {}
        self.written_in, self.asks, self.locals, self.changed = written_in, {}, {}, set()

    def declared(self, node, path):
        if path not in self.headers:
            return
        inner = [one for one in node.get('inner', []) if isinstance(one, dict)]
        name = node.get('name')
        self.names[node.get('id')] = name
        self.values[name] = constant_of(inner[0]) if node.get('constexpr') and inner else VARIES

    def note_asked(self, node, path):
        if path in self.headers and node.get('type', {}).get('qualType') == CALLED:
            self.asks[node.get('id')] = path

    def watched(self, node):
        kind, inner = node.get('kind'), node.get('inner', [])
        if kind == 'VarDecl' and inner and not node.get('storageClass'):
            self.locals[node.get('id')] = self.sense(inner[0])
        elif inner and (kind == 'CompoundAssignOperator' or node.get('opcode') in WRITES.get(kind, ())):
            self.changed.add(bare(inner[0]).get('referencedDecl', {}).get('id'))

    def macro_sense(self, node):
        path, value = self.written_in(node), VARIES
        if node.get('kind') == 'CallExpr':
            path = self.asks.get(bare(node.get('inner', [{}])[0]).get('referencedDecl', {}).get('id'))
        elif path in self.headers:
            value = constant_of(node)
        if path not in self.headers or value is None:
            return None
        name = path + '()'
        self.values[name] = value if self.values.get(name, value) == value else VARIES
        return [('cut', name)]

    def named_sense(self, node):
        at = node.get('referencedDecl', {}).get('id')
        if self.names.get(at):
            return [('cut', self.names[at])]
        return [*self.locals[at], ('local', at)] if self.locals.get(at) else None

    def sense(self, node):
        steps, waiting, known = [], [node], False
        while waiting:
            one = bare(waiting.pop())
            sign = SIGNS.get((one.get('kind'), one.get('opcode')))
            if sign:
                steps.append((sign, None))
                waiting += one.get('inner', [])
                continue
            found = self.named_sense(one) if one.get('kind') == 'DeclRefExpr' else self.macro_sense(one) \
                if one.get('kind') in ('CallExpr', 'CXXBoolLiteralExpr') else None
            steps += reversed(found or [('cut', None)])
            known = known or bool(found)
        return steps[::-1] if known else None

    def arms(self, node, raw):
        kind = node.get('kind')
        if not self.names or not raw:
            return {}
        if kind == 'CompoundStmt':
            return self.after(raw)
        if kind == 'BinaryOperator' and node.get('opcode') in ('&&', '||'):
            at, arms = 0, {1: node['opcode'] == '&&'}
        elif kind in ARMS and not node.get('hasInit') and not node.get('hasVar'):
            at, arms = ARMS[kind]
        else:
            return {}
        sense = self.sense(raw[at]) if len(raw) > at else None
        inner = {arm: want for arm, want in arms.items() if sense and len(raw) > arm and raw[arm]}
        jumped = {arm for arm in inner if entered(raw[arm])}
        if kind == 'ForStmt' and jumped:
            return {}
        return {arm: [(sense, want)] for arm, want in inner.items() if arm not in jumped}

    def after(self, raw):
        found, held = {}, []
        for at, one in enumerate(raw):
            jumped = entered(one)
            held = [] if jumped else held
            found[at] = held
            inner = one.get('inner', [])
            if jumped or one.get('kind') != 'IfStmt' or one.get('hasInit') or one.get('hasVar') or len(inner) < 2:
                continue
            sense = self.sense(inner[0])
            if sense:
                held = held + [(sense, not way) for way, arm in ((True, 1), (False, 2))
                               if len(inner) > arm and jumps(inner[arm])]
        return found

    def keep(self, path, key, node=None):
        if key[0] == 'condition':
            sense = self.sense(node)
            sides = {side: self.held + [(sense, bool(side))] for side in (0, 1)}
        else:
            sides = {1: list(self.held)}
        self.needs.setdefault(path, {}).setdefault(key, []).append(sides)


def cut_values(trees):
    found, varies = {}, set()
    for marks, shipped in trees:
        for name, value in marks.values.items():
            if shipped:
                found.setdefault(name, set()).add(value)
            elif value == VARIES:
                varies.add(name)
    return {name: next(iter(values)) for name, values in found.items()
            if name in varies and len(values) == 1 and isinstance(next(iter(values)), bool)}


def left_out(trees):
    values, found = cut_values(trees), {}
    for marks, _ in trees:
        for path, table in marks.needs.items():
            for key, places in table.items():
                gone = {side for side in places[0]
                        if all(any(truth(sense, values, marks.changed) is (not want) for sense, want in sides[side])
                               for sides in places)}
                kept = found.setdefault(path, {})
                kept[key] = kept[key] & gone if key in kept else gone
    return values, {path: {key: sides for key, sides in table.items() if sides} for path, table in found.items()}
