# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""c_source gives the code of a file of C and its functions to the checks that
read the text and not a syntax tree.

DECLARES        A declaration of a variable, with its name in the group name.
                A call such as `add(*row, 1)` is none.
LABELS          A name for the linker, or an attribute, after a declaration. It
                starts at the word, since a comment before it is 1,000 spaces.
silenced        Spaces take the place of each comment and directive, and the
                letter s that of each character of a literal. So a place in the
                code is the same place in the file.
say             Keeps 1 fault, with its rule and its line.
file_scope      Divides the file into its functions and its statements.
places_of_words Where each word of a text stands. A pattern for each name of
                the project would read each file as often as names exist.
statement_before  No pattern that ends at a place needs more than this.
constant_in     A pointer to a constant is not a constant itself.
parameters      The count of the parameters, or -1 for an empty list.
"""
import functools
import re

from core.text_splitting import split_top

SNAKE = re.compile(r'[a-z_][a-z0-9_]*\Z')
UPPER = re.compile(r'[A-Z_][A-Z0-9_]*\Z')
CONTROL = ('if', 'while', 'for', 'switch')
KEYWORDS = CONTROL + ('else', 'do', 'return', 'sizeof', 'case', 'default', 'goto', 'break',
                      'continue', 'alignof', 'static_assert', 'typeof')
BASE = (r'void|char|short|int|long|float|double|bool|auto|size_t|ptrdiff_t|signed|unsigned|'
        r'\w+_t|struct\s+\w+|enum\s+\w+|union\s+\w+')
ANY = BASE + r'|[A-Za-z_]\w*'
QUALIFIER = (r'static|const|constexpr|volatile|register|thread_local|extern|inline|_Atomic|'
             r'(?:alignas|_Alignas)\s*\((?:[^()]|\([^()]*\))*\)')
DECLARES = re.compile(r'(?:\[\[[^\]]*\]\]\s*)*(?:(?:%s)\s+)*(?:%s)\b(?:\s+(?:%s|const|long|int|char))*'
                      r'(?:[\s*]|(?:const|restrict|volatile)\b)*'
                      r'(?P<points>\(\s*\*\s*(?:(?:const|volatile)\s+)*)?(?P<name>[A-Za-z_]\w*)\s*'
                      r'(?(points)\)\s*\([^)]*\)\s*)(?:\[[^\]]*\]\s*)*(?:=|,|\Z)'
                      % (QUALIFIER, ANY, BASE))
BLOCK_TYPE = re.compile(r'\b(?:struct|enum|union)\b(?:\s+\w+\s*;|(?:\s+\w+)?\s*\{)')
ASSIGNS = re.compile(r'(?<![=!<>+\-*/%&|^])=(?!=)')
TYPED_POINTER = re.compile(r'\btypedef\b[^;{}]*\(\s*\*\s*(\w+)\s*\)\s*\(')
LABELS = re.compile(r'(?:\b(?:__asm(?:__)?\s*\([^()]*\)'
                    r'|__attribute__\s*\(\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)\))\s*)+\Z')


class Source:
    def __init__(self, path, text, limits=None, function_types=()):
        self.path, self.text, self.limits, self.function_types = path, text, limits, function_types
        self.lines = text.split('\n')
        self.comments = []
        self.code = self.silenced()
        self.found, self.public = [], ()

    def silenced(self):
        out = []
        pattern = re.compile(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\\n])*"'
                             r'|(?<![0-9A-Za-z])(?:u8|[LuU])?\'(?:\\.|[^\'\\\n])*\'',
                             re.S)
        last = 0
        for m in pattern.finditer(self.text):
            out.append(self.text[last:m.start()])
            body = m.group(0)
            if body[0] == '/':
                first = self.text.count('\n', 0, m.start()) + 1
                self.comments.append((first, first + body.count('\n'), body))
                out.append(re.sub(r'[^\n]', ' ', body))
            else:
                quote = body.index(body[-1])
                out.append(body[:quote + 1] + 's' * (len(body) - quote - 2) + body[-1])
            last = m.end()
        out.append(self.text[last:])
        self.plain = ''.join(out)
        lines = self.plain.split('\n')
        self.directives = {}
        carried = False
        for n, line in enumerate(lines):
            if carried or line.lstrip().startswith('#'):
                self.directives[n + 1] = self.lines[n]
                carried = line.rstrip().endswith('\\')
                lines[n] = ' ' * len(line)
        code = '\n'.join(lines)
        code = re.sub(r'extern\s+"s*"\s*\{', lambda m: ' ' * len(m.group(0)), code)
        for n, line in self.directives.items():
            if '__cplusplus' in line and n + 1 <= len(lines) and lines[n].strip() == '}':
                at = sum(len(x) + 1 for x in lines[:n])
                code = code[:at] + ' ' * len(lines[n]) + code[at + len(lines[n]):]
        return code

    def line_of(self, at):
        return self.code.count('\n', 0, at) + 1

    def say(self, rule, line, what, function=None):
        self.found.append((self.path, line, rule, what, function))


def same_length(text, char=' '):
    return re.sub(r'[^\n]', char, text)


@functools.lru_cache(maxsize=2)
def places_of_words(text):
    found = {}
    for m in re.finditer(r'\w+', text):
        found.setdefault(m.group(), []).append(m.start())
    return found


def statement_before(text, at):
    return text[max(text.rfind(char, 0, at) for char in ';{}') + 1:at]


def tokens_of(code, start, end):
    return [(m.group(0), m.start()) for m in
            re.compile(r'[A-Za-z_]\w*|\d[\w.]*|"s*"|\'s*\'|\[\[|\]\]|\S').finditer(code, start, end)]


def closing(code, at):
    pairs = {'(': ')', '[': ']', '{': '}'}
    depth = 0
    for i in range(at, len(code)):
        if code[i] in pairs:
            depth += 1
        elif code[i] in pairs.values():
            depth -= 1
            if not depth:
                return i
    return len(code) - 1


def opening(code, at):
    depth = 0
    for i in range(at, -1, -1):
        if code[i] in ')]}':
            depth += 1
        elif code[i] in '([{':
            depth -= 1
            if not depth:
                return i
    return 0


def top_level(text, what):
    return len(split_top(text, what)) > 1


def constant_in(declared):
    head = declared.string[:declared.start('name')]
    return re.search(r'\bconstexpr\b', head) or re.search(r'\bconst\b', head.rsplit('*', 1)[-1])


def parameters(text):
    text = text.strip()
    if not text:
        return -1
    if text == 'void':
        return 0
    depth, count = 0, 1
    for c in text:
        if c in '([{':
            depth += 1
        elif c in ')]}':
            depth -= 1
        elif c == ',' and not depth:
            count += 1
    return count


class Function:
    def __init__(self, name, start, params, open_at, close_at, prefix, macro):
        self.name, self.start, self.params = name, start, params
        self.open_at, self.close_at, self.prefix, self.macro = open_at, close_at, prefix, macro
        self.name_at = open_at if macro else start + prefix.strip().rfind(name)


def file_scope(src):
    code = src.code
    functions, statements = [], []
    at = begun = 0
    while at < len(code):
        c = code[at]
        if c == ';':
            statements.append((begun, at))
            begun = at + 1
        elif c == '{':
            end = closing(code, at)
            before = code[begun:at].rstrip()
            if before.endswith(')') and not ASSIGNS.search(before):
                paren = opening(code, begun + len(before) - 1)
                name = re.search(r'([A-Za-z_]\w*)\s*\Z', code[begun:paren])
                if name and name.group(1) not in KEYWORDS:
                    word = name.group(1)
                    macro = UPPER.match(word) is not None
                    params = code[paren + 1:begun + len(before) - 1]
                    functions.append(Function(params.strip() if macro else word,
                                              begun + len(code[begun:at]) - len(code[begun:at].lstrip()),
                                              params, at, end, code[begun:paren], macro))
                    at = end + 1
                    begun = at
                    continue
            at = end + 1
            continue
        at += 1
    return functions, statements
