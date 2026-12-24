# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import checks
import rules

TOOL, CHECK = '.toolchain/tools/pseudo.py', '.toolchain/tools/check.py'
CUTS = {'no-refused': (TOOL, '        if refused:', '        if False:'),
        'last-refused': (TOOL, 'REFUSED[refused[0]]', 'REFUSED[refused[-1]]'),
        'comments': (TOOL, "'//': 'comments', ", ''),
        'arrow': (TOOL, r"'\u2190': 'the arrow of the guide: write <-', ", ''),
        'assign': (TOOL, "':=': ':=, write <-',", ''),
        'input': (TOOL, "'INPUT': 'input and output', ", ''),
        'output': (TOOL, ", 'OUTPUT': 'input and output'", ''),
        'files': (TOOL, "('OPENFILE', 'READFILE',", "('READFILE',"),
        'classes': (TOOL, "('CLASS', 'ENDCLASS',", "('ENDCLASS',"),
        'texts': (TOOL, """|"[^"]*"|\\'[^\\']\\'|[A-Za-z]""", '|[A-Za-z]'),
        'no-indent': (TOOL, 'if indent != 3 * level:', 'if False:'),
        'end-inside': (TOOL, 'len(stack) - 1 - (head in CLOSERS)', 'len(stack) - 1'),
        'any-line': (TOOL, 'raise ValueError', 'pass'),
        'no-case': (TOOL, "'the keyword %s is not in upper case' % lower[0] if lower else ", ''),
        'lower-type': (TOOL, 'need(at(t, i).upper() not in TYPES, i)', 'i'),
        'keyword-name': (TOOL, ' and at(t, i) not in KEYWORDS, i + 1', ', i + 1'),
        'more-words': (TOOL, 'need(statement(t) == len(t), 0)', 'statement(t)'),
        'more-clause': (TOOL, 'need(clause(t) == len(t), 0)', 'clause(t)'),
        'type-holds': (TOOL, "if top[0] == 'TYPE' and head not in ('DECLARE', 'ENDTYPE'):", 'if False:'),
        'after-otherwise': (TOOL, "                if 'OTHERWISE' in top[1]:", '                if False:'),
        'any-end': (TOOL, 'if key in top[1]:', 'if top[1]:'),
        'any-next': (TOOL, "{'NEXT ' + at(t, 1)} if head == 'FOR'", "{'NEXT x', 'NEXT i', 'NEXT other'} if head == 'FOR'"),
        'no-close': (TOOL, " + [(n, '%s is not closed' % word) for word, _, n in stack[1:]]", ''),
        'no-else': (TOOL, "'IF': {'ELSE', 'ENDIF'}", "'IF': {'ENDIF'}"),
        'no-negative': (TOOL, "        if at(t, i) == '-':", '        if False:'),
        'no-step': (TOOL, "if at(t, i) == 'STEP' else i", "if False else i"),
        'no-by': (TOOL, "in ('BYREF', 'BYVAL')", "in ('BYVAL',)"),
        'no-array': (TOOL, "if at(t, i) == 'ARRAY':", 'if False:'),
        'no-range': (TOOL, "    if at(t, i) == 'TO':\n        i = expression(t, i + 1)\n", ''),
        'no-clause-call': (TOOL, "KEYWORDS - {'CALL', 'RETURN'}", 'KEYWORDS'),
        'any-clause': (TOOL, "need(at(t, i) not in KEYWORDS - {'CALL', 'RETURN'}, i)", 'i'),
        'no-word-operator': (TOOL, ", 'DIV', 'MOD', 'AND', 'OR'}", '}'),
        'no-field': (TOOL, "in ('.', '[')", "in ('[',)"),
        'no-empty-call': (TOOL, "i + 2 if at(t, i + 1) == ')' else ", ''),
        'each-tag': (TOOL, "if tag == 'pseudo'", 'if tag'),
        'line-before': (TOOL, 'start + 2)', 'start + 1)'),
        'no-order': (TOOL, 'in sorted(found)]', 'in found]'),
        'not-in-check': (CHECK, "'pseudo', ", '')}
NAMES, FORM = ('x', 'i', 'count', 'Item', 'total2', 'Mod_x'), 'not a line of the profile'
REFUSED = (('// a note', 'comments'), ('x <- 1 // a note', 'comments'), ('x \u2190 1', 'the arrow of the guide: write <-'),
           ('x := 1', ':=, write <-'), ('INPUT x', 'input and output'), ('OUTPUT x', 'input and output'),
           ('OPENFILE "a" // READ', 'file handling'), ('CLASS Item', 'classes and objects'))
