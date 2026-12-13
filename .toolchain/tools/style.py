# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import fnmatch
import re
from pathlib import Path

import advanced
import exceptions
import shared

ROOT = shared.HERE
CONFIG = {}
COLUMNS = LINES = FUNCTIONS = ARGUMENTS = BRANCHES = DEPTH = ASSERTED = 0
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
                      r'(?:\(\s*\*\s*(?:(?:const|volatile)\s+)*)?(?P<name>[A-Za-z_]\w*)\s*'
                      r'(?:\)\s*\([^)]*\)\s*)?(?:\[[^\]]*\]\s*)*(?:=|,|\Z)'
                      % (QUALIFIER, ANY, BASE))
BLOCK_TYPE = re.compile(r'\b(?:struct|enum|union)\b(?:\s+\w+\s*;|(?:\s+\w+)?\s*\{)')
HEADER = re.compile(r'/\*\n' + shared.header('**') + r'\*/\n')
ASSIGNS = re.compile(r'(?<![=!<>+\-*/%&|^])=(?!=)')
RULES = ('O1', 'O2', 'O3', 'O4', 'G1', 'G2', 'G3', 'G4', 'G5', 'F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8', 'L1',
         'L2', 'L3', 'L4', 'L5', 'L6', 'V1', 'V2', 'V3', 'V4', 'V5', 'C1', 'C2', 'C3', 'C5', 'A1', 'A2', 'A3', 'A4',
         'A5', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6')
ENUM = re.compile(r'\benum\b[^{};()]*\{([^{}]*)\}')
CHAIN = re.compile(r'(?:->\s*\w+\s*(?:\[[^\]]*\]\s*)*){3}')
HIDDEN = re.compile(r'\btypedef\b[^;(){}]*\*\s*\w+\s*;')
TYPED_POINTER = re.compile(r'\btypedef\b[^;{}]*\(\s*\*\s*(\w+)\s*\)\s*\(')
THREE_LEVELS = re.compile(r'[\w)]\s*(?:\*\s*(?:(?:const|restrict|volatile)\b\s*)*){3}')
LOOSE = re.compile(r'\b(?:short|long|int|(?:un)?signed(?!\s+char\b))\b')
MAIN = re.compile(r'\s*(?:\[\[[^\]]*\]\]\s*)?int\s+main\s*\(')
ENDLESS = re.compile(r'\(\s*(?:true|0*[1-9]\d*[uUlL]*)\s*\)\Z')
ASSERTION = re.compile(r'\b(?:assert|static_assert)\s*\(')
FUNCTION_TYPES = set()
ELSEWHERE = ('C4', 'A6', 'P2', 'P3', 'P4', 'P5', 'P6', 'P7', 'P8')
CHECKED = re.compile(r'[a-z]+(?:-[A-Za-z0-9_.]+)+\Z')
LABELS = re.compile(r'(?:\s*(?:\b__asm(?:__)?\s*\([^()]*\)'
                    r'|\b__attribute__\s*\(\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)\)))+\s*\Z')


class Source:
    def __init__(self, path, text):
        self.path, self.text = path, text
        self.lines = text.split('\n')
        self.comments = []
        self.code = self.silenced()
        self.found = []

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
    return len(shared.split_top(text, what)) > 1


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


def blank_lines(src, first, last):
    return [n for n in range(first, last + 1) if not src.lines[n - 1].strip()]


def check_lines(src):
    code_lines = src.code.split('\n')
    for n, line in enumerate(src.lines, 1):
        if len(line.expandtabs(8)) > COLUMNS:
            src.say('F3', n, 'the line is %d columns, and %d is the most' % (len(line.expandtabs(8)), COLUMNS))
        if '\t' in line[:len(line) - len(line.lstrip())]:
            src.say('L2', n, 'a tabulation is used for indentation')
        if line != line.rstrip():
            src.say('L3', n, 'the line ends in white space')
        code = code_lines[n - 1]
        if not code.strip():
            continue
        if re.search(r',(?=[^\s])', code):
            src.say('L3', n, 'no space after a comma')
        if re.search(r'\b(?:if|while|for|switch)\(', code) or re.search(r'\breturn[^\s;]', code):
            src.say('L3', n, 'no space after a keyword')
        if re.search(r'\bsizeof\s', code):
            src.say('L3', n, 'sizeof is a unary operator: no space after it, sizeof(x)')
        call = re.search(r'\b([a-z_]\w*)\s+\((?!\s*\*)', code)
        if call and call.group(1) not in KEYWORDS and not re.match(r'(?:%s|%s)\Z' % (BASE, QUALIFIER), call.group(1)):
            src.say('L3', n, "a space between the name '%s' and its parenthesis" % call.group(1))
        if re.search(r'[!~]\s', code) or re.search(r'(?:\+\+|--)\s+[\w(*]',
                                                   code) or re.search(r'[\w)\]]\s+(?:\+\+|--)', code):
            src.say('L3', n, 'a space between a unary operator and what it is applied to')
        spaced = code.replace('->', '  ')
        for m in re.finditer(r'<<=|>>=|[=!<>+\-*/%&|^]=|&&|\|\||<<|>>|[<>?/%^]|(?<![=!<>+\-*/%&|^])=(?!=)', spaced):
            before, after = spaced[:m.start()], spaced[m.end():]
            if (before.strip() and not before.endswith(' ')) or (after.strip() and not after.startswith(' ')):
                src.say('L3', n, "no space on both sides of '%s'" % m.group(0))
                break
        if re.search(r'[\w\]][+\-*&|][\w(]|\)[+|][\w(]', re.sub(r'0[xX][0-9a-fA-F.]*[pP][+-]\d|\d[eE][+-]\d', 'x',
                                                                spaced)) and not re.search(r'\+\+|--', spaced):
            if not re.search(r'\(\s*\w[\w\s]*\*+\s*\)', spaced):
                src.say('L3', n, 'a binary operator with no space on both sides')
        check_types(src, n, code)


def check_types(src, n, code):
    if re.search(r'[A-Za-z0-9_]\*+\s+[A-Za-z_(]', code) and re.search(r'\b(?:%s)\*' % BASE, code):
        src.say('V3', n, 'the pointer symbol is attached to the type, and belongs on the name')
    if re.search(r'\b(?:%s)\s+\*+\s+[A-Za-z_]' % BASE, code):
        src.say('V3', n, 'the pointer symbol stands apart from the name it belongs to')
    if THREE_LEVELS.search(code):
        src.say('V4', n, 'more than 2 levels of pointers')
    loose = LOOSE.search(code)
    if loose and not MAIN.match(code):
        src.say('A2', n, "'%s' has no fixed width: use a type such as int32_t or size_t" % loose.group(0).strip())


def check_text_macro(src, first, last, name):
    lines = [src.directives[n].rstrip().removesuffix('\\').rstrip() for n in range(first, last + 1)]
    indent = len(lines[0]) - len(lines[0].lstrip())
    items = [re.sub(r'\([^()]*\)|\[[^\[\]]*\]', '', x) for x in lines[1:-1]]
    if not lines[0].endswith('{') or len(lines) < 3 or lines[-1] != ' ' * indent + '}' \
            or any(len(x) - len(x.lstrip()) != indent + 4 for x in lines[1:-1]) \
            or any(not x.strip() or x.count(';') + x.count(',') > 1 for x in items):
        src.say('H4', first, "the macro '%s' does not put each item of its text on its own line" % name)


def check_layout(src, functions):
    notice = HEADER.match(src.text)
    if not notice:
        src.say('G1', 1, 'the file does not start with the legal notice')
    for start, end, _ in src.comments[1 if notice else 0:]:
        near = [f.name for f in functions if src.line_of(f.start) - 1 <= end and start <= src.line_of(f.close_at)]
        src.say('F6', start, 'a comment that is not the legal notice', near[0] if near else None)
    if len(functions) > FUNCTIONS:
        src.say('O3', src.line_of(functions[FUNCTIONS].start),
                'the file has %d functions, and %d is the most' % (len(functions), FUNCTIONS))
    for f in functions:
        after = src.line_of(f.close_at) + 1
        gap = 0
        while after + gap <= len(src.lines) and not src.lines[after + gap - 1].strip():
            gap += 1
        if after + gap <= len(src.lines) and gap != 1:
            src.say('G2', after, '%d empty lines after a function, and it is one' % gap, f.name)


def check_define(src, n, define):
    name, takes, body = define.groups()
    more = n
    while src.directives[more].rstrip().endswith('\\') and more + 1 in src.directives:
        more += 1
        body += ' ' + src.directives[more]
    if not UPPER.match(name):
        src.say('V1', n, "the macro '%s' is not in UPPER_CASE" % name)
    check_operators(src, n, name, body)
    if not takes and (re.match(r'[-+(]*(?:\d|"|\')', body.strip()) or UPPER.fullmatch(body.strip())):
        src.say('H3', n, "the macro '%s' is a constant" % name)
    whole = ' '.join(body.replace('\\', ' ').split())
    fields = not takes and whole.startswith('{') and whole.endswith('}')
    if fields:
        check_text_macro(src, n, more, name)
    if ';' in re.sub(r'"[^"]*"', '', body) and not fields:
        src.say('H3', n, "the macro '%s' is more than one statement" % name)
    if Path(src.path).suffix == '.c':
        src.say('H1', n, "the macro '%s' is defined in a source file" % name)


def check_directives(src):
    depth = 0
    for n in sorted(src.directives):
        line = src.directives[n]
        word = re.match(r'\s*#\s*(\w+)', line)
        if not word or src.directives.get(n - 1, '').rstrip().endswith('\\'):
            continue
        if word.group(1) in ('endif', 'else', 'elif', 'elifdef', 'elifndef'):
            depth -= 1
        if len(line) - len(line.lstrip()) != 4 * max(depth, 0) or line.lstrip()[1:2] == ' ':
            src.say('G3', n, 'the directive is not indented to its level, which is %d' % max(depth, 0))
        if word.group(1) in ('if', 'ifdef', 'ifndef', 'else', 'elif', 'elifdef', 'elifndef'):
            depth += 1
        if word.group(1) == 'undef':
            src.say('H5', n, '#undef')
        define = re.match(r'\s*#\s*define\s+(\w+)(\(?)\s*(.*)', line)
        if define:
            check_define(src, n, define)


def check_guard(src):
    if Path(src.path).suffix == '.h':
        opened = [src.directives[n] for n in sorted(src.directives)][:2]
        guarded = len(opened) == 2 and re.match(r'\s*#\s*ifndef\s+(\w+)', opened[0]) \
            and re.match(r'\s*#\s*define\s+(\w+)\s*$', opened[1])
        if not guarded:
            src.say('H2', 1, 'the header is not protected from double inclusion with #ifndef and #define')
    for n, line in src.directives.items():
        if re.match(r'\s*#\s*pragma\s+once\b', line):
            src.say('H2', n, '#pragma once: protect the header with #ifndef and #define')


def check_file(src, functions):
    check_layout(src, functions)
    check_directives(src)
    check_guard(src)
    check_enums(src)
    check_hidden(src)
    check_includes(src)


def check_enums(src):
    for m in ENUM.finditer(src.code):
        items = [item for item in m.group(1).split(',') if item.strip()]
        valued = [ASSIGNS.search(item) is not None for item in items]
        if any(valued) and not all(valued) and valued != [True] + [False] * (len(items) - 1):
            src.say('V5', src.line_of(m.start()), 'only some elements of the enumeration have a value')


def check_hidden(src):
    for m in HIDDEN.finditer(src.code):
        src.say('V4', src.line_of(m.start()), 'a type hides a pointer')
    for m in CHAIN.finditer(src.code):
        src.say('V4', src.line_of(m.start()), 'more than 2 levels of dereference in one expression')


def check_includes(src):
    code = False
    for n, line in enumerate(src.code.split('\n'), 1):
        bare = line.strip()
        if re.match(r'\s*#\s*include\b', src.lines[n - 1]) and code:
            src.say('H6', n, 'an include after code or a declaration')
        elif bare and not bare.startswith('#'):
            code = True


def check_kind(src, line, text, bare, declared):
    in_header = src.path.endswith('.h')
    if bare.startswith('typedef'):
        last = re.search(r'(\w+)\s*(?:\[[^\]]*\])?\Z', bare)
        name = last if '{' in bare else re.search(r'\(\s*\*\s*(\w+)\s*\)\s*\(', bare) or last
        if name and not name.group(1).endswith('_t'):
            src.say('V1', line, "the type '%s' does not end with _t" % name.group(1))
        if not in_header:
            src.say('H1', line, 'a type is declared in a source file')
    elif re.match(r'(?:(?:%s)\s+)*(?:struct|enum|union)\b[^=(]*\{' % QUALIFIER, bare):
        if not in_header:
            src.say('H1', line, 'a type is declared in a source file')
        start = bare.index('{')
        rest = bare[closing(bare, start) + 1:].strip()
        if rest:
            kind = re.sub(r'\b(?:struct|enum|union)\b(?:\s+\w+)?\s*\Z', 'int ', bare[:start])
            check_variables(src, line, kind + rest, in_header)
    elif re.match(r'(?:struct|enum|union)\s+\w+\Z', bare):
        if not in_header:
            src.say('H1', line, 'a type is declared in a source file')
    elif re.match(r'static_assert\b', bare) or re.match(r'[A-Z_][A-Z0-9_]*\s*\(', bare):
        pass
    elif re.search(r'\)\s*\Z', bare) and not ASSIGNS.search(bare):
        if not in_header:
            src.say('H1', line, 'a function is declared in a source file')
        check_result(src, line, text, None)
    elif DECLARES.match(bare):
        check_global(src, line, bare, declared)


def check_global(src, line, bare, declared):
    in_header = src.path.endswith('.h')
    check_variables(src, line, bare, in_header)
    outside = re.search(r'\b(?:static|extern)\b', bare.split('=')[0])
    named = DECLARES.match(bare)
    if not in_header and not outside and named.group('name') not in declared:
        src.say('G5', line, "'%s' is used in this file alone, and is not static" % named.group('name'))


def check_tags(src, line, bare):
    for m in re.finditer(r'\b(?:struct|union|enum)\s+([A-Za-z_]\w*)', bare):
        if not SNAKE.match(m.group(1)):
            src.say('V1', line, "the tag '%s' is not in snake_case" % m.group(1))
    for m in re.finditer(r'\b(?:struct|union)\b[^{;]*\{', bare):
        for field in shared.split_top(bare[m.end():closing(bare, m.end() - 1)], ';'):
            named = re.search(r'([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*(?::\s*\d+\s*)?\Z', field.strip())
            if named and '{' not in field and not SNAKE.match(named.group(1)):
                src.say('V1', line, "the field '%s' is not in snake_case" % named.group(1))
    for m in re.finditer(r'\benum\b[^{;]*\{([^}]*)\}', bare):
        for item in m.group(1).split(','):
            name = item.split('=')[0].strip()
            if name and not UPPER.match(name):
                src.say('V1', line, "'%s', of an enum, is not in UPPER_CASE" % name)


def check_prototypes(src, statements):
    code = src.code
    for m in re.finditer(r'\(\s*\*\s*(?:(?:const|volatile)\s+)*\w+\s*\)\s*\(([^()]*)\)', code):
        check_parameters(src, src.line_of(m.start()), m.group(1), None)
    for begun, end in statements:
        labels = LABELS.search(code, begun, end)
        text = code[begun:labels.start() if labels else end]
        foreign = bool(labels and re.search(r'\b__asm', labels.group()))
        m = re.search(r'\b([A-Za-z_]\w*)\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)\s*\Z', text)
        if m and not ASSIGNS.search(text) and not re.match(r'\s*(?:typedef|static_assert)\b', text) \
                and m.group(1) not in KEYWORDS and not UPPER.match(m.group(1)):
            check_parameters(src, src.line_of(begun + m.start()), m.group(2), m.group(1), foreign)
            if not SNAKE.match(m.group(1)) and not foreign:
                src.say('F2', src.line_of(begun + m.start()), "the function '%s' is not in snake_case" % m.group(1))


def check_defined(src, functions, declared):
    in_header = src.path.endswith('.h')
    for f in functions:
        static = re.search(r'\bstatic\b', f.prefix)
        exported = re.search(r'\b\w*(?:EXPORT|_API)\b|\bdllexport\b|\bvisibility\b', f.prefix) or f.macro
        if in_header and not re.search(r'\bstatic\s+inline\b|\binline\s+static\b', f.prefix):
            src.say('H1', src.line_of(f.start), "'%s' is defined in a header and is not static inline" % f.name, f.name)
        if not in_header and re.search(r'\binline\b', f.prefix):
            src.say('H1', src.line_of(f.start), "'%s' is static inline in a source file" % f.name, f.name)
        if static and not f.macro:
            check_result(src, src.line_of(f.start), f.prefix + '(' + f.params + ')', f.name)
        if not in_header and not static and not exported and f.name != 'main' and f.name not in declared:
            src.say('G5', src.line_of(f.start), "'%s' is used in this file alone, and is not static" % f.name, f.name)
        for m in [] if in_header else BLOCK_TYPE.finditer(src.code, f.open_at, f.close_at):
            src.say('H1', src.line_of(m.start()), 'a type is declared in a source file', f.name)


def check_outside(src, statements, functions, declared):
    code = src.code
    for begun, end in statements:
        text = ' '.join(code[begun:end].split())
        line = src.line_of(begun + len(code[begun:end]) - len(code[begun:end].lstrip()))
        if text:
            bare = re.sub(r'\[\[[^\]]*\]\]\s*', '', text)
            check_kind(src, line, text, bare, declared)
            check_tags(src, line, bare)
    check_prototypes(src, statements)
    check_defined(src, functions, declared)


def check_variables(src, line, text, in_header):
    first = DECLARES.match(text)
    prefix = re.split(r'[*(]', text[:first.start('name')], maxsplit=1)[0] if first else ''
    for k, piece in enumerate(shared.split_top(text, ',')):
        declared = DECLARES.match(prefix + piece if k else piece)
        if not declared:
            continue
        name = declared.group('name')
        if in_header and ASSIGNS.search(piece) and not re.search(r'\bconstexpr\b', prefix):
            src.say('H1', line, "'%s' is defined in a header and is not constexpr" % name)
        if not constant_in(declared):
            src.say('G4', line, "'%s' is a global variable that is not constant" % name)
        elif not UPPER.match(name):
            src.say('V1', line, "the global constant '%s' is not in UPPER_CASE" % name)


def check_parameters(src, line, params, name, foreign=False):
    count = parameters(params)
    if count < 0:
        src.say('F5', line, 'a function that takes nothing takes void', name)
    elif count > ARGUMENTS and not foreign:
        src.say('F5', line, '%d arguments, and %d is the most' % (count, ARGUMENTS), name)
    for piece in shared.split_top(params, ',') if count > 0 else []:
        piece = re.sub(r'\[\[[^\]]*\]\]|\[[^\]]*\]', '', piece).strip()
        pointer = re.search(r'\(\s*\*\s*(?:(?:const|volatile)\s+)*(\w+)\s*\)', piece)
        words = re.findall(r'[A-Za-z_]\w*', piece)
        own = pointer.group(1) if pointer else words[-1] if len(words) > 1 else None
        kind = [word for word in words if word not in ('const', 'volatile')][:1]
        if not foreign and (pointer or (kind and kind[0] in FUNCTION_TYPES)):
            src.say('V4', line, "the parameter '%s' is a pointer to a function" % own, name)
        if own and not SNAKE.match(own) and own not in KEYWORDS:
            src.say('V1', line, "the parameter '%s' is not in snake_case" % own, name)
        if re.match(r'(?:(?:const|volatile)\s+)*struct\s+\w+(?:\s+\w+)?\s*\Z', piece):
            src.say('F5', line, "the structure '%s' is a copy: give it through a pointer" % piece, name)


def check_operators(src, line, name, body):
    if '##' in body or re.search(r'(?<![#\w])#\s*[A-Za-z_]', body):
        src.say('H5', line, "the macro '%s' uses # or ##" % name)
    if '__VA_ARGS__' in body or re.search(r'\.\.\.', body):
        src.say('H5', line, "the macro '%s' takes ... or uses __VA_ARGS__" % name)


def check_result(src, line, text, function):
    bare = re.sub(r'\[\[[^\]]*\]\]', '', text)
    named = re.search(r'([A-Za-z_]\w*)\s*\(', bare)
    if not named or named.group(1) == 'main' or re.match(r'\(\s*\*', bare[named.end() - 1:]) or LABELS.search(text):
        return
    head = re.sub(r'\b(?:static|inline|extern|const|volatile|constexpr)\b', '', bare[:named.start()])
    if head.split() == ['void'] or re.search(r'\bnodiscard\b', text):
        return
    src.say('F7', line, "'%s' returns a value and is not [[nodiscard]]" % named.group(1), function or named.group(1))


def check_bound(say, kind, head, line):
    inner = head.strip()[1:-1] if head.strip().startswith('(') else head
    parts = shared.split_top(inner, ';')
    if kind == 'for' and len(parts) == 3 and not parts[1].strip():
        say('C5', line, 'a for loop with no condition')
    elif kind == 'while' and ENDLESS.match(head.strip()):
        say('C5', line, 'a while loop with a condition that is always true')


def check_assertions(src, f, lines):
    code = src.code
    found = list(ASSERTION.finditer(code, f.open_at, f.close_at))
    if lines > ASSERTED and not found:
        src.say('F8', src.line_of(f.open_at), 'the body is %d lines, and holds no assertion' % lines, f.name)
    for m in found:
        held = code[m.end():closing(code, m.end() - 1)]
        if ASSIGNS.search(held) or re.search(r'\+\+|--', held):
            src.say('F8', src.line_of(m.start()), 'an assertion with a side effect', f.name)


class Walk:
    def __init__(self, src, f):
        self.src, self.f, self.code = src, f, src.code
        self.tokens = tokens_of(self.code, f.open_at + 1, f.close_at)
        self.blocks = [block_of(1, 0, 0, False, False)]
        self.extra, self.chain, self.allowed, self.ended, self.i = 0, {}, set(), 0, 0

    def say(self, rule, line, what):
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
                self.say('L2', n, 'indented by %d, and its level is %d' % (column, expected))
        elif n == self.ended:
            self.say('L1', n, 'more than one statement on the line')
        return n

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
            self.say('L4', n, 'a closing bracket is not first on its line')
        elif self.column(at) != 4 * block['opened']:
            self.say('L2', n, 'a closing bracket is not at the level of what it closes')
        self.extra = 0
        self.i += 1
        if block['do'] and self.next_word() == 'while':
            end = closing(self.code, self.tokens[self.i + 1][1])
            check_bound(self.say, 'while', self.code[self.tokens[self.i + 1][1]:end + 1], n)
            self.skip_to(end + 1)
        elif self.i < len(self.tokens) and self.src.line_of(self.tokens[self.i][1]) == n \
                and self.next_word() != 'else':
            self.say('L4', n, 'a closing bracket is followed by something that is not an else')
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
            self.say('L1', n, 'a condition and an assignment on one line')
        if text.count('?') > 1:
            self.say('C2', n, 'nested or chained ternaries')
        check_bound(self.say, kind, text, n)
        return last

    def branches(self, word, own, n):
        if word == 'if':
            self.chain[own] = 1
        elif word == 'else':
            self.chain[own] = self.chain.get(own, 1) + 1
            if self.chain[own] == BRANCHES + 1:
                self.say('C1', n, 'more than %d branchings in one if' % BRANCHES)
        if word != 'else' and self.nested() + 1 > DEPTH:
            self.say('C1', n, 'conditional branchings nested %d deep, and %d is the most' % (self.nested() + 1, DEPTH))

    def control(self, word, at):
        own = self.level()
        n = self.starts(at, own)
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
                self.say('L1', n, 'a condition and its statement on one line')
            self.coded()
            self.extra += 1
        self.ended = 0

    def control_block(self, kind, own, last):
        brace = self.tokens[self.i][1]
        line = self.src.line_of(brace)
        if line != self.src.line_of(last):
            self.say('L4', line, 'an opening bracket is at the end of the line it belongs to')
        elif self.src.lines[line - 1].rstrip()[-1:] != '{' and self.code[brace + 1:self.code.find('\n', brace)].strip():
            self.say('L4', line, 'an opening bracket is not at the end of its line')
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
            self.say('L5', n, 'a variable is declared in the block of a switch')
        elif self.extra or self.blocks[-1]['coded']:
            self.say('L5', n, 'a variable is declared after a statement of its block')
        else:
            self.blocks[-1]['last'] = self.src.line_of(end)
        kind = [word for word in re.findall(r'[A-Za-z_]\w*', text) if word not in ('const', 'volatile', 'static')][:1]
        if re.search(r'\(\s*\*', text.split('=')[0]) or (kind and kind[0] in FUNCTION_TYPES):
            self.say('V4', n, "the local variable '%s' is a pointer to a function" % declares.group('name'))
        if top_level(text, ','):
            self.say('L5', n, 'more than one variable declared on a line')
        name = declares.group('name')
        if not SNAKE.match(name) and not (UPPER.match(name) and constant_in(declares)):
            self.say('V1', n, "'%s' is not in snake_case" % name)

    def expression(self, text, n):
        self.coded()
        if top_level(text, ','):
            self.say('L1', n, 'several statements joined by a comma')
        if len(ASSIGNS.findall(re.sub(r'\([^()]*\)|\[[^\]]*\]|\{[^{}]*\}', '', text))) > 1:
            self.say('L1', n, 'several assignments on one line')
        if text.count('?') > 1:
            self.say('C2', n, 'nested or chained ternaries')
        elif top_level(text, '?') and not re.search(r'(?<![=!<>])=(?!=)', text) and not text.startswith('return'):
            self.say('C2', n, 'a ternary used to control the flow')

    def statement(self, at):
        n = self.starts(at, self.level())
        end = self.end_of(at)
        text = ' '.join(self.code[at:end].split())
        if text.startswith('goto') and re.match(r'goto\b', text):
            self.say('C3', n, 'goto')
        declares = not re.match(r'(?:return|goto|break|continue)\b', text) and DECLARES.match(text)
        if declares:
            self.declaration(declares, text, n, end)
        elif text:
            self.expression(text, n)
        self.extra = 0
        self.ended = self.src.line_of(end)
        self.skip_to(end)

    def walk(self):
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


def check_function(src, f):
    first, opens, closes = src.line_of(f.start), src.line_of(f.open_at), src.line_of(f.close_at)
    if not SNAKE.match(f.name):
        src.say('F2', first, "the function '%s' is not in snake_case" % f.name, f.name)
    if not f.macro:
        check_parameters(src, first, f.params, f.name)
    if closes - opens - 1 > LINES:
        src.say('F4', opens, 'the body is %d lines, and %d is the most' % (closes - opens - 1, LINES), f.name)
    check_assertions(src, f, closes - opens - 1)
    if src.lines[opens - 1].strip() != '{':
        src.say('L4', opens, "a function's opening bracket is alone on its line", f.name)
    if src.lines[closes - 1].strip() != '}':
        src.say('L4', closes, "a function's closing bracket is alone on its line", f.name)
    walk = Walk(src, f)
    walk.walk()
    empty = blank_lines(src, opens + 1, closes - 1)
    for n in empty:
        if n not in walk.allowed:
            src.say('L6', n, 'an empty line inside a function', f.name)
    for n in sorted(walk.allowed - set(empty)):
        src.say('L6', n, 'no empty line after the declarations', f.name)


def file_faults(path, text, declared):
    src = Source(path, text)
    FUNCTION_TYPES.update(TYPED_POINTER.findall(src.code))
    functions, statements = file_scope(src)
    check_lines(src)
    check_file(src, functions)
    check_outside(src, statements, functions, declared)
    advanced.advanced_faults(src, functions, statements)
    for f in functions:
        check_function(src, f)
    return src.found


def checked_files():
    return sorted(path for path in shared.ours(ROOT)
                  if path.endswith(('.c', '.h')) and not path.startswith('third_party/'))


def prototypes():
    names = set()
    for path in checked_files():
        if path.endswith('.h'):
            src = Source(path, (ROOT / path).read_text(encoding='utf-8'))
            names.update(re.findall(r'\b([A-Za-z_]\w*)\s*\(', src.code))
            FUNCTION_TYPES.update(TYPED_POINTER.findall(src.code))
            names.update(re.findall(r'\bextern\b[^;(]*?\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*;', src.code))
    return names


PROVES = {
    'A2': 'long f(void);\n',
    'V5': 'enum color { RED, GREEN = 2, BLUE };\n',
    'H6': 'int32_t f(void);\n#include <stdint.h>\n',
    'F3': 'int a_function_with_a_name_long_enough(void);' + ' ' * 40 + 'int x;\n',
    'F4': 'int f(void)\n{\n' + '    g();\n' * 21 + '}\n',
    'F5': 'int f(int a, int b, int c, int d, int e);\n',
    'F6': 'int f(void)\n{\n    /* why */\n    return (0);\n}\n',
    'L1': 'int f(int a)\n{\n    if (a) return (1);\n    return (0);\n}\n',
    'L2': 'int f(void)\n{\n  return (0);\n}\n',
    'L3': 'int f(int a,int b);\n',
    'L4': 'int f(int a)\n{\n    if (a)\n    {\n        g();\n    }\n    return (0);\n}\n',
    'L5': 'int f(void)\n{\n    int a = 1, b = 2;\n\n    return (a + b);\n}\n',
    'L6': 'int f(void)\n{\n    g();\n\n    return (0);\n}\n',
    'V1': 'typedef int age;\n',
    'V3': 'int f(char* name);\n',
    'C1': 'int f(int a)\n{\n    while (a)\n        for (;;)\n            if (a)\n'
          '                g();\n    return (0);\n}\n',
    'C2': 'int f(int a)\n{\n    a ? g() : h();\n    return (0);\n}\n',
    'C3': 'int f(void)\n{\n    goto out;\n    return (0);\n}\n',
    'G4': 'int counter;\n',
    'H1': 'const int LIMIT = 4;\n',
    'H3': '#define LOOP_COUNTER 0\n',
    'H4': '#define POSITION_FIELDS { float x; float y; }\n',
    'F2': 'static inline int doIt(void)\n{\n    return (0);\n}\n',
    'G2': 'static inline int f(void)\n{\n    return (0);\n}\nstatic inline int g(void)\n{\n    return (1);\n}\n',
    'G3': '#ifdef A\n#define B(x) (x)\n#endif\n',
    'O3': 'static inline int f(void)\n{\n    return (0);\n}\n\n' * 6,
    'F7': 'int f(void);\n',
    'F8': 'void f(void)\n{\n' + '    g();\n' * 11 + '}\n',
    'V4': 'int f(char ***names);\n',
    'C5': 'void f(void)\n{\n    for (;;)\n        g();\n}\n',
    'H5': '#undef LIMIT\n',
}
PROVES_IN_C = (
    ('G5', 'int f(void)\n{\n    return (0);\n}\n'),
    ('H1', 'typedef int age_t;\n'),
    ('H1', 'static const struct {\n    int a;\n} T[] = {{1}};\n'),
    ('H1', 'struct p;\n'),
    ('H1', 'static int f(void)\n{\n    return (sizeof(struct {\n        int a;\n    }));\n}\n'),
    ('G5', 'const int LIMIT = 4;\n'),
    ('A3', 'static _Atomic int count;\n'),
    ('A3', '#include <threads.h>\n'),
    ('A3', 'static void f(atomic_int *a)\n{\n    atomic_store(a, 1);\n}\n'),
    ('A3', 'static atomic_int count;\n\nstatic void f(void)\n{\n    count++;\n}\n'),
    ('A4', 'static int f(int a)\n{\n    return (__builtin_expect(a, 0));\n}\n'),
    ('A4', '[[gnu::packed]] struct p;\n'),
    ('A5', 'static void f(void)\n{\n    __asm__("pause");\n}\n'),
    ('A5', 'static void f(int *a)\n{\n#if defined(__x86_64__)\n    *a = 1;\n#endif\n}\n'),
    ('F7', 'static int f(void)\n{\n    return (0);\n}\n'),
    ('F8', 'static void f(int a)\n{\n    assert(a++ > 0);\n}\n'),
    ('V4', 'static void f(void)\n{\n    int (*pick)(int) = g;\n\n    pick(1);\n}\n'),
    ('V4', 'static int32_t f(const struct a *a)\n{\n    return (a->b->c->d);\n}\n'),
    ('C5', 'static void f(void)\n{\n    while (1)\n        g();\n}\n'),
    ('C5', 'static void f(void)\n{\n    do {\n        g();\n    } while (true);\n}\n'),
    ('L5',
     'static void f(int a)\n{\n    g();\n    if (a) {\n        g();\n        int b = a;\n\n        h(b);\n    }\n}\n'),
    ('L5', 'static void f(int a)\n{\n    switch (a) {\n        case 1:\n            int b = a;\n\n'
           '            h(b);\n    }\n}\n'),
)
PROVES_IN_HEADER = (
    ('G1', 'int f(void);\n'),
    ('H2', 'int f(void);\n'),
    ('H2', '#pragma once\n'),
    ('H3', '#define LIMIT OTHER_LIMIT\n'),
    ('V1', 'int f(int Count);\n'),
    ('V1', 'struct Point;\n'),
    ('V1', 'typedef struct {\n    int Count;\n} point_t;\n'),
    ('F2', 'int doIt(void);\n'),
    ('F5', 'int f(struct point p);\n'),
    ('V4', 'void f(int (*pick)(int));\n'),
    ('V4', 'typedef int (*pick_t)(int);\nvoid f(pick_t pick);\n'),
    ('V4', 'typedef struct node *node_t;\n'),
    ('H5', '#define JOIN(a, b) a ## b\n'),
    ('H5', '#define NAME(a) #a\n'),
    ('H5', '#define LOG(...) g(__VA_ARGS__)\n'),
)
CLEAN_SOURCE = ('static const struct p X = {1};\nextern const struct p Y;\nstatic const x_t A = (x_t){1};\n'
                'static_assert(sizeof(struct p) == 8);\n\n[[nodiscard]] static struct p make(void)\n{\n'
                '    return ((struct p){1});\n}\n')
CLEAN = ('[[nodiscard]] static int32_t add_them(int32_t first, int32_t second)\n{\n'
         '    int32_t sum = first + second;\n\n'
         '    assert(sum >= first);\n    if (sum < 0)\n        return (0);\n'
         '    for (int32_t i = 0; i < 2; i++) {\n        int32_t step = i;\n\n        sum += step;\n    }\n'
         '    while (sum > 10)\n        sum--;\n    switch (sum) {\n        case 1:\n            sum++;\n    }\n'
         '    return (sum);\n}\n\n#define POSITION_FIELDS { \\\n    float x; \\\n    float y; \\\n}\n')
CLEAN_HEADER = ('[[nodiscard]] static inline int32_t pick(int32_t first)\n{\n    int32_t second = first;\n\n'
                '    return (second);\n}\n\n'
                '#define SET(a, b) ((a) = (b))\nextern const int32_t LIMIT;\n'
                'extern int32_t (*const HANDLER)(int32_t);\nconstexpr int32_t COUNT = 4;\n'
                'static constexpr int32_t (*PICK)(int32_t) = pick;\nvoid set(char **words);\n'
                'typedef int32_t (*run_t)(int32_t);\nstatic constexpr struct row { run_t run; } ROWS[] = {{pick}};\n')


def noticed(text, guard=None):
    lines = (shared.HERE / '.toolchain' / 'header.txt').read_text(encoding='utf-8').splitlines()
    notice = '/*\n' + ''.join(('** ' + line).rstrip() + '\n' for line in lines) + '*/\n'
    notice = notice.replace('<year>', '2026').replace('<holder>', 'A holder')
    if not guard:
        return notice + text
    inner, carried = [], False
    for line in text.split('\n'):
        inner.append('    ' + line if carried or line.startswith('#') else line)
        carried = line.endswith('\\')
    return notice + '#ifndef %s\n    #define %s\n\n' % (guard, guard) + '\n'.join(inner) + '\n#endif\n'


def self_test():
    wrong = []
    for path, proves in (('x.h', PROVES.items()), ('x.c', PROVES_IN_C), ('x.h', PROVES_IN_HEADER)):
        for rule, text in proves:
            if rule not in {f[2] for f in file_faults(path, text, set())}:
                wrong.append('%s is not found in what infringes it' % rule)
    stray = [f for f in file_faults('x.h', noticed(CLEAN, 'X_H'), set()) if f[2] != 'H1']
    stray += file_faults('x.h', noticed(CLEAN_HEADER, 'X_H'), set())
    stray += file_faults('x.c', noticed(CLEAN_SOURCE), set())
    if stray:
        wrong.append('clean C is reported: %s' % stray)
    return wrong


def configure(root):
    global ROOT, CONFIG, COLUMNS, LINES, FUNCTIONS, ARGUMENTS, BRANCHES, DEPTH, ASSERTED
    ROOT, CONFIG = root, shared.config_of(root)
    limits = CONFIG['style']
    COLUMNS, LINES, FUNCTIONS, ARGUMENTS = limits['columns'], limits['lines'], limits['functions'], limits['arguments']
    BRANCHES, DEPTH, ASSERTED = limits['branches'], limits['depth'], limits['asserted']


def main():
    configure(shared.arguments().root)
    wrong = self_test()
    if wrong:
        shared.die('the checker itself: %s' % '; '.join(wrong))
    paths = checked_files()
    declared = prototypes()
    listed, faults = exceptions.listed(style_exceptions(exceptions.entries_of(CONFIG, 'style', ROOT)), 'style', RULES)
    found = []
    for path in paths:
        found += file_faults(path, (ROOT / path).read_text(encoding='utf-8'), declared)
    kept = ['%s:%d: %s %s' % (path, line, rule, what) for path, line, rule, what, function in sorted(found)
            if not excused(listed, rule, path, function)]
    shared.report(kept + faults + exceptions.stale(listed), len(paths))


def style_exceptions(entries):
    return [entry for entry in entries
            if entry.get('rule') not in ELSEWHERE and not CHECKED.match(str(entry.get('rule')))]


def excused(listed, rule, path, function):
    found = False
    for entry in listed:
        where, _, name = entry['path'].partition(':')
        if entry['rule'] == rule and fnmatch.fnmatch(path, where) and name in ('', function or ''):
            found = exceptions.used(entry)
    return found


if __name__ == '__main__':
    main()
