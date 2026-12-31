# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""copied_trees has the folders of the changed copies of the sources.

settled  Moves only the files that changed. zig sees a new file as a change,
         also if its bytes are the same.
copied_ones  Each file of the code in TOPS, for 1 language. A tool of the
         project is outside of them, so no copy has it and no run measures it.
begun    The copy starts with each file of the code. Then each language writes
         its own files into it.
"""
from pathlib import Path

from core.file_classes import CODE, taken
from core.own_writes import cleared, copied_folder, put_whole

TOPS = 'src', 'include'


def tree(values, run):
    return Path(values['build']) / run / 'tree'


def new_tree(values, run):
    return Path(values['build']) / run / 'tree.new'


def settled(values, run):
    fresh, where = new_tree(values, run), tree(values, run)
    kept = {path.relative_to(fresh).as_posix() for path in fresh.rglob('*') if path.is_file()}
    folders = {path.relative_to(fresh).as_posix() for path in fresh.rglob('*') if path.is_dir()}
    for path in sorted(where.rglob('*'), reverse=True, key=Path.as_posix) if where.is_dir() else []:
        name = path.relative_to(where).as_posix()
        if path.is_file() and name not in kept:
            cleared(path)
        elif path.is_dir() and name not in folders and not any(path.iterdir()):
            cleared(path)
    for name in sorted(folders):
        (where / name).mkdir(parents=True, exist_ok=True)
    for name in sorted(kept):
        old, new = where / name, fresh / name
        if old.is_dir():
            cleared(old)
        if old.is_file() and old.read_bytes() == new.read_bytes():
            continue
        old.parent.mkdir(parents=True, exist_ok=True)
        put_whole(new, old)
    cleared(fresh)


def copied_ones(root, language):
    return [path for path in taken(root, (CODE,), (language,)) if path.partition('/')[0] in TOPS]


def begun(values, run):
    root, where = Path(values['root']), new_tree(values, run)
    cleared(where)
    where.mkdir(parents=True)
    for top in TOPS:
        if (root / top).is_dir():
            copied_folder(root / top, where / top)
