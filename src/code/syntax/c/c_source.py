# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""c_source gives the code of a file of C and its functions to the checks that
read the text and not a syntax tree.

ASSIGNS         Each operator that assigns, so all that the language has.
DECLARES        A declaration of a variable, with its name in the group name.
                A call such as `add(*row, 1)` is none.
LABELS          A name for the linker, or an attribute, after a declaration. It
                starts at the word, since a comment before it is 1,000 spaces.
HEADLESS        The words that are no part of the name or of the type.
silenced        Spaces take the place of each comment and directive, and the
                letter s that of each character of a literal. So a place in the
                code is the same place in the file.
macros          Only the text of each #define, without its name. It is code
                too. words has it together with the code.
LINKAGE         It only says how the linker names the functions inside. So it
                is no block, and its 2 brackets go away as a pair.
one_branch      If a branch of #if leaves a bracket open, only the first branch
                stays. Else each function after it would have wrong ends. whole
                has all branches.
say             Keeps 1 fault, with its rule and its line.
file_scope      Divides the file into its functions and its statements.
head_of         The name of a function can stand in brackets, or before those
                of the type that it gives, for example `void (*f(void))(void)`.
outer           The text that is in no brackets.
TYPE            A type with its body, or with no body and a `;`. The tag of a
                type can stand after attributes and a macro of a library.
without_inner   Spaces take the place of each pair of square brackets that is
                in another one. So a pattern of an array can end at the first
                `]`. For round brackets it is a sign that no name has: a call
                in a call must not become a declaration.
fields_in       The name of each field with its place. A field can be a pointer
                to a function, and a comma can part 2 names.
prototype_in    The name of the function that a statement declares, with the
                place in its text. A pointer to a function is a variable.
places_of_words Where each word of a text stands. A pattern for each name of
                the project would read each file as often as names exist.
statement_before  No pattern that ends at a place needs more than this.
variable_in     The match of DECLARES, if a statement declares a variable. An
                attribute can stand before the type and after the name.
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
BUILT = r'(?:typeof|typeof_unqual|decltype|_BitInt|_Atomic)\s*\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)'
ANY = BUILT + '|' + BASE + r'|[A-Za-z_]\w*'
QUALIFIER = (r'static|const|constexpr|volatile|register|thread_local|extern|inline|_Atomic|'
             r'(?:alignas|_Alignas)\s*\((?:[^()]|\([^()]*\))*\)')
DECLARES = re.compile(r'\s*(?:(?:%s)\s+)*(?:%s)(?<=[\w)])(?!\w)(?:\s+(?:%s|const|long|int|char))*'
                      r'(?:[\s*]|(?:const|restrict|volatile)\b)*'
                      r'(?P<points>\(\s*[*&](?:[\s*]|(?:const|volatile)\b)*)?(?P<name>[A-Za-z_]\w*)\s*'
                      r'(?(points)(?:\[[^\]]*\]\s*)*\)\s*(?:\([^)]*\)\s*|(?=\[)))(?:\[[^\]]*\]\s*)*(?:=|,|\Z)'
                      % (QUALIFIER, ANY, BASE))
TYPE = re.compile(r'\b(?P<word>struct|union|enum)\b(?:\s|\[\[[^\]]*\]\]|'
                  r'(?:alignas|_Alignas|__attribute__|__declspec)\s*\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))*'
                  r'(?:[A-Z][A-Z0-9_]*\s+(?=\w+\s*(?:final\s*)?[:{]))?'
                  r'(?P<tag>(?!final\b)\w+|(?=\s*[:{]))\s*(?:final\b\s*)?(?::(?!:)[^;{}()]*)?(?P<end>[{;])')
