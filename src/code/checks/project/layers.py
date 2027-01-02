# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""layers checks that a file uses only its own layer and the layers below. It also
checks that no files use each other in a circle.

A use that goes up still builds, so nobody sees it. Then no layer can change or
be tested alone.

place_of     2 folders on 1 level do not know each other either.
all_uses     file_uses of each language gives the uses. A use can name several
             files. Then it is a fault only if it is wrong for each one.
faults       A layer that holds another one, or all of src, permits each use in
             it.
unleveled    A setting that is absent must not turn the check off in silence.
circles_of   Python and the include guard of C both hide a circle. Each circle
             loses 1 use, so the next one shows in the same run.
"""
import graphlib

from core.arguments import OF_BUILD, arguments
from core.file_classes import TEST, classes
from core.languages import LANGUAGES, language_module
from core.report import die, report
from core.settings import config_of

OUTSIDE = ('tests/', 'third_party/', 'tools/', 'project.py')


def place_of(levels, path):
    return next(((at, name) for at, level in enumerate(levels) for name in level
                 if path == name or path.startswith(name + '/')), None)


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


def all_uses(args, paths, known):
    found = {}
    for language in LANGUAGES:
        module = language_module(language, 'file_uses')
        found.update(module.file_uses(args, [path for path in paths if classes(args.root)[path][1] == language], known)
                     if module else {})
    return found


def level_faults(levels, known):
    empty = [name for level in levels for name in level if not any(place_of([[name]], path) for path in known)]
    names = [name for level in levels for name in level]
    found = ['[check] layers: src is no layer: name the folders in it'] if 'src' in names else []
    found += ['[check] layers: %s is in the layer %s: name it 1 time' % (name, other)
              for name in names for other in names if name.startswith(other + '/') and other != 'src']
    found += ['[check] layers: %s holds no file of the code' % name for name in empty]
    return found + ['%s: no layer of [check] layers holds this file' % path
                    for path in sorted(known) if not place_of(levels, path)]


def unleveled(paths):
    folders = {path.split('/')[1] for path in paths if path.startswith('src/') and path.count('/') > 1}
    return ['[check] layers: src has %d folders, and no setting gives their levels, so nothing checks them: write '
            'the levels' % len(folders)] if len(folders) > 1 else []


def faults(args, levels, paths):
    known = {path for path in paths if classes(args.root)[path][1] and not path.startswith(OUTSIDE)}
    found = level_faults(levels, known) if levels else unleveled(paths)
    uses = all_uses(args, sorted(path for path in known if not levels or place_of(levels, path)), known)
    found += ['%s: uses %s, which is not in a layer below' % (path, others[0]) for path, given in uses.items()
              for others in given if levels and all(refused(levels, path, other) for other in others)]
    return found + circles_of(uses), len(uses)


def main():
    args = arguments(*OF_BUILD)
    root = args.root
    levels = config_of(root).get('check', {}).get('layers', [])
    if not all(isinstance(level, list) and level for level in levels):
        die('[check] layers is a list of levels, and each level is a list of folders')
    report(*faults(args, levels, [path for path, (one, _) in classes(root).items() if one != TEST]))
