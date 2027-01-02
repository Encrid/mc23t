# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""clean removes what the tools made in the output folder.

main        Keeps the sources, so the next build downloads nothing. It keeps
            the seeds that failed too, since nobody can make them again.
all         Removes the whole folder, as after a new copy of the project. The
            store stays, since other projects use it. The lock goes last, so no
            run builds in the folder before that.
TAKES       A source can go to a place that a variable names. To remove all,
            no variable is needed. No form needs a target.
kept_places A source can have a folder for each target.
removed     Keeps a folder that holds a kept folder, and removes the rest.
"""
import os
from pathlib import Path

from core.arguments import arguments, mode_in
from core.locks import LOCK, folder_free, lock_removed
from core.own_writes import cleared, is_link
from core.report import die
from core.settings import config_of
from core.variables import located, outputs_of, variables

TAKES = {'--all': (), '': ('--set',)}


def kept_places(config, args, build):
    found = {build / 'tmp' / 'seeds' / 'failed', build / LOCK}
    for target in config['targets']:
        values = variables(config, args, target, '')
        found |= {located(source['into'], values).resolve() for source in config.get('source', [])}
    return found


def removed(folder, kept):
    left = [folder]
    while left:
        for path in sorted(left.pop().iterdir(), key=Path.as_posix):
            if path in kept:
                continue
            if any(path in keep.parents for keep in kept) and not is_link(path):
                left.append(path)
            else:
                cleared(path)


def main():
    args = arguments('--out', *TAKES[mode_in(TAKES)], everything='--all')
    config = config_of(args.root)
    build = outputs_of(config, args)
    if not build.is_dir():
        return print('nothing to clean: %s is not there' % build.as_posix())
    lock = folder_free(build)
    if lock is None:
        die('another run uses %s' % build.as_posix())
    removed(build, {build / LOCK} if args.everything else kept_places(config, args, build))
    if args.everything:
        lock_removed(lock, build)
    else:
        os.close(lock)
    print('cleaned %s' % build.as_posix())
