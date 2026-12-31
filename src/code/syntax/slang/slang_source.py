# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""slang_source gives the types, the functions and the variables of a file of
Slang to the checks that read its text.

Each form of the text keeps the place of each character. So a place in one of
them is the same place in the file.

names      The code with no comment, no text and no code of SPIR-V.
code       names, in the words of C. A type with its arguments is 1 word, a
           switch on the target is a switch, and a catch is an else. An `int`
           of Slang has 32 bits, so it is a type with a width.
flowing    Gives code to the reader of the statements. A type is 1 word there,
           and no attribute is.
TYPED      `let` and `var` can have the type after the name.
Part       A piece of the file: its kind, its places, its level and its name.
parted     A piece that it does not know has the kind unknown. A check reports
           it, so no code stays unread in silence.
"""
import re

from syntax.c.c_source import ASSIGNS, Source, closing, same_length

ATTRIBUTE = re.compile(r'(?m)^[ \t]*(?:\[\[?[A-Za-z_](?:[^\[\]\n]|\[[^\[\]\n]*\])*\]\]?[ \t]*)+')
ASM = re.compile(r'\bspirv_asm\s*(\{)')
SWITCH = re.compile(r'\b(?:__target_switch|__stage_switch)\b')
OPENED = re.compile(r'(?<=\w)<(?=[\w(]|\n)')
INSIDE = re.compile(r'[\w\s,.:*&=<>()\[\]+-]*')
LONE = re.compile(r'\b(?:extension|__generic)\Z')
OPERATOR = re.compile(r'\boperator\s*'
                      r'(?:[-+*/%&|^!=<>]=|&&|\|\||\+\+|--|<<=?|>>=?|[-+*/%&|^~!<>,=]|\(\)|\[\])(?=\s*[(<])')
LEADS = r'(?:(?:public|internal|private|export|extern|static|override|dyn|__exported|__generic)\s+)*'
HELD = re.compile(r'\b(?:throw|defer(?!\s*\{))\b')
DEFERRED = re.compile(r'\bdefer(?=\s*\{)')
CATCH = re.compile(r'\bcatch\s*\([^(){};]*\)')
TYPED = re.compile(r'(\b(?:let|var)\s+\w+)(\s*:\s*[^=;{}]+?)(?=\s*[=;])')
JOINED = re.compile(r'\b(precise|uniform|groupshared|nointerpolation|row_major|column_major|snorm|unorm)[ ](?=\w)')
TYPES = 'struct|class|interface|extension|cbuffer|tbuffer|namespace|enum'
TYPE = re.compile(r'\s*%s(%s)\b(?:\s+class\b)?\s*(\w*)' % (LEADS, TYPES))
PROPERTY = re.compile(r'\s*%sproperty\b(?:\s+(\w+)\s*:|[^:]*?(\w+)\s*\Z)' % LEADS)
CALLED = re.compile(r'([A-Za-z_]\w*)\s*\(')
ACCESSOR = re.compile(r'\s*(get|set|ref|__deinit)\s*(?:\([^()]*\)\s*)?')
RUNS = ('function', 'accessor')
HOLDS = (*TYPES.split('|')[:-1], 'property', 'subscript')


def no_attributes(code):
    return ATTRIBUTE.sub(lambda m: same_length(m.group(), ' '), code)


def no_assembly(code):
    for m in ASM.finditer(code):
        end = closing(code, m.start(1))
        code = code[:m.end()] + same_length(code[m.end():end], ' ') + code[end:]
    return code


def end_of_arguments(code, at):
    depth = 0
    for n in range(at, INSIDE.match(code, at).end()):
        depth += {'<': 1, '>': -1}.get(code[n], 0)
        if not depth:
            return None if re.match(r'\w', code[n + 1:n + 2]) else n
    return None


def in_words_of_c(code):
    code = OPERATOR.sub(lambda m: re.sub(r'\W', '_', m.group()), code)
    last = -1
    for m in OPENED.finditer(code):
        end = end_of_arguments(code, m.start()) if m.start() > last else None
        if end:
            word = same_length(code[m.start():end + 1], ' ' if LONE.search(code[:m.start()]) else '_')
            code = code[:m.start()] + word + code[end + 1:]
            last = end
    code = SWITCH.sub(lambda m: 'switch (%s)' % ('s' * (len(m.group()) - 9)), code)
    code = CATCH.sub(lambda m: 'else' + same_length(m.group()[4:], ' '), code)
    return re.sub(r'\bint\b', 'i_t', code).replace('=>', '==').replace('::', '__')


class SlangSource(Source):
    def __init__(self, path, text, limits=None):
        super().__init__(path, text, limits)
        self.names = no_assembly(self.code)
        self.code = in_words_of_c(self.names)

    def flowing(self):
        code = HELD.sub(lambda m: '-' * len(m.group()), no_attributes(self.code))
        code = DEFERRED.sub('do   ', code)
        code = TYPED.sub(lambda m: m.group(1) + same_length(m.group(2), ' '), code)
        self.code = re.sub(r'(?<=\w)\.(?=\w)', '_', JOINED.sub(r'\1_', code))


class Part:
    def __init__(self, begun, open_at, end, level):
        self.kind, self.begun, self.open_at, self.end, self.level = 'unknown', begun, open_at, end, level
        self.name, self.params, self.head = '', None, ''


def outside_brackets(text):
    before = None
    while before != text:
        before, text = text, re.sub(r'\([^()]*\)|\[[^\[\]]*\]', lambda m: same_length(m.group(), ' '), text)
    return text


def named_part(src, part, stop):
    head = part.head = no_attributes(src.code[part.begun:stop])
    found, owned = TYPE.match(head), PROPERTY.match(head)
    called, own = CALLED.search(head), ACCESSOR.fullmatch(head)
    if found:
        part.kind, at = found.group(1), part.begun + found.start(2)
        part.name = re.match(r'\w*', src.names[at:]).group()
    elif owned:
        part.kind, part.name = 'property', owned.group(1) or owned.group(2)
    elif own:
        part.kind, part.name = 'accessor', own.group(1)
    elif called:
        at, opens = part.begun + called.start(1), part.begun + called.end() - 1
        part.name = re.match(r'\w*', src.names[at:]).group()
        part.kind = 'subscript' if part.name == '__subscript' else 'function'
        part.params = src.code[opens + 1:closing(src.code, opens)]
    return part


def first_of(code, begun, end):
    return begun + len(code[begun:end]) - len(code[begun:end].lstrip())


def statement_part(src, begun, end, level):
    part = Part(first_of(src.code, begun, end), None, end, level)
    part.head = no_attributes(src.code[part.begun:end])
    part.kind = 'statement' if re.search(r'\w\s*[\w(]', part.head.strip()) and (
        re.search(r'\s|\(', part.head.strip())) or ACCESSOR.fullmatch(part.head) else 'unknown'
    return part


def parted(src):
    code, left = src.code, [(0, len(src.code), 0, 0)]
    while left:
        at, end, level, begun = left.pop()
        while at < end:
            if code[at] == ';':
                if code[begun:at].strip():
                    yield statement_part(src, begun, at, level)
                begun = at + 1
            elif code[at] == '{':
                close = closing(code, at)
                if not ASSIGNS.search(outside_brackets(code[begun:at])):
                    part = named_part(src, Part(first_of(code, begun, at), at, close, level), at)
                    yield part
                    begun = close + 1
                    if part.kind in HOLDS:
                        left.append((begun, end, level, begun))
                        at, end, level, begun = at + 1, close, level + (part.kind != 'namespace'), at + 1
                        continue
                at = close
            at += 1
        if code[begun:end].strip():
            yield Part(first_of(code, begun, end), None, end, level)
