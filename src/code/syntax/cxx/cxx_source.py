# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""cxx_source gives the text of a file of C++ to the checks that read text.

No form of the text moves a character, so a place in one is a place in all.

names      The code with no comment and no text, in the words of C++.
code       names, in the words of C, so the checks of C can read it. A name
           with its namespace and its template arguments is 1 word. The
           head of a template is `static inline`, since each unit can have it.
words      names, with the lines of each #define. A macro can hold a word that
           the guide refuses.
spaces     The namespaces, with the places of their brackets.
templates  The heads of the templates: the parameters, and the clause requires.
functions_of  A definition can have the namespace before its name.
Record     A structure: its name, its bases and the places of its brackets.
"""
import re

from syntax.c.c_source import Source, closing, file_scope, same_length

RAW = re.compile(r'\b(?:u8|[uUL])?R"([^()\\\s]{0,16})\(.*?\)\1"', re.S)
SPACE = re.compile(r'\b(?:inline\s+)?namespace\b([\w\s:]*)\{')
TEMPLATE = re.compile(r'\btemplate\s*<')
REQUIRES = re.compile(r'\s*(requires\b[^\n;{}]*)')
ARGUMENTS = re.compile(r'(?<=\w)<(?=[\w(:>\s])[^<>;{}=]*>(?!>?=)')
CONCEPT = re.compile(r'\bconcept\s+(\w+)\s*=')
LINKED = re.compile(r'\bstatic\s+(?:constexpr|consteval)\b(?=[^=;{}()]*\()')
RECORD = re.compile(r'(?<!enum )\b(struct|union|class)\s+((?:[A-Z][A-Z0-9_]*\s+)?)(\w+)\s*'
                    r'(final\b)?\s*(?::(?!:)([^{};]*))?\{')
MEMBER = re.compile(r'[A-Za-z_]\w*')


def replaced(text, start, end, word=''):
    return text[:start] + word + same_length(text[start + len(word):end]) + text[end:]


def closed_angle(code, at):
    depth = 0
    for n in range(at, len(code)):
        depth += (code[n] == '<') - (code[n] == '>' and code[n - 1] != '-')
        if not depth:
            return n
    return len(code) - 1


def no_raw_text(text):
    def short(found):
        kept = found.group().split('\n')
        first = '"' + 's' * max(len(kept[0]) - 2, 0) + '"'
        return '\n'.join([first] + [' ' * len(line) for line in kept[1:]])
    return RAW.sub(short, text)


class Template:
    def __init__(self, start, params, requires, end):
        self.start, self.params, self.requires, self.end = start, params, requires, end


class Record:
    def __init__(self, found, end):
        self.names = found.string
        self.word, self.macro, self.name = found.group(1), found.group(2).strip(), found.group(3)
        self.final, self.bases = bool(found.group(4)), (found.group(5) or '').strip()
        self.begun, self.open_at, self.close_at = found.start(), found.end() - 1, end
        self.first = max(self.names.rfind(char, 0, self.begun) for char in ';{}') + 1


def functions_of(src):
    functions, statements = file_scope(src)
    for f in functions:
        f.space, _, f.name = src.names[f.name_at:f.name_at + len(f.name)].rpartition('::')
    return functions, statements


class CxxSource(Source):
    def __init__(self, path, text, limits=None, function_types=()):
        super().__init__(path, no_raw_text(text), limits, function_types)
        self.text, self.lines = text, text.split('\n')
        self.names, self.words = self.code, self.with_macros()
        self.is_source = path.endswith('.cpp')
        self.spaces, self.templates, self.concepts = [], [], []
        self.no_namespaces()
        self.no_templates()
        self.records = [Record(m, closing(self.names, m.end() - 1)) for m in RECORD.finditer(self.names)
                        if not self.in_template_head(m.start())]
        self.in_words_of_c()

    def with_macros(self):
        lines, plain = self.code.split('\n'), self.plain.split('\n')
        carried = False
        for n in sorted(self.directives):
            carried = carried and n - 1 in self.directives or bool(re.match(r'\s*#\s*define\b', plain[n - 1]))
            if carried:
                lines[n - 1] = re.sub(r'^\s*#\s*define\s+\w+', lambda m: same_length(m.group()), plain[n - 1])
            carried = carried and plain[n - 1].rstrip().endswith('\\')
        return '\n'.join(lines)

    def in_template_head(self, at):
        return any(one.start <= at < one.end for one in self.templates)

    def no_namespaces(self):
        for m in SPACE.finditer(self.names):
            end = closing(self.names, m.end() - 1)
            self.spaces.append((''.join(m.group(1).split()), m.start(), m.end() - 1, end))
            self.code = replaced(replaced(self.code, m.start(), m.end()), end, end + 1)

    def no_templates(self):
        for m in TEMPLATE.finditer(self.names):
            last = closed_angle(self.names, m.end() - 1)
            clause = REQUIRES.match(self.names, last + 1)
            end = clause.end() if clause else last + 1
            self.templates.append(Template(m.start(), self.names[m.end():last], clause, end))
            named = CONCEPT.match(self.names, end + len(self.names[end:]) - len(self.names[end:].lstrip()))
            if named:
                stop = self.end_of_statement(named.end())
                self.concepts.append((named.group(1), named.start(), stop))
                self.code = replaced(self.code, m.start(), stop + 1)
            else:
                self.code = replaced(self.code, m.start(), end, 'static inline')

    def end_of_statement(self, at):
        while at < len(self.names) - 1 and self.names[at] != ';':
            at = closing(self.names, at) + 1 if self.names[at] in '([{' else at + 1
        return at

    def in_words_of_c(self):
        code, before = self.code.replace('->', '\x01\x01'), None
        while before != code:
            before, code = code, ARGUMENTS.sub(lambda m: same_length(m.group(), '_'), code)
        code = re.sub(r'(?<![\w:]) ?::(?=\w)|::', lambda m: '_' * len(m.group()), code.replace('\x01\x01', '->'))
        code = re.sub(r'\benum\s+class\b|\bconstinit\b', lambda m: 'enum'.ljust(len(m.group()))
                      if m.group()[0] == 'e' else same_length(m.group()), code)
        code = re.sub(r'\busing\b[^;{}]*;', lambda m: same_length(m.group()), re.sub(r'\bclass\b', 'union', code))
        code = re.sub(r'\[\[(?:un)?likely\]\]', lambda m: same_length(m.group()), code)
        code = re.sub(r'\b_BitInt\(\w+\)', lambda m: re.sub(r'\W', '_', m.group()), code)
        code = re.sub(r'\bnew (?=\()', 'new_', code)
        linked = 'static' if self.is_source else 'static inline'
        code = LINKED.sub(lambda m: linked.ljust(len(m.group())), code)
        self.code = re.sub(r'(?<=\bif) constexpr(?= \()', ' ' * 10, code)

    def without(self, records, bodies):
        for one in records:
            self.code = replaced(self.code, one.first, self.names.find(';', one.close_at) + 1)
        for _, begun, _, end, _ in bodies:
            self.code = replaced(self.code, begun, end + 1)
