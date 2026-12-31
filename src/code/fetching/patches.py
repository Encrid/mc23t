# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""patches changes the files of a source with a patch of git diff.

hunk_lines  A hunk with more or fewer lines than its counts stops the tool. The
            line "No newline at end of file" speaks of the line before it.
SIGNED      git format-patch writes this line and its version at the end of
            the patch. At another place, such a line belongs to a hunk.
patched_name
            A patch changes files that are there. Another part of it, for
            example a new file or a new name, stops the tool.
patched     A hunk applies only at its own line, moved by the lines that the
            hunks before it added. A file is written only if each of its hunks
            applies. A patch or a part that changes nothing stops the tool too,
            since the stamp then says that the source has it. The bytes of a
            file need no encoding.
"""
import itertools
import re

from core.own_writes import data_written, own_path
from core.report import die

SIGNED = re.compile(r'\n-- \n\d[\w.-]*(?: \([^\n]*\))?\n*\Z')
HUNK = re.compile(r'@@ -(\d+)(?:,(\d+))? \+\d+(?:,(\d+))? @@')


def lines_after(bodies):
    rest = itertools.takewhile(lambda body: not HUNK.match(body), bodies)
    return any(body[:1] in (' ', '-', '+') for body in rest)


def hunk_lines(bodies, counts):
    old, new, ends, last = [], [], [False, False], 'x'
    for at, body in enumerate(bodies):
        if body.startswith('\\'):
            ends = [ends[0] or last in ' -', ends[1] or last in ' +']
            continue
        if (len(old), len(new)) == counts or body[:1] not in ('', ' ', '-', '+'):
            break
        last = body[:1] or ' '
        old += [body[1:]] if last in ' -' else []
        new += [body[1:]] if last in ' +' else []
    else:
        at = len(bodies)
    whole = (len(old), len(new)) == counts and not lines_after(bodies[at:])
    return old + [''] * (ends[1] and not ends[0]), new + [''] * (ends[0] and not ends[1]), whole


def hunks(part):
    lines = part.split('\n')
    lines = lines[:-1] if lines[-1:] == [''] else lines
    for at, line in enumerate(lines):
        m = HUNK.match(line)
        if m:
            old, new, whole = hunk_lines(lines[at + 1:], (int(m.group(2) or 1), int(m.group(3) or 1)))
            yield int(m.group(1)) - (0 if m.group(2) == '0' else 1), old, new, whole


def patched_name(tree, patch, part):
    names = re.search(r'(?m)^--- a/(.+)\n\+\+\+ b/(.+)$', part)
    if not names or names[1] != names[2] or not own_path(tree / names[1], tree).is_file():
        die('%s: the part "diff --git %s" has no lines --- a/<file> and +++ b/<file> with 1 file that is there' % (
            patch.as_posix(), part.partition('\n')[0]))
    return names[1]


def patched(tree, patch):
    text = SIGNED.sub('\n', patch.read_bytes().decode('latin-1').replace('\r\n', '\n'))
    parts = re.split(r'(?m)^diff --git ', text)[1:]
    if not parts:
        die('%s has no line "diff --git", so it changes nothing: make it with git diff' % patch.as_posix())
    for part in parts:
        name = patched_name(tree, patch, part)
        before = (tree / name).read_bytes().decode('latin-1').split('\n')
        lines, shift = [*before], 0
        for at, old, new, whole in hunks(part):
            if not whole:
                die('%s has a hunk of %s with more or fewer lines than its counts: make it with git diff, and make '
                    '1 patch for each mail of git format-patch' % (patch.as_posix(), name))
            if lines[at + shift:at + shift + len(old)] != old:
                die('%s does not apply to %s' % (patch.as_posix(), name))
            lines[at + shift:at + shift + len(old)] = new
            shift += len(new) - len(old)
        if lines == before:
            die('%s changes nothing in %s' % (patch.as_posix(), name))
        data_written(tree / name, '\n'.join(lines).encode('latin-1'), tree)