POINTED = re.compile(r'\(\s*\*(?:\s|\*|const\b|volatile\b)*(\w+)\s*(?:\[[^\]]*\]\s*)*\)\s*[(\[]')
LAST = re.compile(r'([A-Za-z_]\w*)\s*\)*\s*(?:\[[^\]]*\]\s*)*(?::[^:]*)?(?:=.*)?\Z', re.S)
ASSIGNS = re.compile(r'(?:<<|>>|(?<![=!<>+\-*/%&|^])[+\-*/%&|^]?)(?<![=!])=(?!=)')
TYPED_POINTER = re.compile(r'\btypedef\b[^;{}]*\(\s*\*\s*(\w+)\s*\)\s*\(')
HEADLESS = re.compile(r'\[\[.*?\]\]|\b(?:__attribute__|__asm__|__asm|asm|alignas|_Alignas)\s*'
                      r'\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)', re.S)
NAMED = re.compile(r'([A-Za-z_]\w*)\s*\)?\s*(?=\()')
OF_A_TYPE = re.compile(r'(?:%s|%s)\Z' % (BASE, QUALIFIER))
LINKAGE = re.compile(r'extern\s+"s*"\s*\{')
BRACKET = re.compile(r'[()\[\]{}]')
PAIRS = {'[': re.compile(r'[\[\];]'), '(': re.compile(r'[();]')}
DIRECTIVE = re.compile(r'\s*#\s*(\w+)')
DEFINED = re.compile(r'\A\s*#\s*define\s+\w+')
OPENS, OTHERS = ('if', 'ifdef', 'ifndef'), ('else', 'elif', 'elifdef', 'elifndef')
LABELS = re.compile(r'(?:\b(?:__asm(?:__)?\s*\([^()]*\)'
                    r'|__attribute__\s*\(\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)\))\s*)+\Z')


class Source:
    def __init__(self, path, text, limits=None, function_types=()):
        self.path, self.text, self.limits, self.function_types = path, text, limits, function_types
        self.lines = text.split('\n')
        self.comments = []
        self.uneven = []
        self.code = self.silenced()
        self.macros = self.of_macros()
        self.words = ''.join(max(pair) for pair in zip(self.code, self.macros, strict=True))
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
                out.append(body[:quote + 1] + same_length(body[quote + 1:-1], 's') + body[-1])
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
        for m in LINKAGE.finditer(code):
            last = closing(code, m.end() - 1)
            if code[last] == '}':
                code = code[:m.start()] + same_length(m.group()) + code[m.end():last] + ' ' + code[last + 1:]
        self.whole = code
        return self.one_branch(code)

    def word_at(self, n):
        begins = n in self.directives and not self.directives.get(n - 1, '').rstrip().endswith('\\')
        found = DIRECTIVE.match(self.directives[n]) if begins else None
        return found.group(1) if found else None

    def one_branch(self, code):
        lines, stack = code.split('\n'), [[[0, 0, 0]]]
        for n, line in enumerate(lines, 1):
            word = self.word_at(n)
            for one in BRACKET.findall(line):
                stack[-1][-1][1] += 1 if one in '([{' else -1
                stack[-1][-1][2] = min(stack[-1][-1][1:])
            if word in OPENS:
                stack.append([[n, 0, 0]])
            elif word in OTHERS and len(stack) > 1:
                stack[-1].append([n, 0, 0])
            elif word == 'endif' and len(stack) > 1:
                group = stack.pop()
                stack[-1][-1][1] += group[0][1]
                if any(opened or lowest for _, opened, lowest in group):
                    self.uneven.append(group[0][0])
                    for at in range(group[1][0] if len(group) > 1 else n, n):
                        lines[at - 1] = same_length(lines[at - 1])
        return '\n'.join(lines)

    def of_macros(self):
        lines, plain, carried = [], self.plain.split('\n'), False
        for n, line in enumerate(plain, 1):
            begins = self.word_at(n) == 'define'
            carried = begins or carried and n in self.directives
            lines.append(DEFINED.sub(lambda m: same_length(m.group()), line).replace('\\', ' ')
                         if carried else same_length(line))
            carried = carried and line.rstrip().endswith('\\')
        return '\n'.join(lines)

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


