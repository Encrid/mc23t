# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""simplified_english checks what a program can count. That is the length of a
sentence and of a paragraph, the tag of each block of code, and the readme.

A person checks each other rule of guidelines/documentation_style.md. cla.md is
a legal text, so no rule of the style is for it.

documents  A header of a file is a document too.
units      A row of a table and an item of a list are each a text of their own.
ORDER      The sections of Standard Readme, in their order. A section with
           another title stands between Usage and API.
LINKED     A reader must find where to report a weakness and a bug.
"""
import re

from core.arguments import arguments
from core.files import ours
from core.headers import ENDS, document_of, header_of
from core.report import report
from core.settings import config_of, project_name

ORDER = {'Table of Contents': 0, 'Security': 1, 'Background': 2, 'Install': 3, 'Usage': 4, 'API': 6, 'Maintainer': 7,
         'Maintainers': 7, 'Thanks': 8, 'Credits': 8, 'Acknowledgements': 8, 'Contributing': 9, 'License': 10}
EXTRA = 5
NEEDED = ('Security', 'Install', 'Usage', 'Contributing', 'License')
LINKED = ('Security', 'Contributing')
LINK = re.compile(r'https://\S+')
PART_NEEDED = ('Install', 'Usage')
FENCE = re.compile(r'\s*```(.*)')
ITEM = re.compile(r'\s*(?:[-*+]|(\d+)\.)\s+(.*)')
SPAN = re.compile(r'`[^`\n]*`')
SENTENCE = re.compile(r'\S.*?(?:[.!?](?=\s|\Z)|\Z)', re.S)
WORD = re.compile(r'\S*[A-Za-z0-9]\S*')
DOCUMENT = re.compile(r'(?:docs|guidelines)/.+\.md\Z')


def documents(root):
    found = []
    for path in ours(root):
        if path.startswith('third_party/') or not (path == 'readme.md' or path.endswith(ENDS) or DOCUMENT.match(path)):
            continue
        text = (root / path).read_text(encoding='utf-8', errors='replace').replace('\r\n', '\n')
        header = header_of(path, text)
        if path.endswith('.md'):
            found.append((path, text.split('\n')))
        elif header:
            found.append((path, document_of(header[0])))
    return found


def blocks(lines):
    found, start = [], None
    for n, line in enumerate(lines):
        fence = FENCE.match(line)
        if fence and start is None:
            start, tag = n, fence.group(1).strip()
        elif fence:
            found.append((start, n, tag))
            start = None
    return found


def units(lines):
    found, unit = [], None
    for n, line in enumerate(lines, 1):
        bare = SPAN.sub('code', line)
        item = ITEM.match(bare)
        if not bare.strip() or bare.startswith('#'):
            unit = None
        elif bare.lstrip().startswith('|'):
            found += [[n, cell, 'cell'] for cell in bare.strip().strip('|').split('|')]
            unit = None
        elif item:
            unit = [n, item.group(2), 'step' if item.group(1) else 'item']
            found.append(unit)
        elif unit and (unit[2] == 'prose' or line.startswith(' ')):
            unit[1] += '\n' + bare
        else:
            unit = [n, bare, 'prose']
            found.append(unit)
    return found


def faults(lines, limits, tags):
    found, text = [], list(lines)
    for start, end, tag in blocks(lines):
        text[start:end + 1] = [''] * (end + 1 - start)
        if tag not in tags:
            found.append((start + 1, "the tag '%s' is not one of %s" % (tag, ' '.join(tags))))
    for n, unit, kind in units(text):
        most = limits['step'] if kind == 'step' else limits['sentence']
        sentences = list(SENTENCE.finditer(unit))
        for m in sentences:
            words = len(WORD.findall(m.group()))
            if words > most:
                found.append((n + unit.count('\n', 0, m.start()), '%d words in a sentence, and %d is the most'
                              % (words, most)))
        if len(sentences) > limits['paragraph']:
            found.append((n, '%d sentences in a paragraph, and %d is the most' % (len(sentences), limits['paragraph'])))
    return found


def readme(lines, name, most, needed):
    found = [] if lines[0] == '# ' + name else [(1, 'the title is not # ' + name)]
    rest = [(n, line) for n, line in enumerate(lines[1:], 2) if line.strip()]
    if not rest or rest[0][1].startswith('#'):
        found.append((1, 'no description after the title'))
    elif len(rest[0][1]) > most:
        found.append((rest[0][0], '%d characters in the description, and %d is the most' % (len(rest[0][1]), most)))
    sections = [(n, line[3:].strip()) for n, line in enumerate(lines, 1) if line.startswith('## ')]
    last = (-1, '')
    for n, title in sections:
        rank = ORDER.get(title, EXTRA)
        if rank < last[0]:
            found.append((n, 'the section %s must come before %s' % (title, last[1])))
        else:
            last = (rank, title)
    titles = {title for _, title in sections}
    found += [(1, 'no section ' + title) for title in needed if title not in titles]
    return found + [(n, 'the section %s gives no link' % title) for n, title in sections
                    if title in LINKED and title in needed and not LINK.search(section_text(lines, n))]


def section_text(lines, start):
    body = []
    for line in lines[start:]:
        if line.startswith('## '):
            break
        body.append(line)
    return '\n'.join(body)


def main():
    root = arguments().root
    settings = config_of(root)
    read = documents(root)
    parts = {'docs/usage/%s.md' % part['folder']: part['name'] for part in settings.get('parts', {}).values()
             if 'folder' in part and 'name' in part}
    rules = settings['simplified_english']
    tags = rules['tags'] + settings.get('check', {}).get('tags', [])
    name = project_name(settings)
    found = []
    for path, lines in read:
        found += [(path, n, what) for n, what in faults(lines, rules, tags)]
        if path == 'readme.md':
            found += [(path, n, what) for n, what in readme(lines, name, rules['description'], NEEDED)]
        if path in parts:
            found += [(path, n, what) for n, what in readme(lines, parts[path], rules['description'], PART_NEEDED)]
    report(['%s:%d: %s' % fault for fault in sorted(found)], len(read))
