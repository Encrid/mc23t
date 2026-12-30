# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""calls_in_cxx writes the layers of C, which count and refuse calls, in the words
of C++.

WORDS    What C++ does not read in the text of C.
REFERENCE  An empty value of a reference, which only its type counts for.
calls_found
         new and delete take and give back memory with no call that has a
         name. Only new with a place for the object is counted: its memory
         comes from a call.
spaced   A wrapper stands in the namespace of its function.
worded   The declaration of a wrapper is the head of its definition. C copies
         the type of the function, which in C++ can say that it never throws.
"""
import hashlib
import re
from pathlib import Path

from core.report import die
from instrumenting.c import code_rewriter
from instrumenting.c.branch_probes import byte_of

ASKED = ('new', 'delete')
OWN = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
QUIET = '#pragma clang diagnostic ignored "-Weverything"\n'
WORDS = (('const unsigned char *byte = at;', 'const unsigned char *byte = (const unsigned char *)at;'),
         ('[[gnu::dllimport]] int __stdcall', 'extern "C" [[gnu::dllimport]] int __stdcall'),
         ('auto c23b_fr =', 'decltype(auto) c23b_fr ='), ('typeof(', '__typeof__('))
REFERENCE = re.compile(r'\(([^()]+?) ?&\)\{\}')
HEAD = r'^static typeof\(.*\) %s\(.*\)$'
BODY = r'\n\{\n(?:.*\n)*?\}\n'
RENAMED = re.compile(r'\[\[maybe_unused\]\] static typeof\(\*(\w+)\) (\w+);\n')


def calls_found(root, path, top, names, callbacks=()):
    spots, stack = set(), [top]
    while stack:
        node = stack.pop()
        if node.get('kind') == 'CXXDeleteExpr' or (node.get('kind') == 'CXXNewExpr' and not node.get('isPlacement')):
            at, where = byte_of(node.get('range', {}).get('begin'), False, root)
            spots.add((where or path, at if isinstance(at, int) else 0, node['kind'][3:-4].lower()))
        stack += [one for one in node.get('inner', []) if isinstance(one, dict)]
    if spots:
        die('no wrapper counts or refuses the memory of new and delete, so take it from an allocator:\n%s' % '\n'.join(
            '%s:%d: %s' % (where, code_rewriter.placing((root / where).read_bytes(), at)[0], word)
            for where, at, word in sorted(spots)))
    return code_rewriter.found(root, path, top, names, callbacks)


def spaced(text, space):
    return 'namespace %s {\n%s}\n' % (space, text) if space else text


def worded(layer, declared):
    blocks, tail = layer

    def head_of(match):
        name, wrapper = match.groups()
        head = re.search(HEAD % wrapper, tail, re.M)
        return spaced('[[maybe_unused]] %s;\n' % head.group(0) if head else die('%s has no wrapper' % name),
                      declared[name][-1])

    def told(block):
        text = RENAMED.sub(head_of, block)
        return '#pragma clang diagnostic push\n%s%s#pragma clang diagnostic pop\n' % (QUIET, text)

    blocks = [(at, in_cxx(told(block))) for at, block in blocks]
    for name in {match for _, block in layer[0] for match, _ in RENAMED.findall(block)}:
        if declared[name][-1]:
            tail = re.sub((HEAD % (r'c23b_(?:l|f|ft)_(?:\d+_)?' + name))[:-1] + BODY,
                          lambda match, name=name: spaced(match.group(0), declared[name][-1]), tail, flags=re.M)
    return blocks, QUIET + in_cxx(tail) if tail else ''


def in_cxx(text):
    for word, other in WORDS:
        text = text.replace(word, other)
    return REFERENCE.sub(r'(*(\1 *)nullptr)', text)
