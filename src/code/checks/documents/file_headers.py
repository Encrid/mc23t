# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_headers checks the header of each source file.

A name that the code no longer has, or a header of a different file, tells the
reader something false. No compiler sees that, so this check does.

A file of a test needs a header only for what no name tells.

A row can give 1 text for more names, with a comma and a space between them.

sourced  The rules of a game come from somewhere. So such a file of C# names
         its sources, or says why it has none. A link stands only there.
"""
import re

from building.build_setup import ready
from building.csharp_compile_groups import games_of
from core.arguments import arguments
from core.files import ours
from core.headers import ENDS, SOURCES, header_of, named_rows
from core.report import report
from core.settings import config_of, languages_of

WIDTH = 79
LINK = re.compile(r'https?://')
NONE = re.compile(re.escape(SOURCES) + r' none\. .+\.')


def faults(path, text, game):
    found = header_of(path, text)
    if not found:
        return [] if path.startswith('tests/') else ['%s:1: the file has no header' % path]
    lines, code = found
    start = next((n for n, line in enumerate(lines, 1) if line.strip()), len(lines))
    name = path.rpartition('/')[2]
    own = r'(?:%s|%s)(?![\w.]*\w)' % (re.escape(name), re.escape(name.rpartition('.')[0]))
    wrong = [] if re.match(own, lines[start - 1]) else [(start, 'the header does not start with the name of the file')]
    wrong += [(n, 'the line of the header is %d columns, and %d is the most' % (len(line), WIDTH))
              for n, line in enumerate(lines, 1) if len(line) > WIDTH]
    wrong += [(n, 'the header names %s, and the code does not have it' % one) for n, names in named_rows(lines)
              for one in names.split(', ') if not re.search(r'(?<!\w)%s(?!\w)' % re.escape(one), code)]
    wrong += sourced(lines, text, game and path.endswith('Rules.cs')) if path.endswith('.cs') else []
    return ['%s:%d: %s' % (path, n, what) for n, what in wrong]


def sourced(lines, text, rules):
    first = next((n for n, line in enumerate(lines, 1) if line.startswith(SOURCES)), None)
    found = [(n, 'a link outside of the part Sources') for n, line in enumerate(text.split('\n'), 1)
             if LINK.search(line) and not (first and first <= n <= len(lines))]
    if not first:
        return found + ([(1, 'a file of rules with no part Sources')] if rules else [])
    if NONE.fullmatch(lines[first - 1]) or any(map(LINK.search, lines[first - 1:])):
        return found
    return found + [(first, 'the part Sources has no link, and no line "Sources: none. <reason>."')]


def main():
    args = arguments()
    root = args.root
    games = games_of(*ready(args)) if 'csharp' in languages_of(config_of(root)) else ()
    paths = [path for path in ours(root) if path.endswith(ENDS) and not path.startswith('third_party/')]
    texts = {path: (root / path).read_text(encoding='utf-8').replace('\r\n', '\n') for path in paths}
    report([fault for path, text in texts.items() for fault in faults(path, text, path in games)], len(paths))
