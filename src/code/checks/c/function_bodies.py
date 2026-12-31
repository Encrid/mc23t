# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""function_bodies checks what stands inside of a function: its length, its
levels, its loops, its lines and its assertions.

Walk              Goes through the text 1 time, and knows the block of each
                  statement. An else if is no new level.
is_endless        It refuses a loop that states no end. That a stated end is
                  reached, only a person can tell. The syntax tree shows it in
                  C and C++, so this reads only macros and the shaders.
check_assertions  An assertion that changes a value does so only in the build
                  that keeps it, so the 2 builds differ.
REQUIRE           A joined condition hides which part was false.
nested_ternary    A `?` that belongs to a part of another one. 2 arguments of a
                  call can each have their own.
"""
import re

from checks.c.declarations import check_parameters, is_callback
from core.text_splitting import split_top
from syntax.c.c_source import (ASSIGNS, CONTROL, DECLARES, SNAKE, UPPER, closing, constant_in, outer, tokens_of,
                               top_level)

ENDLESS = 'a loop with no condition that can change'
CONSTANT, NAME = re.compile(r'\b(?:true|false|nullptr|\d[\w.]*)\b'), re.compile(r'[A-Za-z_]')
ASSERTION = re.compile(r'\b(?:assert|static_assert|(?:[a-z]\w*_)?require)\s*\(')
BRACES = re.compile(r'\{(?:[^{}]|\{[^{}]*\})*\}')
STEPS = re.compile(r'\+\+|--')
REQUIRE = re.compile(r'\b(?:[a-z]\w*_)?require\s*\(')


def nested_ternary(text):
    levels, held = [False], [False]
    for one in text:
        if one in '([{':
            levels.append(False)
            held.append(False)
        elif one in ')]}' and len(levels) > 1:
            inner = levels.pop() | held.pop()
            if inner and levels[-1]:
                return True
            held[-1] |= inner
        elif one in ',;':
            levels[-1] = held[-1] = False
        elif one == '?':
            if levels[-1] or held[-1]:
                return True
            levels[-1] = True
    return False


def without_brackets(text):
    while text.startswith('(') and closing(text, 0) == len(text) - 1:
        text = text[1:-1].strip()
    return text


def blank_lines(src, first, last):
    return [n for n in range(first, last + 1) if not src.lines[n - 1].strip()]


def is_endless(kind, head):
    parts = split_top(without_brackets(head.strip()), ';')
    condition = without_brackets(parts[0 if kind == 'while' else 1 % len(parts)].strip())
    return kind in ('for', 'while') and condition not in ('0', 'false') \
        and not NAME.search(CONSTANT.sub('', condition))


def check_assertions(src, f, lines):
    code = src.code
    found = list(ASSERTION.finditer(code, f.open_at, f.close_at))
    if lines > src.limits['asserted'] and not found:
        src.say('F8', src.line_of(f.open_at), 'the body is %d lines, and holds no assertion' % lines, f.name)
    for m in found:
        held = code[m.end():closing(code, m.end() - 1)]
        if ASSIGNS.search(held) or STEPS.search(held):
            src.say('F8', src.line_of(m.start()), 'an assertion with a side effect', f.name)
        if REQUIRE.match(code, m.start()) and re.search(r'&&|\|\||\?', held):
            src.say('F9', src.line_of(m.start()), 'require takes 1 condition: write 1 call for each', f.name)


class Walk:
    def __init__(self, src, f):
        self.src, self.f, self.code = src, f, src.code
        self.tokens = tokens_of(self.code, f.open_at + 1, f.close_at)
        self.blocks = [block_of(1, 0, 0, False, False)]
        self.extra, self.chain, self.allowed, self.ended, self.i = 0, {}, set(), 0, 0

    def say_at(self, rule, line, what):
        self.src.say(rule, line, what, self.f.name)

    def level(self):
        return self.blocks[-1]['level'] + self.blocks[-1]['case'] + self.extra

    def column(self, at):
        return at - (self.code.rfind('\n', 0, at) + 1)

    def starts(self, at, expected):
        n = self.src.line_of(at)
        column = self.column(at)
        if not self.src.lines[n - 1][:column].strip():
            if column != 4 * expected:
                self.say_at('L2', n, 'indented by %d, and its level is %d' % (column, expected))
        elif n == self.ended:
            self.say_at('L1', n, 'more than one statement on the line')

    def coded(self):
        block = self.blocks[-1]
        if not block['coded'] and block.get('last'):
            self.allowed.add(block['last'] + 1)
        block['coded'] = True

    def nested(self):
        return sum(block['control'] for block in self.blocks) + self.extra

    def skip_to(self, end):
        while self.i < len(self.tokens) and self.tokens[self.i][1] <= end:
            self.i += 1

    def next_word(self):
        return self.tokens[self.i][0] if self.i < len(self.tokens) else None

    def close_block(self, at):
        block = self.blocks.pop() if len(self.blocks) > 1 else self.blocks[0]
        n = self.src.line_of(at)
        if self.src.lines[n - 1][:self.column(at)].strip():
            self.say_at('L4', n, 'a closing bracket is not first on its line')
        elif self.column(at) != 4 * block['opened']:
            self.say_at('L2', n, 'a closing bracket is not at the level of what it closes')
        self.extra = 0
        self.i += 1
        if block['do'] and self.next_word() == 'while':
            end = closing(self.code, self.tokens[self.i + 1][1])
            self.bound('while', self.code[self.tokens[self.i + 1][1]:end + 1], n)
            self.skip_to(end + 1)
        elif self.i < len(self.tokens) and self.src.line_of(self.tokens[self.i][1]) == n \
                and self.next_word() != 'else':
            self.say_at('L4', n, 'a closing bracket is followed by something that is not an else')
        self.ended = 0

    def open_block(self, at):
        self.starts(at, self.level())
        self.coded()
        self.blocks.append(block_of(self.level() + 1, self.level(), 0, False, False))
        self.extra = 0
        self.i += 1

    def is_label(self, word, at):
        tokens, i = self.tokens, self.i
        return i + 2 < len(tokens) and tokens[i + 1][0] == ':' and tokens[i + 2][0] != ':' \
            and re.match(r'[A-Za-z_]\w*\Z', word) and word not in ('case', 'default') \
            and self.ended != self.src.line_of(at)

    def case(self, at):
        self.blocks[-1]['case'] = 0
        self.starts(at, self.level())
        self.blocks[-1]['case'] = 1
        while self.next_word() not in (':', None):
            self.i += 1
        self.i += 1

    def head(self, kind, n):
        last = closing(self.code, self.tokens[self.i + 1][1])
        text = self.code[self.tokens[self.i + 1][1]:last + 1]
        if kind != 'for' and ASSIGNS.search(text):
            self.say_at('L1', n, 'a condition and an assignment on one line')
        if nested_ternary(text):
            self.say_at('C2', n, 'nested or chained ternaries')
        self.bound(kind, text, n)
        return last

    def bound(self, kind, head, n):
        pass

    def branches(self, word, own, n):
        if word == 'if':
            self.chain[own] = 1
        elif word == 'else':
            self.chain[own] = self.chain.get(own, 1) + 1
            if self.chain[own] == self.src.limits['branches'] + 1:
                self.say_at('C1', n, 'more than %d branchings in one if' % self.src.limits['branches'])
        if word != 'else' and self.nested() + 1 > self.src.limits['depth']:
            self.say_at('C1', n, 'conditional branchings nested %d deep, and %d is the most'
                     % (self.nested() + 1, self.src.limits['depth']))

    def control(self, word, at):
        own = self.level()
        n = self.src.line_of(at)
        self.starts(at, own)
        last, kind = at + len(word) - 1, word
        if word == 'else' and self.i + 1 < len(self.tokens) and self.tokens[self.i + 1][0] == 'if':
            self.i += 1
            kind = 'else if'
        if kind not in ('else', 'do'):
            last = self.head(kind, n)
        self.branches(word, own, n)
        self.skip_to(last)
        if self.next_word() == '{':
            self.control_block(kind, own, last)
        else:
            if self.i < len(self.tokens) and self.src.line_of(self.tokens[self.i][1]) == self.src.line_of(last) \
                    and self.next_word() != ';':
                self.say_at('L1', n, 'a condition and its statement on one line')
            self.coded()
            self.extra += 1
        self.ended = 0

    def control_block(self, kind, own, last):
        brace = self.tokens[self.i][1]
        line = self.src.line_of(brace)
        if line != self.src.line_of(last):
            self.say_at('L4', line, 'an opening bracket is at the end of the line it belongs to')
        elif self.src.lines[line - 1].rstrip()[-1:] != '{' and self.code[brace + 1:self.code.find('\n', brace)].strip():
            self.say_at('L4', line, 'an opening bracket is not at the end of its line')
        self.coded()
        self.blocks.append(block_of(own + 1, own, 1, kind == 'do', kind == 'switch'))
        self.extra = 0
        self.i += 1

    def end_of(self, at):
        end, depth = at, 0
        while end < self.f.close_at:
            c = self.code[end]
            if c in '([{':
                depth += 1
            elif c in ')]}':
                depth -= 1
            elif c == ';' and not depth:
                break
            end += 1
        return end

    def declaration(self, declares, text, n, end):
        if self.blocks[-1]['switch']:
            self.say_at('L5', n, 'a variable is declared in the block of a switch')
        elif self.extra or self.blocks[-1]['coded']:
            self.say_at('L5', n, 'a variable is declared after a statement of its block')
        else:
            self.blocks[-1]['last'] = self.src.line_of(end)
        kind = [word for word in re.findall(r'[A-Za-z_]\w*', text) if word not in ('const', 'volatile', 'static')][:1]
        if re.search(r'\(\s*\*', text.split('=')[0]) or (kind and kind[0] in self.src.function_types):
            self.say_at('V4', n, "the local variable '%s' is a pointer to a function" % declares.group('name'))
        if top_level(text, ','):
            self.say_at('L5', n, 'more than one variable declared on a line')
        self.assignments(text, n)
        name = declares.group('name')
        if not SNAKE.match(name) and not (UPPER.match(name) and constant_in(declares)):
            self.say_at('V1', n, "'%s' is not in snake_case" % name)

    def assignments(self, text, n):
        if len(ASSIGNS.findall(BRACES.sub('', text))) > 1:
            self.say_at('L1', n, 'several assignments on one line')

    def expression(self, text, n):
        self.coded()
        if top_level(text, ','):
            self.say_at('L1', n, 'several statements joined by a comma')
        self.assignments(text, n)
        if nested_ternary(text):
            self.say_at('C2', n, 'nested or chained ternaries')
        elif top_level(without_brackets(text), '?') and not ASSIGNS.search(outer(text)) \
                and not text.startswith('return'):
            self.say_at('C2', n, 'a ternary used to control the flow')

    def statement(self, at):
        n = self.src.line_of(at)
        self.starts(at, self.level())
        end = self.end_of(at)
        text = ' '.join(self.code[at:end].split())
        if text.startswith('goto') and re.match(r'goto\b', text):
            self.say_at('C3', n, 'goto')
        declares = not re.match(r'(?:return|goto|break|continue)\b', text) and DECLARES.match(text)
        if declares:
            self.declaration(declares, text, n, end)
        elif text:
            self.expression(text, n)
        self.extra = 0
        self.ended = self.src.line_of(end)
        self.skip_to(end)

    def walk_body(self):
        while self.i < len(self.tokens):
            word, at = self.tokens[self.i]
            if word == '}':
                self.close_block(at)
            elif word == '{':
                self.open_block(at)
            elif self.is_label(word, at):
                self.i += 2
            elif word in ('case', 'default'):
                self.case(at)
            elif word in CONTROL or word in ('else', 'do'):
                self.control(word, at)
            else:
                self.statement(at)


def block_of(level, opened, control, do, switch):
    return {'level': level, 'case': 0, 'opened': opened, 'control': control, 'do': do, 'coded': False,
            'switch': switch}


def check_body(src, f, walk):
    opens, closes = src.line_of(f.open_at), src.line_of(f.close_at)
    if closes - opens - 1 > src.limits['lines']:
        src.say('F4', opens, 'the body is %d lines, and %d is the most' % (closes - opens - 1, src.limits['lines']),
                f.name)
    if src.lines[opens - 1].strip() != '{':
        src.say('L4', opens, "a function's opening bracket is alone on its line", f.name)
    if src.lines[closes - 1].strip() != '}':
        src.say('L4', closes, "a function's closing bracket is alone on its line", f.name)
    walk.walk_body()
    empty = blank_lines(src, opens + 1, closes - 1)
    for n in empty:
        if n not in walk.allowed:
            src.say('L6', n, 'an empty line inside a function', f.name)
    for n in sorted(walk.allowed - set(empty)):
        src.say('L6', n, 'no empty line after the declarations', f.name)


def check_function(src, f):
    first = src.line_of(f.start)
    if not SNAKE.match(f.name):
        src.say('F2', first, "the function '%s' is not in snake_case" % f.name, f.name)
    if not f.macro:
        check_parameters(src, first, f.params, f.name, is_callback(src, f))
    check_assertions(src, f, src.line_of(f.close_at) - src.line_of(f.open_at) - 1)
    check_body(src, f, Walk(src, f))
