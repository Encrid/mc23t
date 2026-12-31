# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_uses gives the files that each source and header of C includes.

A name in angle brackets counts too, since a build can find a header of the
project with it.

unknown   The compiler reads only the branches of #if for its target. This
          reads all of them. A header can be of the project, of its sources,
          of the build, of the tools for its tests, or of zig for each system.
          A header of the build counts also before the first build.
in_zig    zig has 24,000 headers. So it looks only for this 1 name, in each
          folder that a compiler of zig gets with -I. Windows finds a file also
          by a name with other capital letters, so it compares the names.
library_uses  A file that includes a header of ours can use all that this
              header includes. So it uses the library too.
"""
import functools
import os
from pathlib import Path

from building.build_setup import ready
from building.project_parts import artifacts
from building.step_inputs import output_of
from core.c import includes
from core.file_classes import classes
from core.folders import SOURCE
from core.other_builds import other_builds


def file_uses(args, paths, known):
    root, names = Path(args.root), includes.by_name(known)
    return {path: [mine for name in includes.includes_of(root, path)
                   if (mine := includes.header_named(path, name, names))] for path in paths}


@functools.cache
def entries_of(folder):
    return frozenset(os.listdir(folder)) if os.path.isdir(folder) else frozenset()


@functools.cache
def in_zig(zig, name):
    parts = [part for part in name.split('/') if part not in ('.', '..')]
    return any(all(part in entries_of('/'.join([folder.as_posix(), *parts[:at]])) for at, part in enumerate(parts))
               and (folder / '/'.join(parts)).is_file() for form in ('include', '*/include', 'libc/include/*')
               for folder in (Path(zig).parent / 'lib').glob(form))


def unknown(args, paths):
    config, values = ready(args)
    root, others = Path(args.root), other_builds(args.root)
    names = includes.by_name([path for path in classes(root)] + [
        path.as_posix() for folder in (values['build'] + '/third_party', SOURCE / 'testing' / 'runtime')
        for path in Path(folder).rglob('*')] + [
            output_of(config, values, artifact)[1].as_posix() for artifact in artifacts(config)])
    return ['%s: includes %s, and no file of the project, of its sources or of a system has that name' % (path, name)
            for path in paths if path not in others for name in includes.includes_of(root, path)
            if not (includes.header_named(path, name, names) or in_zig(values['zig'], name))]


def library_uses(args, paths):
    root, folder = Path(args.root), Path(ready(args)[1]['build']) / 'third_party'
    ours, names = includes.by_name(paths), includes.by_name([path.as_posix() for path in folder.rglob('*')])
    direct = {path: {file for name in includes.includes_of(root, path) if not includes.header_named(path, name, ours)
                     for file in includes.header_named(path, name, names)} for path in paths}
    found = {path: set(files) for path, files in direct.items()}
    for header, sources in includes.includers(root, paths, ()).items():
        for path in sources:
            found[path] |= direct[header]
    return found
