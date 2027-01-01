# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""directives checks the preprocessor: the macros, the include guard, the level of
each directive and the place of each include.

BEGUN      The first line of a directive, up to the word after its name. Each
           other check reads only this line, so a comment or a backslash
           there would hide the directive. #else and #endif have no such word.
           A `#` with nothing behind it does nothing, and hides nothing.
CUT        The next line goes on with the word, or opens the parameters of a
           macro. With a space there, the word is whole.
described  A macro for a type and 1 for its text are the case of H5. Both must
           be there, in a public header.
VALUE      A part of a constant. JOINS has what can stand between 2 of them.
is_export  A macro that writes 1 export or 1 import. Another program finds it
           by its name, so the name comes from the argument.
is_type    A macro that gives 1 type holds more than 1 `;`, and is no list of
           statements.
"""
import re
from pathlib import Path

from core.languages import HEADERS
from syntax.c.c_source import BASE, UPPER, closing

SOURCES = ('.c', '.cpp')
BEGUN = re.compile(r'\s*#(?:\s*\Z|\s*(?:(?:else|endif)\b(?!\\)|[a-z]\w*(?:\s*\Z|\s+(?![\s\\]|/[/*])|(?=[^\w\s\\/]))))')
CUT = re.compile(r'\s*#\s*(?:\w+\s+\w+\\\s*\n\w|define\s+\w+\\\s*\n\()')
DEFINE = re.compile(r'\s*#\s*define\s+(\w+)(\(?)\s*(.*)')
GUARD = re.compile(r'\s*#\s*ifndef\s+(\w+)\s*\n\s*#\s*define\s+\1\s*\Z')
VALUE = re.compile(r'(?:u8|[uUL])?["\'][s]*["\']|(?<![\w.])\.?\d(?:[eEpP][+-]|[\w.\'])*|'
                   r'\b(?:true|false|nullptr|sizeof|alignof|U?INT\w*_C(?=\s*\()|[A-Z_][A-Z0-9_]*\b(?!\s*\())')
JOINS = re.compile(r'\b(?:%s|const|volatile|int|long|char|short)\b|[-+*/%%&|^~!<>=?:()\s]+' % BASE)
DESCRIBED = re.compile(r'\b\w+##_desc\b')
TYPES = re.compile(r'typedef (?:struct|union|enum) \w+(?: ?: ?\w+)? __VA_ARGS__ \w+')
NAMES = re.compile(r'\[\[(?:(?:clang::(?:import_module\("\w+"\)|(?:import|export)_name\(#\w+\))),? ?)+\]\]')
EXPORTS = re.compile(r'\b[A-Z][A-Z0-9_]+\b|\bdllexport\b|\bvisibility\b')
DESCRIBES = re.compile(r'static const(?:expr)? char \w+##\w+\[\] =(?: (?:#\w+|"[^"]*"|[A-Z]\w*\(\w+\)))+')


def check_text_macro(src, first, last, name):
    lines = [src.directives[n].rstrip().removesuffix('\\').rstrip() for n in range(first, last + 1)]
    indent = len(lines[0]) - len(lines[0].lstrip())
    items = [re.sub(r'\([^()]*\)|\[[^\[\]]*\]', '', x) for x in lines[1:-1]]
    if not lines[0].endswith('{') or len(lines) < 3 or lines[-1] != ' ' * indent + '}' \
            or any(len(x) - len(x.lstrip()) != indent + 4 for x in lines[1:-1]) \
            or any(not x.strip() or x.count(';') + x.count(',') > 1 for x in items):
        src.say('H4', first, "the macro '%s' does not put each item of its text on its own line" % name)


def gives_constant(text):
    return bool(VALUE.search(text)) and not JOINS.sub('', VALUE.sub('', text))


def is_type(text):
    begun = re.match(r'(?:struct|union|enum)\b[^{}();]*\{', text)
    return bool(begun) and text.endswith('}') and closing(text, begun.end() - 1) == len(text) - 1 \
        and not re.search(r'\)\s*\{', text)


def items_of(text):
    parts, begun, at = [], 0, 0
    while at < len(text):
        if text[at] in '({':
            at = closing(text, at)
        if at >= len(text) - 1 or text[at] in ';}':
            parts.append(text[begun:at + 1].strip(' ;'))
            begun = at + 1
        at += 1
    return [part for part in parts if part]


def is_export(text):
    if NAMES.fullmatch(text):
        return True
    shown = [part for part in items_of(text) if not part.startswith('static ')]
    head = shown[0].partition('{')[0] if len(shown) == 1 else ''
    return bool(EXPORTS.search(head)) and '##' in head and '...' not in text and '__VA_ARGS__' not in text


def last_line(src, n):
    while src.directives[n].rstrip().endswith('\\') and n + 1 in src.directives:
        n += 1
    return n


def macro_text(src, n, body):
    more = last_line(src, n)
    return more, ' '.join([body, *(src.directives[at] for at in range(n + 1, more + 1))])


def described(src):
    if not src.path.startswith('include/'):
        return set()
    texts = {}
    for n, line in src.directives.items():
        define = DEFINE.match(line)
        if define and define.group(2):
            body = macro_text(src, n, define.group(3))[1]
            texts[define.group(1)] = ' '.join(body.replace('\\', ' ').partition(')')[2].split())
    types = {name.removesuffix('_TYPE') for name, text in texts.items() if TYPES.fullmatch(text)
             and name.endswith('_TYPE')}
    pairs = {name for name, text in texts.items() if DESCRIBES.fullmatch(text)
             and name.partition('_DESC')[0] in types and '_DESC' in name}
    whole = {name for name, text in texts.items() if text == '#__VA_ARGS__'}
    return pairs | (whole if pairs else set()) | {name + '_TYPE' for name in types if name + '_DESC' in pairs}


def check_define(src, n, define, pairs):
    name, takes, body = define.groups()
    more, body = macro_text(src, n, body)
    if not UPPER.match(name):
        src.say('V1', n, "the macro '%s' is not in UPPER_CASE" % name)
    if not takes and gives_constant('\n'.join(src.macros.split('\n')[n - 1:more])):
        src.say('H3', n, "the macro '%s' is a constant" % name)
    whole = ' '.join(body.replace('\\', ' ').split())
    fields = not takes and whole.startswith('{') and whole.endswith('}')
    if fields:
        check_text_macro(src, n, more, name)
    given = whole.partition(')')[2].strip() if takes else whole
    if is_export(given):
        return
    if name not in pairs:
        check_operators(src, n, name, DESCRIBED.sub('', body) if src.path.startswith('include/') else body)
    if ';' in re.sub(r'"[^"]*"', '', body) and not fields and not is_type(given):
        src.say('H3', n, "the macro '%s' is more than one statement" % name)
    if Path(src.path).suffix in SOURCES:
        src.say('H1', n, "the macro '%s' is defined in a source file" % name)


def check_directives(src):
    depth, pairs = 0, described(src)
    for n in src.uneven:
        src.say('G3', n, 'a function, a type, a namespace, a block or a statement begins in 1 branch of this '
                       '#if, and ends in another one')
    for n in sorted(src.directives):
        line = src.directives[n]
        if src.directives.get(n - 1, '').rstrip().endswith('\\'):
            continue
        word = re.match(r'\s*#\s*(\w+)', line)
        if not BEGUN.match(line) or CUT.match(line + '\n' + src.directives.get(n + 1, '')):
            src.say('G3', n, 'a comment or a backslash cuts the start of this directive: write #, its name and the '
                           'next word together')
        if not word:
            continue
        if word.group(1) in ('endif', 'else', 'elif', 'elifdef', 'elifndef'):
            depth -= 1
        if len(line) - len(line.lstrip()) != 4 * max(depth, 0) or line.lstrip()[1:2] == ' ':
            src.say('G3', n, 'the directive is not indented to its level, which is %d' % max(depth, 0))
        if word.group(1) in ('if', 'ifdef', 'ifndef', 'else', 'elif', 'elifdef', 'elifndef'):
            depth += 1
        if word.group(1) == 'undef':
            src.say('H5', n, '#undef')
        define = DEFINE.match(line)
        if define:
            check_define(src, n, define, pairs)


def check_guard(src):
    if src.path.endswith(HEADERS):
        opened = [src.directives[n] for n in sorted(src.directives)][:2]
        guarded = len(opened) == 2 and GUARD.match('\n'.join(opened))
        if not guarded:
            src.say('H2', 1, 'the header is not protected from double inclusion with #ifndef and #define')
    for n, line in src.directives.items():
        if re.match(r'\s*#\s*pragma\s+once\b', line):
            src.say('H2', n, '#pragma once: protect the header with #ifndef and #define')


def check_includes(src):
    code = False
    for n, line in enumerate(src.code.split('\n'), 1):
        bare = line.strip()
        if re.match(r'\s*#\s*include\b', src.lines[n - 1]) and code:
            src.say('H6', n, 'an include after code or a declaration')
        elif bare and not bare.startswith('#'):
            code = True


def check_operators(src, line, name, body):
    if '##' in body or re.search(r'(?<![#\w])#\s*[A-Za-z_]', body):
        src.say('H5', line, "the macro '%s' uses # or ##" % name)
    if '__VA_ARGS__' in body or re.search(r'\.\.\.', body):
        src.say('H5', line, "the macro '%s' takes ... or uses __VA_ARGS__" % name)
