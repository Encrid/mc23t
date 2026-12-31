# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""bit_operators finds each number with a sign at a bit operator of 1 syntax
tree, in C and in C++.

BITS        An operator of a class in C++ is a call, so it is none of these.
SAME        A node that has the number of its last part. The compiler makes an
            int of each small number, and here the written type counts.
GROWS       At the left of these, the int that the compiler makes counts. The
            result of a small number can be negative there, or too large.
UNSIGNED    Words of a type with no sign. `char` has a sign only on some
            processors, so it is not here.
DEPENDENT   A template has no type here. Each copy of it has one.
WORDS       C++ has a second name for most of these operators.
NEAR        The bytes before a number in which its operator stands. Comments
            can be between them.
Numbers     The values of the constants and the types of the enumerations, by
            the id and by the name. A precompiled header has other ids.
WIDTHS      The bits of each type. 0 is a truth value. The processor and the
            system decide those of `long` and of `wchar_t`.
WIDE_LONG   A long has 64 bits on a processor of 64 bits, but not on Windows.
in_type     Python counts with no limit, and C counts in a type. So each step
            brings its number into the type of its node. A cast and a number
            with no sign wrap. Any other number that does not fit has no
            value, since C does not define it.
quotient    Python rounds down, and C rounds to 0.
of_enum     2 enumerations of different classes can have 1 name. So a type with
            no full name counts only if all of them agree.
read_parts  The answers of a node come from those of its parts. So the parts go
            first, and also the value of each constant that a node names.
has_sign    A bit operator of ours with such a number is a fault at its own
            place. So its result is no such number at the next operator.
written_at  Where our code writes the operator, or nothing for one in a macro
            of others. clang tells only the places of the 2 sides. A macro in a
            macro hides which of them wrote the operator, so it must stand in
            the text beside a side.
