# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""test_files puts the files of a case into its folder.

failure_kept
            Moves the folder of a case whose last run failed, before the case
            runs again. So the logs of a rare failure stay until the next one.
place_file  Links a file of the build. A copied program costs a scan of the
            antivirus at its start.
stamp       Tells if a case wrote into a file that it only got as a link.
"""
import contextlib
import os
from pathlib import Path

from core.own_writes import cleared, copied_file, linked_file, own_path, put_whole, text_written
from core.report import die
from core.variables import expand, located


FAILED = '.failed'


def source_of(item, outputs, values):
    name = expand(item, values)
    return outputs[name] if name in outputs else Path(values['root']) / name


def failure_kept(out, where):
    folder, kept = Path(out) / 'cases' / where, Path(out) / 'failed' / where
    mark = Path(str(folder) + FAILED)
    if not mark.is_file() or not folder.is_dir():
        return
    cleared(kept)
    kept.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(PermissionError):
        put_whole(folder, kept)
    cleared(mark)


def failure_marked(out, where):
    mark = Path(out) / 'cases' / (where + FAILED)
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.touch()


def place_file(source, target, values):
    cleared(target, inside=values['case'])
    if Path(source).resolve().is_relative_to(Path(values['build'])):
        try:
            linked_file(source, target, values['case'])
            return True
        except OSError:
            pass
    copied_file(source, target, 'rights', values['case'])
    return False


def stamp(path):
    try:
        found = os.stat(path)
    except OSError:
        return None
    return found.st_size, found.st_mtime_ns


def sources_of(item, outputs, values):
    name = expand(item, values)
    if '*' not in name:
        return [source_of(item, outputs, values)]
    found = sorted((path for path in Path(values['root']).glob(name) if path.is_file()), key=Path.as_posix)
    return found or die('%s: no file matches the pattern' % name)


def place_files(use, outputs, values):
    linked = {}
    for folder, held in use.get('folders', {}).items():
        own_path(located(folder, values) / 'x', values['case']).parent.mkdir(parents=True, exist_ok=True)
        for item in held:
            for source in sources_of(item, outputs, values):
                if place_file(source, located(folder, values) / source.name, values):
                    linked[Path(source)] = stamp(source)
    for path, text in use.get('files', {}).items():
        cleared(located(path, values), inside=values['case'])
        located(path, values).parent.mkdir(parents=True, exist_ok=True)
        text_written(located(path, values), expand(text, values), '\n', values['case'])
    return linked
