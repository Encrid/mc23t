# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""file_uses gives the files that each source and header of C includes.

A name in angle brackets counts too, since a build can find a header of the
project with it.

unknown   The compiler reads only the branches of #if for its target. This
          reads all of them. A header can be of the project, of its sources,
          of the build, or of zig for each system.
"""
from pathlib import Path

from building.build_setup import ready
from core.c import includes
from core.file_classes import classes
from core.other_builds import other_builds


def file_uses(args, paths, known):
    root, names = Path(args.root), includes.by_name(known)
    return {path: [mine for name in includes.includes_of(root, path)
                   if (mine := includes.header_named(path, name, names))] for path in paths}


def unknown(args, paths):
    config, values = ready(args)
    root, others = Path(args.root), other_builds(args.root)
    names = includes.by_name([path for path in classes(root)] + [
        path.as_posix() for folder in (values['build'] + '/third_party', values['out'],
                                       Path(values['zig']).parent / 'lib') for path in Path(folder).rglob('*')])
    return ['%s: includes %s, and no file of the project, of its sources or of a system has that name' % (path, name)
            for path in paths if path not in others for name in includes.includes_of(root, path)
            if not includes.header_named(path, name, names)]