SPOILED = (('declare x : INTEGER', 'the keyword declare is not in upper case', 'a keyword in lower case'),
           ('x <- 7 mod 2', 'the keyword mod is not in upper case', 'a keyword in lower case'),
           ('DECLARE x : Integer', 'the keyword Integer is not in upper case', 'a type in lower case'),
           ('x + 1', FORM, 'a line of no form'), ('x <- 1 2', FORM, 'a line with more words'),
           ('DECLARE THEN : REAL', FORM, 'a keyword as a name'), ('x <- (1 + 2', FORM, 'a line of no form'),
           ('CONSTANT Most = x', FORM, 'a line of no form'), ('CALL Show(1,)', FORM, 'a line of no form'))
ENDS = {'IF': 'ENDWHILE', 'WHILE': 'ENDIF', 'none': 'ENDPROCEDURE', 'ELSE': 'ENDWHILE', 'REPEAT': 'ENDTYPE', 'FOR': 'UNTIL x',
        'PROCEDURE': 'ENDFUNCTION', 'FUNCTION': 'ENDPROCEDURE'}


class Block:
    # The lines of 1 fenced block and the faults that the profile gives them, each with the index of its line.
    def __init__(self, draw, reached, spoil):
        self.draw, self.reached, self.spoil, self.lines, self.faults = draw, reached, spoil, [], []

    def pick(self, items):
        return rules.pick(self.draw, items)

    def value(self, depth=0):
        kind = next(self.draw) % (10 if depth < 2 else 4)
        name = self.pick(NAMES)
        if kind == 9:
            self.reached.append('a word as an operator')
        return {0: '12', 1: name, 2: '3.5', 3: self.pick(("'c'", '"a // b"', 'TRUE')), 4: '-' + name, 5: 'NOT (%s = 1)' % name,
                6: name + '()', 7: '%s.field[%s]' % (name, '1' if depth else self.value(1)),
                8: 'Sum(%s, 2)' % name}.get(kind) or '%s %s %s' % (
                    self.value(depth + 1), self.pick(('DIV', 'MOD', 'AND', 'OR', '<>', '&', '<=')), self.value(depth + 1))

    def kind(self):
        return self.pick(('INTEGER', 'STRING', 'U8', 'Item', 'ARRAY[1:4] OF REAL', 'ARRAY[1:x, 0:9] OF Item'))

    def put(self, text, level, fault=None, reach=None):
        spaces = 3 * level
        if self.spoil and next(self.draw) % 12 == 0:
            spaces += self.pick((-1, 1, 3)) if spaces else 2
            self.faults.append((len(self.lines), 'indented by %d, and its level needs %d' % (spaces, 3 * level)))
            self.reached.append('a line with a wrong indentation')
        if fault:
            self.faults.append((len(self.lines), fault))
        self.reached += [reach] * bool(reach)
        self.lines.append(' ' * spaces + text)

    def broken(self, level, inside):
        # A line that breaks the profile and opens and closes nothing, so the lines after it keep their level.
        kind = next(self.draw) % 4
        if kind == 0:
            text, what = self.pick(REFUSED)
            self.lines.append(' ' * (next(self.draw) % 5) + text)
            self.faults.append((len(self.lines) - 1, 'the profile refuses ' + what))
            self.reached.append('a refused word: ' + (':=' if ':=' in what else what.split(':')[0]))
        elif kind == 1 and inside in ENDS:
            text = ENDS[inside]
            self.put(text, max(level - 1, 0), '%s does not match the open block: %s' % (text.split()[0], inside),
                     'an end of another block' if level else 'an end with no block')
        elif inside not in ('TYPE', 'CASE'):
            text, fault, reach = self.pick(SPOILED)
            self.put(text, level, fault, reach)

    def simple(self, level):
        name = self.pick(NAMES)
        kind = next(self.draw) % 6
        text = {0: 'DECLARE %s : %s' % (name, self.kind()), 1: 'CONSTANT Most = %s4' % self.pick(('', '-')),
                2: 'CALL Show(%s)' % self.pick(('', self.value())), 3: 'RETURN ' + self.value(),
                4: '%s <- %s' % (name, self.value()), 5: '%s.next[2] <- %s' % (name, self.value())}[kind]
        self.put(text, level, None, {0: 'a declaration', 1: 'a constant', 2: 'a call'}.get(kind, 'an assignment'))

    def body(self, level, inside):
        for _ in range(1 + next(self.draw) % 3):
            if self.spoil and next(self.draw) % 4 == 0:
                self.broken(level, inside)
            if level < 3 and next(self.draw) % 3 == 0:
                self.nested(level)
            else:
                self.simple(level)

    def nested(self, level, close=True):
        kind = self.pick(('IF', 'WHILE', 'REPEAT', 'FOR', 'PROCEDURE', 'FUNCTION', 'TYPE', 'CASE'))
        name, given = self.pick(('x', 'i')), self.pick(('', 'BYREF a : INTEGER', 'BYVAL a : Item, b : REAL'))
        step, at = self.pick(('', ' STEP 2')), len(self.lines)
        head = {'IF': 'IF %s THEN' % self.value(), 'WHILE': 'WHILE ' + self.value(), 'REPEAT': 'REPEAT',
                'FOR': 'FOR %s <- 1 TO %s%s' % (name, self.value(), step), 'PROCEDURE': 'PROCEDURE Show(%s)' % given,
                'FUNCTION': 'FUNCTION Sum(%s) RETURNS %s' % (given, self.kind()), 'TYPE': 'TYPE Item',
                'CASE': 'CASE OF ' + self.pick(('x', 'x.kind'))}[kind]
        self.put(head, level, None, 'a block of ' + kind)
        last = self.inside(kind, level + 1, name)
        end = {'REPEAT': 'UNTIL ' + self.value(), 'FOR': 'NEXT ' + name}.get(kind, 'END' + kind)
        if close:
            self.put(end, level)
        else:
            self.faults.append((at if last == kind else last, '%s is not closed' % (kind if last == kind else 'ELSE')))
            self.reached.append('a block that is not closed')

    def inside(self, kind, level, name):
        if kind == 'TYPE':
            for _ in range(1 + next(self.draw) % 2):
                self.put('DECLARE field : ' + self.kind(), level)
                if self.spoil and next(self.draw) % 3 == 0:
                    self.put('x <- 1', level, 'a TYPE holds only DECLARE lines', 'a TYPE with an assignment')
        elif kind == 'CASE':
            self.clauses(level)
        else:
            self.body(level, kind)
        if kind == 'FOR' and self.spoil and next(self.draw) % 2:
            self.put('NEXT other', level - 1, 'NEXT other does not match the open block: FOR', 'a NEXT of another name')
        if kind == 'IF' and next(self.draw) % 2:
            self.put('ELSE', level - 1, None, 'an ELSE')
            at = len(self.lines) - 1
            self.body(level, 'ELSE')
            return at
        return kind

    def clauses(self, level):
        for _ in range(1 + next(self.draw) % 3):
            label = self.pick(('1', '1 TO 5', "'a'", '-3'))
            self.put('%s: %s' % (label, self.pick(('x <- 1', 'CALL Show(1)', 'RETURN x'))), level, None, 'a clause')
        if self.spoil and next(self.draw) % 2:
            text = self.pick(('2: x <- 1 2', '2: DECLARE x : REAL', '2 x <- 1'))
            self.put(text, level, FORM, 'a clause of no form')
        if next(self.draw) % 2:
            self.put('OTHERWISE: x <- 0', level)
            if self.spoil and next(self.draw) % 2:
                self.put('3: x <- 1', level, 'a clause after OTHERWISE', 'a clause after OTHERWISE')


def document(draw, reached, spoil):
    text, faults = ['# a', ''], []
    for _ in range(1 + next(draw) % 3):
        tag = rules.pick(draw, ('pseudo', 'pseudo', 'pseudo', 'text', ''))
        block = Block(draw, reached, spoil)
        block.body(0, 'none')
        if spoil and next(draw) % 2:
            block.nested(0, False)
        first = len(text) + 2
        text += ['```' + tag] + block.lines + ['```', '', 'A line.', '']
        if tag == 'pseudo':
            faults += [(first + at, what) for at, what in block.faults]
        else:
            reached += ['a block of another tag'] * bool(block.faults)
    return '\n'.join(text), faults


def project(draw, number):
    files, faults, reached = {}, [], []
    for path in ('readme.md', 'docs/a.md', '.toolchain/docs/b.md'):
        if next(draw) % 3:
            files[path], found = document(draw, reached, number % 4 != 0)
            faults += [(path,) + one for one in found]
    reached.append('a project with %s' % ('faults' if faults else 'no fault'))
    return files, checks.reported(['%s:%d: %s' % one for one in sorted(faults)], len(files)), reached


if __name__ == '__main__':
    checks.main('pseudo', project, CUTS)