"""
import operator
import re

from syntax.c.syntax_tree import VALUES, children, enum_values, inner_scope, project_path, written_number

PAIRS = ('&', '|', '^', '<<', '>>')
BITS = {'UnaryOperator': ('~',), 'BinaryOperator': PAIRS, 'CompoundAssignOperator': tuple(one + '=' for one in PAIRS)}
TRUTHS = ('<', '>', '<=', '>=', '==', '!=', '&&', '||', '!')
SIDES = {(True, False): 'before', (False, True): 'after', (True, True): 'on both sides of'}
SAME = ('ImplicitCastExpr', 'ParenExpr', 'ConstantExpr', 'ExprWithCleanups', 'MaterializeTemporaryExpr',
        'SubstNonTypeTemplateParmExpr')
WRITTEN = ('IntegerLiteral', 'CharacterLiteral', 'CXXBoolLiteralExpr', 'ConstantExpr')
CASTS = SAME + ('CStyleCastExpr', 'CXXStaticCastExpr', 'CXXFunctionalCastExpr', 'InitListExpr')
UNSIGNED = re.compile(r'\b(?:unsigned|bool|_Bool|char8_t|char16_t|char32_t)\b')
NUMBER = re.compile(r'\b(?:unsigned|int|char|short|long(?! double)|bool|_Bool|_BitInt|__int128|wchar_t'
                    r'|char(?:8|16|32)_t)\b')
DEPENDENT = '<dependent type>'
UNNAMED = re.compile(r'\((?:unnamed|anonymous) enum')
CONSTANT = re.compile(r'const (?!volatile )')
UNSCOPED = re.compile(r'^(?:const |volatile |enum )+')
CHARACTERS = 256
GROWS = ('<<', '<<=', '~')
WIDTHS = {'bool': 0, '_Bool': 0, 'char': 8, 'char8_t': 8, 'short': 16, 'char16_t': 16, 'int': 32, 'char32_t': 32,
          'long long': 64, '__int128': 128}
WIDE_LONG = re.compile(r'(?!.*(?:windows|uefi|x32|_32))[^-]*(?:64|s390x)')
WORDS_BESIDE = re.compile(r'\b(?:const|volatile|signed|unsigned)\b')
BIT_INT = re.compile(r'_BitInt\((\d+)\)')
SHIFTS, DIVISIONS = ('<<', '>>'), ('/', '%')
NEAR = 4096
WORDS = {'&': 'bitand', '|': 'bitor', '^': 'xor', '~': 'compl', '&=': 'and_eq', '|=': 'or_eq', '^=': 'xor_eq'}
BETWEEN = rb'(?:\s|\\\r?\n|/\*(?:(?!\*/)[\s\S])*\*/|//[^\n]*\n)*'


def kind_of(node):
    kind = node.get('type', {})
    return kind.get('desugaredQualType', kind.get('qualType', ''))


def quotient(left, right):
    return abs(left) // abs(right) * (1 if (left < 0) == (right < 0) else -1)


def remainder(left, right):
    return left - right * quotient(left, right)


CALCULATED = {'+': operator.add, '-': operator.sub, '*': operator.mul, '/': quotient, '%': remainder,
              '&': operator.and_, '|': operator.or_, '^': operator.xor, '<<': operator.lshift, '>>': operator.rshift}
CHANGED = {'-': operator.neg, '+': operator.pos, '~': operator.invert}


def last_name(kind):
    return '' if UNNAMED.search(kind) else kind.rpartition(' ')[2].rpartition('::')[2]


def enum_kind(numbers):
    low, high = min(numbers, default=0), max(numbers, default=0)
    kind = 'int' if -1 << 31 <= low and high < 1 << (31 if low < 0 else 32) else 'long long'
    return kind if low < 0 else 'unsigned ' + kind


class Numbers:
    def __init__(self, root, tree):
        self.root, self.known, self.starts, self.enums, self.named, self.texts = root, {}, {}, {}, {}, {}
        self.values, self.signed = {}, {}
        self.widths = dict(WIDTHS, long=64 if WIDE_LONG.match(tree['triple']) else 32,
                           wchar_t=16 if 'windows' in tree['triple'] else 32)
        self.read(tree)

    def read(self, tree):
        left = [(tree, '')]
        while left:
            node, scope = left.pop()
            if node['kind'] in (VALUES, 'EnumDecl'):
                self.read_enum(node, node.get('scope', scope) + node.get('name', ''),
                               node['values'] if node['kind'] == VALUES else enum_values(node))
            elif node['kind'] == 'VarDecl' and CONSTANT.match(kind_of(node)):
                self.starts[node['id']] = next((one for one in children(node)
                                               if not one['kind'].endswith('Attr')), None)
            inner = inner_scope(node, scope)
            left += [(one, inner) for one in reversed(children(node))]

    def read_enum(self, node, name, values):
        kind = kind_of({'type': node.get('fixedUnderlyingType', {})}) \
            or enum_kind([value or 0 for _, value in values.values()])
        self.enums.setdefault(last_name(name), {})[name] = kind
        for key, (one, value) in values.items():
            self.known[key] = value
            self.named.setdefault(one, {})[name] = value

    def of_enum(self, table, last, kind):
        kinds = table.get(last, {})
        name = UNSCOPED.sub('', kind.replace('(anonymous namespace)::', ''))
        same = set(kinds.values())
        return kinds[name] if name in kinds else same.pop() if len(same) == 1 else None

    def width(self, kind):
        name = ' '.join(WORDS_BESIDE.sub(' ', kind).split())
        sized = BIT_INT.fullmatch(name)
        return int(sized[1]) if sized else self.widths.get(name)

    def in_type(self, value, kind, wraps=False):
        bits = self.width(kind)
        if not bits:
            return None if bits is None else int(value != 0)
        low = 0 if UNSIGNED.search(kind) else -1 << (bits - 1)
        cut = (value - low) % (1 << bits) + low
        return cut if wraps or low == 0 or cut == value else None

    def value(self, node):
        name, parts, kind = node['kind'], children(node), self.number(node, '')
        if name == 'DeclRefExpr':
            to = node.get('referencedDecl', {})
            return self.known[to.get('id')] if to.get('id') in self.known else self.started(to)
        written = written_number(node) if name in WRITTEN else None
        if name == 'CharacterLiteral':
            return self.in_type(written, 'char' if kind in ('char', 'int') and written < CHARACTERS else kind, True)
        if written is not None:
            return written
        if name in CASTS and parts:
            value = self.values[id(parts[-1])]
            same = value is None or (name in SAME and self.width(kind) is None)
            return value if same else self.in_type(value, kind, True)
        if name not in BITS or node['opcode'] not in (CHANGED if len(parts) == 1 else CALCULATED):
            return None
        values = [self.values[id(part)] for part in parts]
        return None if None in values else self.calculated(node['opcode'], values, kind)

    def calculated(self, name, values, kind):
        if len(values) == 1:
            return self.in_type(CHANGED[name](*values), kind)
        left, right = values
        if name in SHIFTS and not 0 <= right < (self.width(kind) or 0):
            return None
        if name in DIVISIONS and (not right or self.in_type(quotient(left, right), kind) is None):
            return None
        return self.in_type(CALCULATED[name](left, right), kind)

    def started(self, to):
        if to.get('kind') == 'EnumConstantDecl':
            return self.of_enum(self.named, to['name'], kind_of(to))
        return self.values.get(id(self.starts.get(to.get('id'))))

    def parts_first(self, top):
        left, seen = [(top, False)], set()
        while left:
            node, is_open = left.pop()
            if is_open:
                yield node
            elif id(node) not in self.signed and id(node) not in seen:
                seen.add(id(node))
                start = self.starts.get(node.get('referencedDecl', {}).get('id'))
                left += [(node, True), *((one, False) for one in children(node)), *([(start, False)] if start else [])]

    def read_parts(self, top):
        for node in self.parts_first(top):
            self.values[id(node)] = self.value(node)
            self.signed[id(node)] = self.has_sign(node)

    def plain(self, node):
        kind = self.number(node, '')
        while node['kind'] in SAME and children(node):
            node = children(node)[-1]
            kind = self.number(node, kind)
        return node, kind

    def number(self, node, around):
        kind = kind_of(node)
        return kind if NUMBER.search(kind) else self.of_enum(self.enums, last_name(kind), kind) or around

    def has_sign(self, node):
        node, kind = self.plain(node)
        parts = children(node)
        if node.get('opcode') in BITS.get(node['kind'], ()):
            return any(self.signs(node)) and not self.written_at(node)[0]
        if UNSIGNED.search(kind) or node.get('opcode') in TRUTHS:
            return False
        value = self.values[id(node)]
        if value is not None:
            return value < 0
        return node['kind'] != 'ConditionalOperator' or any(self.signed[id(part)] for part in parts[1:])

    def signs(self, node):
        parts, name = children(node), node['opcode']
        if name not in GROWS:
            return [self.signed[id(part)] for part in parts]
        kind = kind_of({'type': node.get('computeLHSType', parts[0]['type'])})
        value = self.values[id(node)]
        first = not UNSIGNED.search(kind) and (value is None or value < 0)
        return [first] + [self.signed[id(part)] for part in parts[1:]]

    def written_at(self, node):
        parts, op = children(node), node['opcode']
        name = b'(%s)' % '|'.join([re.escape(op), *filter(None, [WORDS.get(op)])]).encode()
        first, last = parts[0]['range']['end'], parts[-1]['range']['begin']
        places = [(last, None)] if 'spellingLoc' not in last else [(last['spellingLoc'], None)]
        if len(parts) == 2:
            places.append((first.get('spellingLoc', first), 'tokLen'))
        uses = [side['expansionLoc'].get('offset') for side in (first, last) if 'spellingLoc' in side]
        if 'spellingLoc' in last and (len(parts) == 1 or len(set(uses)) == len(uses)):
            places.append((last['expansionLoc'], None))
        for side, length in places:
            path = project_path(side, self.root)
            at = path and self.beside(path, side.get('offset', 0), side[length] if length else None, name)
            if at is not None:
                return path, at
        return None, 0

    def beside(self, path, at, length, name):
        if path not in self.texts:
            self.texts[path] = (self.root / path).read_bytes()
        text = self.texts[path]
        if length is not None:
            found = re.compile(BETWEEN + name).match(text, at + length)
        else:
            found = re.compile(name + BETWEEN + b'$').search(text[:at], max(0, at - NEAR))
        return found.start(1) if found else None


def signed_bits_in(root, _, tree):
    numbers, left, found = Numbers(root, tree), [tree], set()
    while left:
        node = left.pop()
        parts, name = children(node), node.get('opcode')
        if name in BITS.get(node['kind'], ()) and kind_of(node) != DEPENDENT:
            numbers.read_parts(node)
            signed = numbers.signs(node)
            path, at = numbers.written_at(node) if any(signed) else (None, 0)
            if path:
                where = 'after' if len(parts) == 1 else SIDES[tuple(signed)]
                found.add((path, at, "a number with a sign stands %s '%s'" % (where, name)))
        left += reversed(parts)
    return sorted(found)
