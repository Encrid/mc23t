# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""condition_text finds each condition in a file of Slang, and writes the text in
which slangc counts each one.

slangc counts the left side of `&&` and `||`, and not the right one. It names
the place of a condition by an operator inside of it. So each condition gets a
test of its own in the copy, `((a) ? true : false)`, and the place of that `?`
is known. The value stays the same, and no line moves. The test of a statement
then stands at the first bracket, and says nothing new.

Text        The new text, and what each place of it is: a row of the report, or
            None for a place that another row counts already. owner is the
            place of the function. chosen says that an #if can leave it out.
Scan        1 function. A bracket is a range of its own.
Level       An open range. at is the next letter to read, and begun is where
            its last piece starts. inner is the bracket that is read now.
segment     A piece between 2 ends of an expression. Its operands are the
            conditions. A condition with no `&&` and no `||` is 1 operand.
decided     A condition that is the word true or false has no second way.
operand     A test that also gives a name takes no second test.
STRUCT      slangc writes a function that makes a struct, at the name of it.
            The file has no such code, so it is no row.
silent_cases
            A switch on the target has no way that a case can choose.
"""
import bisect
import dataclasses
import re

from instrumenting.branch_places import DECIDES
from syntax.c.c_source import closing
from syntax.slang.slang_source import ACCESSOR, CALLED, RUNS, SWITCH, SlangSource, parted

OPENS, WRAPPED = '((', ') ? true : false)'
TOKEN = re.compile(r'&&|\|\||::|<<=|>>=|[=!<>]=|[=?:;,(\[{]|\b(?:if|while|for|return|case|default|else|do)\b')
ENDS = ('=', '?', ':', ';', ',', 'return', 'else', 'do', '<<=', '>>=', 'case', 'default')
TESTS, SPLITS, LITERAL = ('if', 'while'), ('&&', '||'), ('true', 'false')
STRUCT = re.compile(r'\bstruct\s+(\w+)')
OPENED, CLOSED = re.compile(r'\s*#\s*if'), re.compile(r'\s*#\s*endif')


@dataclasses.dataclass
class Text:
    text: str
    places: dict
    decided: list


@dataclasses.dataclass
class Level:
    start: int
    at: int
    begun: int
    end: int
    tests: bool = False
    splits: list = dataclasses.field(default_factory=list)
    first: list | None = None
    asks: bool = False
    word: str = ''
    inner: tuple = ()


class Scan:
    def __init__(self, code, silent):
        self.code, self.silent = code, silent
        self.operands, self.known, self.decided = [], {}, []

    def trimmed(self, start, end):
        part = self.code[start:end]
        return start + len(part) - len(part.lstrip()), start + len(part.rstrip())

    def segment(self, start, end, splits):
        for left, right in zip([start] + [at + 2 for at in splits], splits + [end]) if splits else ():
            self.operand(left, right)
        self.known.update(dict.fromkeys(splits))

    def operand(self, start, end):
        start, end = self.trimmed(start, end)
        if self.code[start:end] in LITERAL:
            self.known[start] = None
            self.decided.append(start)
        elif start < end and not re.match(r'(?:let|var)\b', self.code[start:]):
            self.operands.append((start, end))

    def ended(self, start, end):
        at = start
        while at < end and self.code[at] != ';':
            at = closing(self.code, at) if self.code[at] in '([{' else at
            at += 1
        return at

    def levels(self, word, start, end):
        if word != 'for':
            return [Level(start, start, start, end, word in TESTS)]
        first = self.ended(start, end)
        second = self.ended(first + 1, end)
        return [Level(at, at, at, last, tests) for at, last, tests in (
            (second + 1, end, False), (first + 1, second, True), (start, first, False))]

    def scan(self, start, end):
        left = [Level(start, start, start, end)]
        while left:
            level = left[-1]
            if level.inner:
                self.closed(level, *level.inner)
            found = TOKEN.search(self.code, level.at, level.end)
            if not found:
                self.finished(left.pop())
            elif found.group() in '([{':
                close = closing(self.code, found.start())
                level.inner = found.group(), found.start(), close + 1
                left += self.levels(level.word, found.end(), close)
            else:
                self.token(level, found.group(), found.start(), found.end())

    def token(self, level, token, start, end):
        level.at, level.word = end, token
        if token in SPLITS:
            level.splits.append(start)
        elif token in ENDS:
            level.asks |= token == '?'
            self.ending(token, start, level.splits)
            level.first = level.splits if level.first is None else level.first
            self.cut(level, start)

    def closed(self, level, token, start, end):
        level.at, level.inner = end, ()
        if token == '{' or level.word in (*TESTS, 'for'):
            self.cut(level, start)
        level.word = token

    def cut(self, level, end):
        self.segment(level.begun, end, level.splits)
        level.begun, level.splits = level.at, []

    def finished(self, level):
        self.segment(level.begun, level.end, level.splits)
        splits = level.splits if level.first is None else level.first
        if level.tests and (level.asks or not splits) and self.code[level.start:level.end].strip():
            self.operand(level.start, level.end)

    def ending(self, token, at, splits):
        if token == '?':
            self.known[at] = None if splits else ('condition', at)
        elif token in ('case', 'default') and at not in self.silent:
            self.known[at] = ('case', at)


def silent_cases(code):
    found = set()
    for match in SWITCH.finditer(code):
        opened = code.find('{', match.end())
        at, end = opened + 1, closing(code, opened)
        while at < end:
            word = re.match(r'(?:case|default)\b', code[at:end])
            if word:
                found.add(at)
            at = closing(code, at) if code[at] in '([{' else at
            at += 1
    return found


def chosen_lines(directives):
    found, open_at = set(), []
    for line in sorted(directives):
        if OPENED.match(directives[line]):
            open_at.append(line)
        elif CLOSED.match(directives[line]) and open_at:
            found.update(range(open_at.pop(), line))
    return found


def name_places(source):
    for part in parted(source):
        if part.kind in RUNS and part.open_at:
            found = (ACCESSOR if part.kind == 'accessor' else CALLED).search(part.head)
            yield part, part.begun + found.start(1)


def counted_text(path, text):
    source = SlangSource(path, text)
    silent, operands, decided, owners = silent_cases(source.names), [], [], []
    known = {match.start(1): None for match in STRUCT.finditer(source.names)}
    for part, name in name_places(source):
        scan = Scan(source.code, silent)
        scan.scan(part.open_at + 1, part.end)
        known.update({name: ('function', name), **scan.known})
        operands, decided = operands + scan.operands, decided + scan.decided
        owners.append((name, part.open_at, part.end))
    return text_with_places(source, known, operands, decided, owners)


def text_with_places(source, known, operands, decided, owners):
    text, chosen = source.text, chosen_lines(source.directives)
    added = sorted([(start, 1, -end, start) for start, end in operands]
                   + [(end, 0, -start, start) for start, end in operands])
    out, last, moved, places = [], 0, [], {}
    lines = [0] + [at + 1 for at, letter in enumerate(text) if letter == '\n']

    def place(at):
        line = bisect.bisect_right(lines, at)
        return line, at - lines[line - 1] + 1

    def shift(at, spots):
        return sum(size for spot, size in spots if place(spot)[0] == place(at)[0])

    for at, opens, _, start in added:
        out.append(text[last:at])
        last = at
        line, column = place(at)
        if opens:
            places[line, column + shift(at, moved)] = None
        else:
            places[line, column + shift(at, moved) + WRAPPED.index('?')] = ('condition', start)
        out.append(OPENS if opens else WRAPPED)
        moved.append((at, len(out[-1])))
    for at, row in known.items():
        line, column = place(at)
        places[line, column + shift(at, [one for one in moved if one[0] <= at])] = row
    owner = {at: next((name for name, start, end in owners if start < at < end), at)
             for at in [*decided, *(row[1] for row in places.values() if row)]}

    def told(kind, at):
        line, column = place(at)
        return {'kind': kind, 'line': line, 'col': column, 'owner': place(owner[at]), 'chosen': line in chosen}
    return Text(''.join(out) + text[last:], {spot: row and told(*row) for spot, row in places.items()},
                [told(DECIDES, at) for at in decided])
