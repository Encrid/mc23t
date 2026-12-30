# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""headers reads the header of a file: what the file gives, and why.

src/guidelines/documentation_style.md gives its form. In a file of C it follows
the legal notice and an empty line. Zig has no comment of several lines, so
each line starts with 2 slashes there. In C# each line starts with a tab.
The lines keep their place in the file, so a fault names the right line.

LEADS       The characters before the text of each line.
header_of   Gives the lines of the header, with an empty line for each line
            above it, and the text of the code below it. None: no header.
document_of Gives the header as the lines of a document. A row of a name
            becomes an item of a list, and an example becomes empty lines.
"""
import re

BAR = '=' * 79
ENDS = ('.py', '.c', '.h', '.zig', '.cs')
DOCSTRING = re.compile(r'(?:#[^\n]*\n)+"""(?P<text>.*?)"""\n', re.S)
BLOCK = re.compile(r'/\*\n.*?\*/\n\n/\*\n%s\n\n(?P<text>.*?)\n\n%s\n\*/\n' % (BAR, BAR), re.S)
LINES = re.compile(r'(?://[^\n]*\n)+\n// %s\n//\n(?P<text>(?://[^\n]*\n)+?)//\n// %s\n' % (BAR, BAR))
TABBED = re.compile(r'(?://[^\n]*\n)+\n/\*\n%s\n\n(?P<text>(?:(?:\t[^\n]*)?\n)+?)\n%s\n\*/\n' % (BAR, BAR))
FORMS = {'.py': DOCSTRING, '.c': BLOCK, '.h': BLOCK, '.zig': LINES, '.cs': TABBED, '.shader': TABBED}
LEADS = {'.zig': 3, '.cs': 1, '.shader': 1}
ROW = re.compile(r'(\S(?:[^\n]*?\S)??) {2,}(?=\S)')
SOURCES = 'Sources:'


def header_of(path, text):
    end = path[path.rfind('.'):]
    found = FORMS[end].match(text) if end in FORMS else None
    if not found:
        return None
    lines = found.group('text').rstrip('\n').split('\n')
    lines = [line[LEADS.get(end, 0):] for line in lines]
    return [''] * text.count('\n', 0, found.start('text')) + lines, text[found.end():]


def document_of(lines):
    found, example = [], False
    for before, line in zip([''] + lines, lines):
        example = line.startswith(' ') and (example or not before.strip())
        row = ROW.match(line)
        found.append('' if example else '- ' + line[row.end():] if row else line)
    return found


def named_rows(lines):
    found = []
    for n, line in enumerate(lines, 1):
        if line.startswith(SOURCES):
            break
        row = ROW.match(line)
        if row:
            found.append((n, row.group(1)))
    return found
