# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""branches reads the branches of #if in C and C++, and tells which of them a
compile takes.

Branch        at is the line of its directive, and lines are what stands in it
              and in no branch inside it. names are in its condition, in those
              before it and in those around it. A guard of a header is none.
STOPS         A line that only refuses a compile, or gives it a hint. A branch
              with nothing else holds no code.
branches_in   A bracket of extern "C" is no code either, as Source finds.
Chain         A whole #if with no #else, which holds code. at is its line, and
              names are in each of its conditions. An #include is no code.
taken_lines   The preprocessor writes each line that it keeps, with its file
              and number. It expands no macro, since one that gives nothing
              would leave an empty line.
"""
import dataclasses
import hashlib
import itertools
import os
import re
from pathlib import Path

from syntax.c.c_source import Source

OPENS, TURNS = ('if', 'ifdef', 'ifndef'), ('elif', 'elifdef', 'elifndef', 'else')
WORD = re.compile(r'\s*#\s*(\w+)\s*(.*)', re.S)
STOPS = ('error', 'warning', 'pragma', 'line', 'ident')
OWN = hashlib.sha256(Path(__file__).read_bytes()).digest()
NAME = re.compile(r'\b(?!defined\b)[A-Za-z_]\w*')
MARKER = re.compile(rb'# (\d+) "((?:\\.|[^"\\])*)"')


@dataclasses.dataclass
class Branch:
    path: str
    at: int
    condition: str
    lines: list
    names: frozenset


@dataclasses.dataclass
class Chain:
    at: int
    names: set
    has_code: bool = False
    has_else: bool = False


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
    code, words = source.whole.split('\n'), directives_in(source.plain.split('\n'), source.directives)
    guards = {second.group(2).strip() for first, second in itertools.pairwise(words.values())
              if first.group(1) == 'ifndef' and second.group(1, 2) == ('define', first.group(2))}
    for number, line in enumerate(code, 1):
        word = words.get(number)
        name = word.group(1) if word else ''
        if name in OPENS + TURNS:
            said = ' '.join(('#%s %s' % word.groups()).split())
            start, names = stack.pop() if name in TURNS else (said, stack[-1][1].names if stack else frozenset())
            names = (names if name in OPENS else names.names) | set(NAME.findall(word.group(2))) - guards
            stack.append((start, Branch(path, number, said + (' after ' + start if name in TURNS else ''), [], names)))
            found.append(stack[-1][1])
        elif name == 'endif':
            del stack[-1]
        elif stack and (name not in STOPS if word else line.strip()):
            stack[-1][1].lines.append(number)
    return [one for one in found if one.lines]


def chains_in(path, text):
    source, stack, found = Source(path, text), [], []
    words = directives_in(source.plain.split('\n'), source.directives)
    for number, line in enumerate(source.whole.split('\n'), 1):
        name = words[number].group(1) if words.get(number) else ''
        if name in OPENS:
            for one in stack:
                one.has_code = True
            stack.append(Chain(number, set()))
        if name in OPENS + TURNS:
            stack[-1].names |= set(NAME.findall(words[number].group(2)))
            stack[-1].has_else |= name == 'else'
        elif name == 'endif':
            found.append(stack.pop())
        elif stack and (name not in (*STOPS, 'include') if name else number not in words and line.strip()):
            stack[-1].has_code = True
    return [one for one in found if one.has_code and not one.has_else]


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
