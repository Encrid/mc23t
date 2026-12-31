# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""pseudo_code checks each block with the tag pseudo. The guide of the documents
gives the form: src/guidelines/documentation_style.md, *Blocks of code*.

It is a small parser: 1 function reads 1 part of the grammar and gives the
place after it.

selected  A call has a name before its brackets, so the call of a method is no
          line of the form.
REFUSED   The texts that a reader of C could mistake, and the parts of the
          source of the form that no document needs.
BLOCKS    The first word of a block, and the word that ends it.
"""
import re

from checks.documents.simplified_english import blocks, documents
from core.arguments import arguments
from core.report import report

TYPES = {'INTEGER', 'REAL', 'CHAR', 'STRING', 'BOOLEAN', 'DATE', 'U8', 'U16', 'U32', 'U64', 'I8', 'I16', 'I32',
         'I64', 'F32', 'F64'}
BINARY = {'=', '<>', '<', '<=', '>', '>=', '+', '-', '*', '/', '&', 'DIV', 'MOD', 'AND', 'OR'}
BLOCKS = {'TYPE': {'ENDTYPE'}, 'IF': {'ELSE', 'ENDIF'}, 'ELSE': {'ENDIF'}, 'CASE': {'ENDCASE'}, 'FOR': set(),
          'WHILE': {'ENDWHILE'}, 'REPEAT': {'UNTIL'}, 'PROCEDURE': {'ENDPROCEDURE'}, 'FUNCTION': {'ENDFUNCTION'}}
CLOSERS = {'ENDTYPE', 'ELSE', 'ENDIF', 'ENDCASE', 'NEXT', 'ENDWHILE', 'UNTIL', 'ENDPROCEDURE', 'ENDFUNCTION'}
ALONE = {'ELSE', 'ENDIF', 'ENDTYPE', 'ENDCASE', 'ENDWHILE', 'REPEAT', 'ENDPROCEDURE', 'ENDFUNCTION'}
KEYWORDS = TYPES | BINARY | set(BLOCKS) | CLOSERS | {'DECLARE', 'CONSTANT', 'THEN', 'OF', 'OTHERWISE', 'TO', 'STEP',
                                                     'RETURNS', 'CALL', 'RETURN', 'BYREF', 'BYVAL', 'NOT', 'TRUE',
                                                     'FALSE', 'ARRAY'}
REFUSED = dict({'//': 'comments', '\u2190': 'the arrow of the guide: write <-', ':=': ':=, write <-',
                'INPUT': 'input and output', 'OUTPUT': 'input and output'},
               **dict.fromkeys(('OPENFILE', 'READFILE', 'WRITEFILE', 'CLOSEFILE', 'SEEK', 'GETRECORD', 'PUTRECORD',
                                'EOF'), 'file handling'),
               **dict.fromkeys(('CLASS', 'ENDCLASS', 'INHERITS', 'NEW', 'SUPER', 'PUBLIC', 'PRIVATE'),
                               'classes and objects'))
TOKEN = re.compile(r'\d+(?:\.\d+)?|"[^"]*"|\'[^\']\'|[A-Za-z]\w*|<-|<>|<=|>=|:=|//|\S', re.A)
NAME = re.compile(r'[A-Za-z]\w*', re.A)
LITERAL = re.compile(r'\d+(?:\.\d+)?|"[^"]*"|\'[^\']\'|TRUE|FALSE')
GROUP, GIVEN, PLACE = ('group', ')'), ('given', ')'), ('place', ']')


def at(t, i):
    return t[i] if i < len(t) else ''


def need(holds, i):
    if not holds:
        raise ValueError
    return i


def need_whole(end, t):
    if end != len(t):
        raise ValueError


def want(t, i, token):
    return need(at(t, i) == token, i + 1)


def read_name(t, i):
    return need(NAME.fullmatch(at(t, i)) and at(t, i) not in KEYWORDS, i + 1)


def read_list(t, i, item, end):
    i = item(t, i)
    while at(t, i) == ',':
        i = item(t, i + 1)
    return want(t, i, end)


def operand(t, i, opened):
    while at(t, i) in ('-', 'NOT'):
        i += 1
    if at(t, i) == '(':
        opened.append(GROUP)
        return i + 1, False, True
    if LITERAL.fullmatch(at(t, i)):
        return i + 1, False, False
    i = read_name(t, i)
    if at(t, i) != '(' or at(t, i + 1) == ')':
        return i + 2 * (at(t, i) == '('), True, False
    opened.append(GIVEN)
    return i + 1, False, True


def selected(t, i):
    while at(t, i) in ('.', '['):
        i = read_name(t, i + 1) if at(t, i) == '.' else read_list(t, i + 1, expression, ']')
    return i


def expression(t, i):
    opened, selects, starts = [], False, True
    while starts or opened or at(t, i) in BINARY or selects and at(t, i) in ('.', '['):
        if starts:
            i, selects, starts = operand(t, i, opened)
        elif selects and at(t, i) == '.':
            i = read_name(t, i + 1)
        elif selects and at(t, i) == '[':
            opened.append(PLACE)
            i, starts = i + 1, True
        elif at(t, i) in BINARY or at(t, i) == ',' and opened[-1] != GROUP:
            i, starts = i + 1, True
        else:
            selects = opened[-1] != GROUP
            i = want(t, i, opened.pop()[1])
    return i


def read_type(t, i):
    while at(t, i) == 'ARRAY':
        i = want(t, read_list(t, want(t, i + 1, '['), bounds, ']'), 'OF')
    return i + 1 if at(t, i) in TYPES else read_name(t, need(at(t, i).upper() not in TYPES, i))


def bounds(t, i):
    return expression(t, want(t, expression(t, i), ':'))


def parameter(t, i):
    if at(t, i) in ('BYREF', 'BYVAL'):
        i += 1
    return read_type(t, want(t, read_name(t, i), ':'))


def statement(t):
    head = at(t, 0)
    if head == 'DECLARE':
        return read_type(t, want(t, read_name(t, 1), ':'))
    if head == 'CONSTANT':
        i = want(t, read_name(t, 1), '=')
        if at(t, i) == '-':
            i += 1
        return need(LITERAL.fullmatch(at(t, i)), i + 1)
    if head in ('TYPE', 'NEXT'):
        return read_name(t, 1)
    if head == 'IF':
        return want(t, expression(t, 1), 'THEN')
    if head in ('WHILE', 'UNTIL', 'RETURN'):
        return expression(t, 1)
    if head == 'CASE':
        return selected(t, read_name(t, want(t, 1, 'OF')))
    if head == 'FOR':
        i = expression(t, want(t, expression(t, want(t, read_name(t, 1), '<-')), 'TO'))
        return expression(t, i + 1) if at(t, i) == 'STEP' else i
    if head in ('PROCEDURE', 'FUNCTION', 'CALL'):
        i = want(t, read_name(t, 1), '(')
        i = i + 1 if at(t, i) == ')' else read_list(t, i, expression if head == 'CALL' else parameter, ')')
        return read_type(t, want(t, i, 'RETURNS')) if head == 'FUNCTION' else i
    if head in ALONE:
        return 1
    return expression(t, want(t, selected(t, read_name(t, 0)), '<-'))


def clause(t):
    i = 1 if at(t, 0) == 'OTHERWISE' else expression(t, 0)
    if at(t, i) == 'TO':
        i = expression(t, i + 1)
    i = want(t, i, ':')
    return need(at(t, i) not in KEYWORDS - {'CALL', 'RETURN'}, i) + statement(t[i:])


def block_faults(lines, first):
    found, stack = [], [['none', set(), 0]]
    for n, line in enumerate(lines, first):
        t = TOKEN.findall(line)
        refused = [token for token in t if token in REFUSED]
        if refused:
            found.append((n, 'the profile refuses ' + REFUSED[refused[0]]))
            continue
        if not t:
            continue
        head, top = t[0], stack[-1]
        level = max(len(stack) - 1 - (head in CLOSERS), 0)
        indent = len(line) - len(line.lstrip(' '))
        if indent != 3 * level:
            found.append((n, 'indented by %d, and its level needs %d' % (indent, 3 * level)))
        try:
            if top[0] == 'TYPE' and head not in ('DECLARE', 'ENDTYPE'):
                found.append((n, 'a TYPE holds only DECLARE lines'))
            elif top[0] == 'CASE' and head != 'ENDCASE':
                if 'OTHERWISE' in top[1]:
                    found.append((n, 'a clause after OTHERWISE'))
                need_whole(clause(t), t)
                if head == 'OTHERWISE':
                    top[1] = {'ENDCASE', 'OTHERWISE'}
            else:
                need_whole(statement(t), t)
        except ValueError:
            lower = [word for word in t if word != word.upper() and word.upper() in KEYWORDS]
            found.append((n,
                          'the keyword %s is not in upper case' % lower[0] if lower else 'not a line of the profile'))
        if head in CLOSERS:
            key = ' '.join(t[:2]) if head == 'NEXT' else head
            if key in top[1]:
                del stack[-1]
            else:
                found.append((n, '%s does not match the open block: %s' % (key, top[0])))
        if head in BLOCKS:
            stack.append([head, {'NEXT ' + at(t, 1)} if head == 'FOR' else BLOCKS[head], n])
    return found + [(n, '%s is not closed' % word) for word, _, n in stack[1:]]


def main():
    root = arguments().root
    read = documents(root)
    found = [(path, n, what) for path, lines in read for start, end, tag in blocks(lines) if tag == 'pseudo'
             for n, what in block_faults(lines[start + 1:end], start + 2)]
    report(['%s:%d: %s' % fault for fault in sorted(found)], len(read))
