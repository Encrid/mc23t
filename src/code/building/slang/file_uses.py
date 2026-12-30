# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_uses finds the module behind each import of Slang, and the file behind
each include.

used_by        Each name with the files that it can mean, or with none.
compiled_with  The files that slangc compiles with the sources. It looks
               beside the file, then in each folder of -I. A module that a
               different one hides is not among them.
library_uses   A module can pass a library of others on to each file that
               imports it. So that file uses the library too.
unknown        The standard modules beside slangc count too. Most of them have
               only a compiled form.
"""
from pathlib import Path

from building.build_setup import ready
from core.c import includes
from core.file_classes import classes
from syntax.slang import text_rules

COMPILED = '.slang-module'


def used_by(root, path, names):
    text = (root / path).read_text(encoding='utf-8', errors='replace')
    for name, asked in names_asked(root, path, text):
        yield name, next((mine for one in asked if (mine := includes.header_named(path, one, names))), ())


def file_uses(args, paths, known):
    root, names = Path(args.root), includes.by_name(known)
    return {path: [mine for _, mine in used_by(root, path, names) if mine] for path in paths}


def names_asked(root, path, text):
    return [(name, text_rules.files_of(name)) for name in text_rules.names_in(text)] + [
        (name, [name]) for name in includes.includes_of(root, path)]


def file_in(folders, names):
    places = [folder / one for folder in folders for one in names]
    return next((place.resolve() for place in places if place.is_file()), None)


def compiled_with(root, sources, command):
    folders = [flag[2:] for flag in command if flag.startswith('-I')]
    found, waiting = set(), list(sources)
    while waiting:
        path = waiting.pop()
        text = (root / path).read_text(encoding='utf-8', errors='replace')
        for _, names in names_asked(root, path, text):
            first = file_in([(root / path).parent, *(root / one for one in folders)], names)
            if first and first.is_relative_to(root) and (mine := first.relative_to(root).as_posix()) not in found:
                found.add(mine)
                waiting.append(mine)
    return found


def library_uses(args, paths):
    if not paths:
        return {}
    root, base = Path(args.root), Path(ready(args)[1]['build']) / 'third_party'
    names = includes.by_name([*paths, *(path.as_posix() for path in base.rglob('*') if path.is_file())])
    uses = {path: list(used_by(root, path, names)) for path in paths}
    given = {path: text_rules.passed_on((root / path).read_text(encoding='utf-8'))
             | set(includes.includes_of(root, path)) for path in paths}
    found = {path: {file for _, mine in uses[path] for file in mine} for path in paths}
    grown = True
    while grown:
        before = sum(map(len, found.values()))
        for path in paths:
            for other in found[path] & set(paths):
                found[path] = found[path] | {file for name, mine in uses[other] if name in given[other]
                                             for file in mine}
        grown = sum(map(len, found.values())) > before
    return {path: files - set(paths) for path, files in found.items()}


def unknown(args, paths):
    if not paths:
        return []
    values = ready(args)[1]
    folders = (values['build'] + '/third_party', values['out'], Path(values['slangc']).parent.parent)
    names = includes.by_name([*classes(args.root)] + [path.as_posix().replace(COMPILED, text_rules.END)
                                                      for folder in folders for path in Path(folder).rglob('*')])
    return ['%s: imports or includes %s, and no file of the project, of its sources or of slangc has that name'
            % (path, name) for path in paths for name, mine in used_by(Path(args.root), path, names) if not mine]
