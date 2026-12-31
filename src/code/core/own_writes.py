# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""own_writes writes, moves and removes each file of a run. A path can come from
the settings, from a case or from a record. So each function here first looks
where the path really is, with all links resolved. It stops the run before the
first change if that place is in no folder of the tools.

own_folders The build folder of the project, the folder of --out, the store and
            the 2 folders of the locks. Each write asks for them, so they are
            read again only if 1 of the NAMES changes.
folder_made --out can name any folder. It is ours if it is empty, or if it has
            the file of our lock. A folder gets that file before anything else.
            So it is ours in the next run too, also if this one stops early.
own_path    `inside` names a smaller folder, for example that of a case. With
            `itself`, the name goes away or changes. The link counts then, and
            not the place that it shows.
cleared     Removes a file, a link or a whole folder. A link goes, and what it
            shows stays as it is. If another program removes a part at the same
            time, this goes on with the rest. A folder of ours with no right
            gets its right first.
when_free   Windows refuses a file for a moment while another run gives it its
            name, and a new text for a file that somebody reads. So it tries
            again, for `most` seconds. `enough` tells that the other run did
            the same work.
put_whole   Gives a finished file or folder its name.
lock_opened Asks to make the file only if it is not there. Linux can refuse
            that flag in /tmp for a file of a different user.
zip_extracted
            The folder is asked for 1 time, and no name in the archive can lead
            out of it. A question for each of 20,000 files takes minutes.
            Python drops the rights of a zip to run a file, so it gives them.
swapped     Works also while a program holds the file open.
text_given  The only way out of our folders, for the files that a project gets
            from us. It makes a new file, or changes one whose text the caller
            read before. Only setup/ calls it.
