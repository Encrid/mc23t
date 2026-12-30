# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""layers checks that a file uses only its own layer and the layers below. It also
checks that no files use each other in a circle.

A use that goes up still builds, so nobody sees it. Then no layer can change or
be tested alone.

place_of     2 folders on 1 level do not know each other either.
started_by   A tool that starts another one in a new process uses it too. The
             name of a tool in such a file is that use.
imported_by  The folder where Python looks is known only in a run.
included_by  A header is looked for beside the file first. If it can be 1 of
             several files, only a use that is wrong for each one is a fault.
csharp_uses  A name of C# does not tell its file, so the compiler gives it.
unleveled    A setting that is absent must not turn the check off in silence.
circles_of   Python and the include guard of C both hide a circle. Each circle
             loses 1 use, so the next one shows in the same run.
"""
import ast
import graphlib
import re

from building.build_setup import ready
from building.csharp_compile_groups import read_csharp
from core.arguments import arguments
from core.files import ours
from core.report import die, report
from core.settings import config_of, languages_of
from syntax.python.imports import imported_names

INCLUDE = re.compile(r'^[ \t]*#[ \t]*include[ \t]*"([^"\n]+)"', re.M)
STARTS = 'tool_command'
OUTSIDE = ('tests/', 'third_party/', 'tools/')


def place_of(levels, path):
    return next(((at, name) for at, level in enumerate(levels) for name in level
                 if path == name or path.startswith(name + '/')), None)


def imported_by(root, path, known):
    names = sorted({'/' + name.replace('.', '/') + '.py' for name in imported_names(root / path)})
    found = [tuple(sorted(one for one in known if ('/' + one).endswith(name))) for name in names]
    return [one for one in found if one]


def started_by(root, path, known):
    tree = ast.parse((root / path).read_bytes())
    if not any(isinstance(node, ast.Name) and node.id == STARTS for node in ast.walk(tree)):
        return []
    said = {node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    return [(name,) for name in sorted(known) if name.endswith('.py') and name.rpartition('/')[2][:-3] in said]


def included_by(root, path, known):
    found, folder = [], path.rpartition('/')[0]
    for name in INCLUDE.findall((root / path).read_text(encoding='utf-8')):
        beside = '/'.join(filter(None, (folder, name)))
        mine = (beside,) if beside in known else tuple(sorted(one for one in known if one.endswith('/' + name)))
        found += [mine] if mine else []
    return found


def uses_by(root, path, known):
    if path.endswith('.py'):
        return imported_by(root, path, known) + started_by(root, path, known)
    return included_by(root, path, known)


def refused(levels, path, other):
    mine, theirs = place_of(levels, path), place_of(levels, other)
    return theirs and (theirs[0] > mine[0] or theirs[0] == mine[0] and theirs[1] != mine[1])


def circles_of(uses):
    graph = {path: {other[0] for other in others if len(other) == 1 and other[0] != path}
             for path, others in uses.items()}
    found = []
    while True:
        try:
            graphlib.TopologicalSorter(graph).prepare()
            return found
        except graphlib.CycleError as error:
            circle = error.args[1]
        found.append('the files use each other in a circle: ' + ' '.join(circle))
        graph[circle[1]].discard(circle[0])


def faults(root, levels, paths, csharp):
    known = {path for path in paths if path.endswith(('.py', '.c', '.h', '.cs')) and not path.startswith(OUTSIDE)}
    empty = [name for level in levels for name in level if not any(place_of([[name]], path) for path in known)]
    outside = sorted(path for path in known if not place_of(levels, path))
    found = ['[check] layers: %s holds no file of the code' % name for name in empty]
    found += ['%s: no layer of [check] layers holds this file' % path for path in outside]
    uses = {path: csharp.get(path, []) if path.endswith('.cs') else uses_by(root, path, known)
            for path in sorted(known - set(outside))}
    found += ['%s: uses %s, which is not in a layer below' % (path, others[0]) for path, given in uses.items()
              for others in given if all(refused(levels, path, other) for other in others)]
    return found + circles_of(uses), len(uses)


def csharp_uses(args, paths):
    if 'csharp' not in languages_of(config_of(args.root)):
        return {}
    uses = {}
    for answer in read_csharp(*ready(args)):
        for use in answer['uses']:
            if use['other'] in paths:
                uses.setdefault(use['path'], []).append((use['other'],))
    return uses


def unleveled(paths):
    folders = {path.split('/')[1] for path in paths if path.startswith('src/') and path.count('/') > 1}
    return (['[check] layers: src has %d folders, and no setting gives their levels, so nothing checks them: write '
             'the levels' % len(folders)] if len(folders) > 1 else []), len(paths)


def main():
    args = arguments()
    root = args.root
    levels = config_of(root).get('check', {}).get('layers', [])
    if not all(isinstance(level, list) and level for level in levels):
        die('[check] layers is a list of levels, and each level is a list of folders')
    paths = ours(root)
    report(*faults(root, levels, paths, csharp_uses(args, set(paths))) if levels else unleveled(paths))
