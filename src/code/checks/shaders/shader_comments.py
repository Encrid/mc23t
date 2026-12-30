# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shader_comments refuses a comment in the code of a shader. A header, as in a
file of C#, is the only one.

No program here reads the language of a shader, so this searches its text.

NOTE  The 2 slashes of a web address are no comment.
"""
import re

from core.arguments import arguments
from core.files import ours
from core.headers import header_of
from core.report import report

END = '.shader'
LEGAL = re.compile(r'(?://[^\n]*\n)*')
NOTE = re.compile(r'(?<!:)//|/\*')


def comments_of(path, text):
    header = header_of(path, text)
    start = len(text) - len(header[1]) if header else LEGAL.match(text).end()
    return ['%s:%d: a comment in the code' % (path, text.count('\n', 0, m.start()) + 1)
            for m in NOTE.finditer(text, start)]


def main():
    root = arguments().root
    paths = [path for path in ours(root) if path.endswith(END)]
    texts = [(path, (root / path).read_text(encoding='utf-8')) for path in paths]
    report([fault for path, text in texts for fault in comments_of(path, text)], len(paths))
