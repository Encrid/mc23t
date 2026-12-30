# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""includes reads the lines #include of C and C++.

header_named  The compiler looks beside the file first. A path that names
              several files gives all of them.
includers     For each file that is included: the sources that reach it, also
              through other headers.
"""
import collections
import re

INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]*(?:"([^"\n]+)"|<([^>\n]+)>)', re.M)


def includes_of(root, path):
    text = (root / path).read_text(encoding='utf-8', errors='replace')
    return [quoted or angled for quoted, angled in INCLUDE.findall(text)]


def by_name(paths):
    found = collections.defaultdict(list)
    for path in sorted(paths):
        found[path.rpartition('/')[2]].append(path)
    return found


def header_named(path, name, names):
    parts = [part for part in path.split('/')[:-1] + name.split('/') if part != '.']
    while '..' in parts[1:]:
        at = parts.index('..', 1)
        del parts[at - 1:at + 1]
    ends, last = '/'.join(part for part in name.split('/') if part not in ('.', '..')), name.rpartition('/')[2]
    mine = names.get(last, ())
    return ('/'.join(parts),) if '/'.join(parts) in mine else tuple(
        one for one in mine if ('/' + one).endswith('/' + ends))


def includers(root, paths, headers):
    names, uses, found = by_name(paths), {}, collections.defaultdict(set)
    for path in paths:
        uses[path] = {one for name in includes_of(root, path) for one in header_named(path, name, names)}
    for source in paths:
        seen, waiting = set(), [] if source.endswith(headers) else [source]
        while waiting:
            fresh = uses[waiting.pop()] - seen
            seen |= fresh
            waiting += fresh
        for path in seen:
            found[path].add(source)
    return found
