# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_headers checks the header of each source file.

A name that the code no longer has, or a header of a different file, tells the
reader something false. No compiler sees that, so this check does.

A file of a test needs a header only for what no name tells.

A row can give 1 text for more names, with a comma and a space between them.
"""
import re

from core.arguments import arguments
from core.files import ours
from core.headers import ENDS, header_of, named_rows
from core.report import report

WIDTH = 79


def faults(path, text):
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
    return ['%s:%d: %s' % (path, n, what) for n, what in wrong]


def main():
    root = arguments().root
    paths = [path for path in ours(root) if path.endswith(ENDS) and not path.startswith('third_party/')]
    report([fault for path in paths
            for fault in faults(path, (root / path).read_text(encoding='utf-8').replace('\r\n', '\n'))], len(paths))
