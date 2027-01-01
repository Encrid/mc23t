# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""headers reads the header of a file: what the file gives, and why.

src/guidelines/documentation_style.md gives its form. In a file of C it follows
the legal notice and an empty line. Zig has no comment of several lines, so
each line starts with 2 slashes there. In C# each line starts with a tab.
The lines keep their place in the file, so a fault names the right line.

FORMS       The comment of [languages] decides: C++ has the one of C.
LEADS       The characters before the text of each line.
header_of   Gives the lines of the header, with an empty line for each line
            above it, and the text of the code below it. None: no header.
rows_with   The names of the rows of a header whose text has these words.
document_of Gives the header as the lines of a document. A row of a name
            becomes an item of a list, and an example becomes empty lines.
"""
import re

from core.languages import LANGUAGES, language_named

BAR = '=' * 79
DOCSTRING = re.compile(r'(?:#[^\n]*\n)+"""(?P<text>.*?)"""\n', re.S)
BLOCK = re.compile(r'/\*\n.*?\*/\n\n/\*\n%s\n\n(?P<text>.*?)\n\n%s\n\*/\n' % (BAR, BAR), re.S)
LINES = r'(?:%(m)s[^\n]*\n)+\n%(m)s %(b)s\n%(m)s\n(?P<text>(?:%(m)s[^\n]*\n)+?)%(m)s\n%(m)s %(b)s\n'
TABBED = re.compile(r'(?://[^\n]*\n)+\n/\*\n%s\n\n(?P<text>(?:(?:\t[^\n]*)?\n)+?)\n%s\n\*/\n' % (BAR, BAR))
FORMS = {'docstring': DOCSTRING, 'block': BLOCK, 'tabbed': TABBED, 'slashes': re.compile(LINES % {'m': '//', 'b': BAR}),
         'semicolons': re.compile(LINES % {'m': ';;', 'b': BAR})}
LEADS = {'slashes': 3, 'semicolons': 3, 'tabbed': 1}
ROW = re.compile(r'(\S(?:[^\n]*?\S)??) {2,}(?=\S)')
SOURCES = 'Sources:'


def header_of(path, text):
    language = language_named(path)
    form = LANGUAGES[language]['comment'] if language else None
    found = FORMS[form].match(text) if form else None
    if not found:
        return None
    lines = found.group('text').rstrip('\n').split('\n')
    lines = [line[LEADS.get(form, 0):] for line in lines]
    return [''] * text.count('\n', 0, found.start('text')) + lines, text[found.end():]


def document_of(lines):
    found, example = [], False
    for before, line in zip([''] + lines, lines):
        example = line.startswith(' ') and (example or not before.strip())
        row = ROW.match(line)
        found.append('' if example else '- ' + line[row.end():] if row else line)
    return found


def rows_with(path, text, words):
    found = header_of(path, text.replace('\r\n', '\n'))
    lines = found[0] if found else []
    rows = [*named_rows(lines), (len(lines) + 1, '')]
    return {name for (start, names), (end, _) in zip(rows, rows[1:])
            if words in ' '.join(' '.join(lines[start - 1:end - 1]).split()) for name in names.split(', ')}


def named_rows(lines):
    found = []
    for n, line in enumerate(lines, 1):
        if line.startswith(SOURCES):
            break
        row = ROW.match(line)
        if row:
            found.append((n, row.group(1)))
    return found
