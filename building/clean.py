# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""clean removes what the tools made in the output folder.

PINS        clean keeps these tools and the sources, so the next build
            downloads nothing. It keeps the seeds that failed too, since nobody
            can make them again.
all         Removes the whole folder, as after a new copy of the project.
writable    A git object is read only, and Windows does not remove it so.
removed     Keeps a folder that holds a kept folder, and removes the rest.
"""
import os
import shutil
import stat
import sys
from pathlib import Path

from core.arguments import arguments
from core.locks import folder_free
from core.report import die
from core.settings import config_of, pinned_folder
from core.variables import located, this_target, variables

PINS = ('zig', 'llvm', 'dotnet', 'csharp_guidelines')


def writable(func, path, _):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def scrub(path):
    shutil.rmtree(path, **({'onexc': writable} if sys.version_info >= (3, 12) else {'onerror': writable}))


def removed(folder, kept):
    for path in sorted(folder.iterdir()):
        if path in kept:
            continue
        if any(path in keep.parents for keep in kept):
            removed(path, kept)
        elif path.is_dir():
            scrub(path)
        else:
            os.chmod(path, stat.S_IWRITE)
            path.unlink()


def main():
    args = arguments(everything='--all')
    config = config_of(args.root)
    target = args.target or this_target(config['targets']) or die('no target runs here: name one')
    values = variables(config, args, target, '')
    build = Path(values['build']).resolve()
    if not build.is_dir():
        return print('nothing to clean: %s is not there' % build.as_posix())
    lock = folder_free(build)
    if lock is None:
        die('another run uses %s' % build.as_posix())
    if args.everything:
        os.close(lock)
        scrub(build)
    else:
        pins = [pinned_folder(config[pin]).resolve() for pin in PINS]
        kept = {path for folder in pins for path in (folder, folder.with_name(folder.name + '.lock'))}
        kept |= {located(source['into'], values).resolve() for source in config.get('source', [])}
        kept |= {build / 'tmp' / 'seeds' / 'failed'}
        kept |= {build / 'folder.lock'}
        removed(build, kept)
        os.close(lock)
    print('cleaned %s' % build.as_posix())