def statement_end(code, at, last):
    depth = 0
    while at < last and (depth or code[at] != ';'):
        depth += (code[at] in '([{') - (code[at] in ')]}')
        at += 1
    return at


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


def outer(text):
    found, depth = [], 0
    for one in text:
        depth -= one in ')]}'
        found.append(' ' if depth else one)
        depth += one in '([{'
    return ''.join(found)


def name_before_bracket(text):
    return next((found for found in NAMED.finditer(text)
                 if found.group(1) not in KEYWORDS and not OF_A_TYPE.match(found.group(1))), None)


def without_inner(text, opens='[', mark=' '):
    found, begun = list(text), []
    for at in (m.start() for m in PAIRS[opens].finditer(text)):
        if text[at] == opens:
            begun.append((at, not begun or opens == '[' and begun == [(at - 1, True)]))
        elif text[at] == ';':
            begun = []
        elif begun and not begun.pop()[1]:
            found[at] = mark
        if begun and not begun[-1][1]:
            found[begun[-1][0]] = mark
    return ''.join(found)


def without_attributes(text):
    return re.sub(r'\[\[[^\]]*\]\]', lambda m: same_length(m.group()), without_inner(text))


def variable_in(text):
    return DECLARES.match(without_inner(without_attributes(text), '(', '~'))


def pieces_with_places(text, what):
    at = 0
    for piece in split_top(text, what):
        yield piece, at
        at += len(piece) + 1


def declared_names(text):
    for piece, at in pieces_with_places(without_attributes(text), ','):
        named = POINTED.search(piece) or LAST.search(piece)
        if named:
            yield at + named.start(1), named.group(1)


def fields_in(code):
    for m in TYPE.finditer(code):
        inside = code[m.end():closing(code, m.end() - 1)] if m['end'] == '{' and m['word'] != 'enum' else ''
        for field, at in pieces_with_places(inside, ';'):
            last = field.rfind('}') + 1
            if not re.match(r'\s*static_assert\b', field):
                yield from ((m.end() + at + last + place, name) for place, name in declared_names(field[last:]))


def enumerators_in(code):
    for m in TYPE.finditer(code):
        inside = code[m.end():closing(code, m.end() - 1)] if m['end'] == '{' and m['word'] == 'enum' else ''
        for item, at in pieces_with_places(without_attributes(inside), ','):
            named = re.match(r'\s*([A-Za-z_]\w*)', item)
            if named:
                yield m.end() + at + named.start(1), named.group(1)


def prototype_in(text):
    bare = without_attributes(text)
    bare = LABELS.sub('', bare)
    if not re.search(r'\)\s*\Z', bare) or ASSIGNS.search(outer(bare)) or re.match(
            r'\s*(?:(?:typedef|static_assert)\b|[A-Z_][A-Z0-9_]*\s*\()', bare):
        return None
    named = name_before_bracket(bare)
    return None if not named or ')' in named.group() and re.search(r'\*[\s(]*\Z', bare[:named.start()]) else named


def head_of(code, begun, at):
    text = HEADLESS.sub(lambda m: same_length(m.group()), code[begun:at]).rstrip()
    if not text.endswith((')', ']')) or ASSIGNS.search(outer(text)):
        return None
    last = opening(text, len(text) - 1) if text.endswith(')') else 0
    near = re.search(r'([A-Za-z_]\w*)\s*\Z', text[:last])
    if near and near.group(1) not in KEYWORDS and not OF_A_TYPE.match(near.group(1)):
        return near.group(1), last, text[last + 1:-1]
    found = name_before_bracket(text)
    return found and (found.group(1), found.end(), text[found.end() + 1:closing(text, found.end())])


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
            head = head_of(code, begun, at)
            if head:
                word, paren, params = head
                macro = UPPER.match(word) is not None
                functions.append(Function(params.strip() if macro else word,
                                          begun + len(code[begun:at]) - len(code[begun:at].lstrip()),
                                          params, at, end, code[begun:begun + paren], macro))
                begun = end + 1
            at = end + 1
            continue
        at += 1
    return functions, statements
