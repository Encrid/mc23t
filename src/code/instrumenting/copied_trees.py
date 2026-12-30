# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""copied_trees has the folders of the changed copies of the sources.

settled  Moves only the files that changed. zig sees a new file as a change,
         also if its bytes are the same.
begun    The copy starts with each file of the code. Then each language writes
         its own files into it.
"""
import os
import shutil
from pathlib import Path


def tree(values, run):
    return Path(values['build']) / run / 'tree'


def new_tree(values, run):
    return Path(values['build']) / run / 'tree.new'


def settled(values, run):
    fresh, where = new_tree(values, run), tree(values, run)
    kept = {path.relative_to(fresh).as_posix() for path in fresh.rglob('*') if path.is_file()}
    folders = {path.relative_to(fresh).as_posix() for path in fresh.rglob('*') if path.is_dir()}
    for path in sorted(where.rglob('*'), reverse=True) if where.is_dir() else []:
        name = path.relative_to(where).as_posix()
        if path.is_file() and name not in kept:
            path.unlink()
        elif path.is_dir() and name not in folders and not any(path.iterdir()):
            path.rmdir()
    for name in sorted(folders):
        (where / name).mkdir(parents=True, exist_ok=True)
    for name in sorted(kept):
        old, new = where / name, fresh / name
        if old.is_dir():
            shutil.rmtree(old)
        if old.is_file() and old.read_bytes() == new.read_bytes():
            continue
        old.parent.mkdir(parents=True, exist_ok=True)
        os.replace(new, old)
    shutil.rmtree(fresh)


def begun(values, run):
    root, where = Path(values['root']), new_tree(values, run)
    shutil.rmtree(where, ignore_errors=True)
    where.mkdir(parents=True)
    for top in ('src', 'include'):
        if (root / top).is_dir():
            shutil.copytree(root / top, where / top)