"""
import contextlib
import functools
import os
import shutil
import stat
import time
import zipfile
from pathlib import Path, PureWindowsPath

from core.folders import build_folder, lock_folder, machine_folder, start_root, store_folder
from core.machine import SYSTEM
from core.report import die

HELD = 5
REFUSED = 'refused for %g seconds, since another program holds it or this user has no right'
OUT = 'C23_OUT'
NAMES = (OUT, 'C23_ROOT', 'C23_STORE', 'MC23T_LOCKS', 'MC23T_MACHINE')
COPIES = {'text': shutil.copyfile, 'rights': shutil.copy, 'times': shutil.copy2}
LINKED = getattr(stat, 'IO_REPARSE_TAG_MOUNT_POINT', None)


@functools.cache
def folders_of(out, *_):
    given = [build_folder(start_root()), store_folder(), lock_folder(), machine_folder(), out]
    return [Path(SYSTEM.real_path(one)) for one in given if one]


def own_folders():
    return folders_of(*map(os.environ.get, NAMES))


def real_place(path, itself):
    path = Path(path)
    if itself and path.name not in ('', '.', '..'):
        return Path(SYSTEM.real_path(path.parent), path.name)
    return Path(SYSTEM.real_path(path))


def is_own(path, inside=None, itself=False):
    whole = real_place(path, itself)
    within = Path(SYSTEM.real_path(inside)) if inside else None
    return any(whole.is_relative_to(one) for one in own_folders()) and (
        within is None or whole != within and whole.is_relative_to(within))


def own_path(path, inside=None, itself=False):
    if not is_own(path, inside, itself):
        die('%s is not in %s, so the tools write nothing there and remove nothing there' % (
            real_place(path, itself).as_posix(), Path(inside).as_posix() if inside else 'a folder of the tools'))
    return Path(path)


def folder_made(folder):
    if is_own(folder):
        return
    mark = folder / 'folder.lock'
    if folder.is_dir() and any(folder.iterdir()) and not mark.is_file():
        die('--out names %s, and that folder holds files that the tools did not make' % folder.as_posix())
    os.environ[OUT] = str(folder)
    folder.mkdir(parents=True, exist_ok=True)
    os.close(lock_opened(mark))


def is_link(path):
    try:
        found = os.lstat(path)
    except OSError:
        return False
    return stat.S_ISLNK(found.st_mode) or getattr(found, 'st_reparse_tag', 0) == LINKED


def _done(act, path):
    with contextlib.suppress(FileNotFoundError):
        try:
            return act(path)
        except PermissionError:
            for one in (path.parent, path):
                if is_own(one) and not is_link(one):
                    SYSTEM.let_delete(one)
            return act(path)


def _names_in(folder):
    with os.scandir(folder) as found:
        return [(Path(one.path), one.is_dir(follow_symlinks=False)) for one in found]


def cleared(path, sure=True, inside=None):
    path = own_path(path, inside, itself=True)
    folders = [path] if path.is_dir() and not is_link(path) else []
    with contextlib.nullcontext() if sure else contextlib.suppress(OSError):
        for folder in folders:
            for one, holds in _done(_names_in, folder) or ():
                if holds and not is_link(one):
                    folders.append(one)
                else:
                    _done(os.unlink, one)
        for folder in reversed(folders):
            _done(os.rmdir, folder)
        if not folders:
            _done(os.unlink, path)


def empty_removed(folder):
    own_path(folder, itself=True).rmdir()


def when_free(act, enough=lambda: False, most=HELD):
    end = time.monotonic() + most
    while True:
        try:
            return act()
        except PermissionError as error:
            if enough():
                return None
            if time.monotonic() > end:
                raise PermissionError(error.errno, REFUSED % most, error.filename, None, error.filename2) from None
        time.sleep(0.01)


def put_whole(part, path, enough=lambda: False, most=HELD):
    source, target = own_path(part, itself=True), own_path(path, itself=True)
    when_free(lambda: os.replace(source, target), enough, most)


def swapped(source, target, inside=None):
    SYSTEM.rename_file(own_path(source, itself=True), own_path(target, inside, itself=True))


def lock_opened(path):
    try:
        return os.open(own_path(path), os.O_RDWR)
    except FileNotFoundError:
        return os.open(path, os.O_RDWR | os.O_CREAT, 0o666)


def zip_opened(path):
    return zipfile.ZipFile(own_path(path), 'w', zipfile.ZIP_DEFLATED)


def opened_own(path, mode, encoding=None, buffering=-1):
    return open(own_path(path), mode, buffering, encoding=encoding)


def text_written(path, text, newline=None, inside=None):
    own_path(path, inside).write_text(text, encoding='utf-8', newline=newline)


def data_written(path, data, inside=None):
    own_path(path, inside).write_bytes(data)


def copied_file(source, target, keeps='text', inside=None):
    return COPIES[keeps](source, own_path(target, inside))


def copied_folder(source, target, **how):
    shutil.copytree(source, own_path(target), **how)


def linked_file(source, target, inside=None):
    os.link(source, own_path(target, inside))


def linked_folder(source, target):
    SYSTEM.link_folder(source, own_path(target))


def rights_given(path, mode):
    own_path(path).chmod(mode)


def all_extracted(packed, folder, **how):
    packed.extractall(own_path(folder), **how)


def zip_extracted(zipped, members, folder):
    own_path(folder)
    for member in members:
        name = PureWindowsPath(member.filename)
        if name.drive or name.root or '..' in name.parts:
            die('%s in an archive leads out of %s' % (member.filename, folder.as_posix()))
        made, runs = zipped.extract(member, folder), member.external_attr >> 16 & 0o111
        if runs:
            os.chmod(made, os.stat(made).st_mode | runs)


def text_given(path, text, old=None, mode=None):
    now = path.read_text(encoding='utf-8', errors='replace') if path.is_file() else None
    if now not in (old, text):
        die('%s changed while this run read it: run the same command again' % path.as_posix())
    path.parent.mkdir(parents=True, exist_ok=True)
    if now != text:
        with open(path, 'x' if old is None else 'w', encoding='utf-8', newline='\n') as out:
            out.write(text)
    if mode:
        path.chmod(mode)
