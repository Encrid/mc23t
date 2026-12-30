# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""branches reads the branches of #if in C and C++, and tells which of them a
compile takes.

Branch        at is the line of its directive, and lines are what stands in it
              and in no branch inside it.
STOPS         A line that only refuses a compile, or gives it a hint. A branch
              with nothing else holds no code.
branches_in   A bracket of extern "C" is no code either, as Source finds.
taken_lines   The preprocessor writes each line that it keeps, with its file
              and number. It expands no macro, since one that gives nothing
              would leave an empty line.
"""
import dataclasses
import hashlib
import os
import re
from pathlib import Path

from syntax.c.c_source import Source

OPENS, TURNS = ('if', 'ifdef', 'ifndef'), ('elif', 'elifdef', 'elifndef', 'else')
WORD = re.compile(r'\s*#\s*(\w+)\s*(.*)', re.S)
STOPS = ('error', 'warning', 'pragma', 'line', 'ident')
OWN = hashlib.sha256(Path(__file__).read_bytes()).digest()
MARKER = re.compile(rb'# (\d+) "((?:\\.|[^"\\])*)"')


@dataclasses.dataclass
class Branch:
    path: str
    at: int
    condition: str
    lines: list


def directives_in(plain, numbers):
    whole = {}
    for number in sorted(numbers):
        text = plain[number - 1].rstrip()
        first = next((at for at, (last, _) in whole.items() if last == number), number)
        words = whole.get(first, (0, ''))[1] + text.removesuffix('\\') + ' '
        whole[first] = (number + 1 if text.endswith('\\') else 0, words)
    return {number: WORD.match(words) for number, (_, words) in whole.items()}


def branches_in(path, text):
    source, stack, found = Source(path, text), [], []
    code, words = source.code.split('\n'), directives_in(source.plain.split('\n'), source.directives)
    for number, line in enumerate(code, 1):
        word = words.get(number)
        name = word.group(1) if word else ''
        if name in OPENS + TURNS:
            said = ' '.join(('#%s %s' % word.groups()).split())
            start = stack.pop()[0] if name in TURNS else said
            stack.append((start, Branch(path, number, said + (' after ' + start if name in TURNS else ''), [])))
            found.append(stack[-1][1])
        elif name == 'endif':
            stack.pop()
        elif stack and (name not in STOPS if word else line.strip()):
            stack[-1][1].lines.append(number)
    return [one for one in found if one.lines]


def taken_lines(root, stream, wanted):
    found, names, path, number = {}, {}, None, 0
    for line in stream:
        marker = MARKER.match(line)
        if marker:
            name = marker.group(2)
            if name not in names:
                whole = os.path.join(root, name.decode('utf-8', 'surrogateescape').replace('\\\\', '\\'))
                names[name] = wanted.get(os.path.normcase(os.path.normpath(whole)))
            path, number = names[name], int(marker.group(1))
            continue
        if path and line.strip():
            found.setdefault(path, set()).add(number)
        number += 1
    return found
