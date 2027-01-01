# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""documented_names checks that the page of each public header names each public
name: functions, macros, constants, concepts, types and fields.

It reads patterns and no syntax tree. So it does not see a bit field, or a type
inside of a type.

PAIRED  A macro with the end _TYPE or _DESC makes a public name from its first
        argument.
inside  A field that points to a function gives the name of the pointer.
"""
import re

from core.arguments import arguments
from core.file_classes import CODE, taken
from core.files import document
from core.languages import HEADERS, LANGUAGES
from core.report import report
from syntax.c.c_source import Source, without_inner

WORDED = re.compile(r'\w')
TYPE = re.compile(r'\b(?:struct|union|enum(?:\s+class)?\b)\s*(\w*)\s*(?::[^{;]*)?\{([^}]*)\}[ \t]*(\w*)')
PAIRED = re.compile(r'^\s*\w+_(TYPE|DESC(?:_\w+)?)\s*\(\s*(\w+)', re.M)


def has_word(name, text):
    at = text.find(name)
    while at >= 0 and WORDED.search(text[max(at - 1, 0):at] + ' ' + text[at + len(name):at + len(name) + 1]):
        at = text.find(name, at + 1)
    return at >= 0


def inside(body):
    if ';' in body:
        return [pointer or field for pointer, field in re.findall(r'\(\s*\*\s*(\w+)\s*\)|(\w+)\s*(?:\[[^\]]*\]\s*)*;',
                                                                  body)]
    return [item.split('=')[0].strip() for item in body.split(',') if item.strip()]


def names(path, text):
    text = re.sub(r'\[\[.*?\]\]\s*', '', without_inner(Source(path, text).plain).replace('\\\n', ' '))
    found = re.findall(r'^\s*#\s*define\s+(\w+)\(', text, re.M)
    for name, body in re.findall(r'^\s*#\s*define\s+(\w+)\s+\{(.*)\}\s*$', text, re.M):
        found += [name] + inside(body)
    found += [name + ('' if macro == 'TYPE' else '_desc') for macro, name in PAIRED.findall(text)]
    found += re.findall(r'^(?!typedef\b)[A-Za-z_][^;{}()\[#=\n]*?\b(\w+)\s*\(', text, re.M)
    found += re.findall(r'\bconstexpr\b[^;=]*?\b(\w+)\s*(?:\[[^\]]*\]\s*)*=', text)
    found += re.findall(r'\bconcept\s+(\w+)\s*=', text)
    for tag, body, name in TYPE.findall(text):
        found += [name or tag] + inside(body)
    return [name for name in dict.fromkeys(found) if name]


def spans(root, doc):
    return '\n'.join(re.findall(r'`([^`\n]+)`',
                                (root / doc).read_text(encoding='utf-8'))) if (root / doc).is_file() else ''


def main():
    root = arguments().root
    languages = [name for name, row in LANGUAGES.items() if row.get('headers')]
    headers = [path for path in taken(root, (CODE,), languages)
               if path.startswith('include/') and path.endswith(HEADERS)]
    found = []
    for path in headers:
        doc, source = document(path), (root / path).read_text(encoding='utf-8')
        text = spans(root, doc)
        found += ['%s: %s is not in %s' % (path, name, doc) for name in names(path, source)
                  if not has_word(name, text)]
    report(found, len(headers), absent='the project has no public header')
