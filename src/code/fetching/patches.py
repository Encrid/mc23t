# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""patches changes the files of a source with a patch of git diff.

hunk_lines  A hunk that ends before its counts stops the tool. The line
            "No newline at end of file" speaks of the line before it.
patched     A hunk applies only at its own line, moved by the lines that the
            hunks before it added. A file is written only if each of its hunks
            applies.
"""
import re

from core.own_writes import text_written
from core.report import die


def hunk_lines(bodies, counts):
    old, new, ends, last = [], [], [False, False], 'x'
    for body in bodies:
        if body.startswith('\\'):
            ends = [ends[0] or last in ' -', ends[1] or last in ' +']
            continue
        if (len(old), len(new)) == counts or body[:1] not in ('', ' ', '-', '+'):
            break
        last = body[:1] or ' '
        old += [body[1:]] if last in ' -' else []
        new += [body[1:]] if last in ' +' else []
    whole = (len(old), len(new)) == counts
    return old + [''] * (ends[1] and not ends[0]), new + [''] * (ends[0] and not ends[1]), whole


def hunks(part):
    lines = part.split('\n')
    lines = lines[:-1] if lines[-1:] == [''] else lines
    for at, line in enumerate(lines):
        m = re.match(r'@@ -(\d+)(?:,(\d+))? \+\d+(?:,(\d+))? @@', line)
        if m:
            old, new, whole = hunk_lines(lines[at + 1:], (int(m.group(2) or 1), int(m.group(3) or 1)))
            yield int(m.group(1)) - (0 if m.group(2) == '0' else 1), old, new, whole


def patched(tree, patch):
    for part in re.split(r'(?m)^diff --git ', patch.read_text(encoding='utf-8').replace('\r\n', '\n'))[1:]:
        name = re.search(r'(?m)^\+\+\+ b/(.+)$', part).group(1)
        lines, shift = (tree / name).read_bytes().decode('utf-8').split('\n'), 0
        for at, old, new, whole in hunks(part):
            if not whole:
                die('%s has a hunk of %s that ends before its lines' % (patch.as_posix(), name))
            if lines[at + shift:at + shift + len(old)] != old:
                die('%s does not apply to %s' % (patch.as_posix(), name))
            lines[at + shift:at + shift + len(old)] = new
            shift += len(new) - len(old)
        text_written(tree / name, '\n'.join(lines), '', tree)
