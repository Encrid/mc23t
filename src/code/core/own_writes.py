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
_nearer     A program of a test can make a path that is too long for a call of
            the system: Linux takes 4095 bytes. So a folder that is FAR goes up
            to the top before anybody asks for its names. The top can lack the
            right for a new name.
when_free   Windows refuses a file for a moment while another run gives it its
            name, and a new text for a file that somebody reads. So it tries
            again, for `most` seconds.
put_whole   Gives a finished file or folder its name. `enough` tells that the
            other run did the same work.
put_data    A pipe or a full disk can take a part of the bytes.
lock_opened Asks to make the file only if it is not there. Linux can refuse
            that flag in /tmp for a file of a different user.
zip_extracted
            The folder is asked for 1 time, and no name in the archive can lead
            out of it. A question for each of 20,000 files takes minutes.
            Python drops the rights of a zip to run a file, so it gives them.
swapped     Works also while a program holds the file open.
own_word    A word that no other run has. The number of a process is no such
            word: in 2 containers with 1 store, 2 processes can have the same.
part_beside The form of a name of a part.
old_parts   A run that stopped leaves its file or folder there. Nobody has that
            name again, so each later one removes what is OLD. In a folder of
            a person, only the parts of 1 name are ours.
OLD         The seconds after which no run still works on such a file.
text_given  The only way out of our folders, for the files that a project gets
            from us. It makes a new file, or changes one whose text the caller
            read before. Only setup/ calls it. The new text has a file of its
            own first, so a run that stops leaves the old file whole. Only a
            kill or a loss of power leaves the part, beside it in the folder of
            the person. A call for that file more than a day later removes it.

            The new file has the mode of the old one. On Windows it has the
            rights of the folder, and not those that only the old file had.
need_same   Looks again just before the change, since the text took some time.
"""
import contextlib
import functools
import os
import re
import shutil
import stat
import time
import zipfile
from pathlib import Path, PureWindowsPath

from core.folders import build_folder, lock_folder, machine_folder, start_root, store_folder
from core.machine import SYSTEM
from core.report import die

HELD, OLD, FAR, PART = 5, 86400, 2000, re.compile(r'(.+)\.[0-9a-f]{16}\.part')
REFUSED = 'refused for %g seconds, since another program holds it or this user has no right'
OUT = 'MTC_OUT'
NAMES = (OUT, 'MTC_ROOT', 'MTC_STORE', 'MC23T_LOCKS', 'MC23T_MACHINE')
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


def need_own(path, inside=None, itself=False):
    if not is_own(path, inside, itself):
        die('%s is not in %s, so the tools write nothing there and remove nothing there' % (
            real_place(path, itself).as_posix(), Path(inside).as_posix() if inside else 'a folder of the tools'))


def own_path(path, inside=None, itself=False):
    need_own(path, inside, itself)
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


def _let_change(path):
    for one in (path.parent, path):
        if is_own(one) and not is_link(one):
            SYSTEM.let_delete(one)


def _names_in(folder):
    for refused in (False, True):
        try:
            with os.scandir(folder) as found:
                return [(Path(one.path), one.is_dir(follow_symlinks=False)) for one in found]
        except FileNotFoundError:
            return []
        except PermissionError:
            if refused:
                raise
            _let_change(folder)


def _removed(path, folder=False):
    for refused in (False, True):
        try:
            if folder:
                os.rmdir(path)
            else:
                os.unlink(path)
            return
        except FileNotFoundError:
            return
        except PermissionError:
            if refused:
                raise
            _let_change(path)


def _nearer(folder, top):
    if len(os.fsencode(folder)) < FAR:
        return folder
    near = top / own_word()
    for refused in (False, True):
        try:
            os.rename(folder, near)
            return near
        except FileNotFoundError:
            return folder
        except PermissionError:
            if refused:
                raise
            _let_change(folder)
            SYSTEM.let_delete(top)


def cleared(path, sure=True, inside=None):
    path = own_path(path, inside, itself=True)
    folders = [path] if path.is_dir() and not is_link(path) else []
    with contextlib.nullcontext() if sure else contextlib.suppress(OSError):
        for folder in folders:
            for one, holds in _names_in(folder):
                if holds and not is_link(one):
                    folders.append(_nearer(one, path))
                else:
                    _removed(one)
        for folder in reversed(folders):
            _removed(folder, folder=True)
        if not folders:
            _removed(path)


def empty_removed(folder):
    own_path(folder, itself=True).rmdir()


def _wait_more(error, end, most):
    if time.monotonic() > end:
        raise PermissionError(error.errno, REFUSED % most, error.filename, None, error.filename2) from None
    time.sleep(0.01)


def when_free(act, most=HELD):
    end = time.monotonic() + most
    while True:
        try:
            return act()
        except PermissionError as error:
            _wait_more(error, end, most)


def _put_named(source, target, enough=lambda: False, most=HELD):
    end = time.monotonic() + most
    while True:
        try:
            os.replace(source, target)
            return
        except PermissionError as error:
            if enough():
                return
            _wait_more(error, end, most)


def put_whole(part, path, enough=lambda: False, most=HELD):
    _put_named(own_path(part, itself=True), own_path(path, itself=True), enough, most)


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


def put_data(out, data):
    if out.write(data) != len(data):
        die('%s took only a part of %d bytes' % (out.name, len(data)))


def need_at(opened, place):
    if opened.seek(place) != place:
        die('%s does not go to the place %d' % (opened.name, place))


def text_written(path, text, newline=None, inside=None):
    with open(own_path(path, inside), 'w', encoding='utf-8', newline=newline) as out:
        put_data(out, text)


def data_written(path, data, inside=None):
    with open(own_path(path, inside), 'wb') as out:
        put_data(out, data)


def copied_file(source, target, keeps='text', inside=None):
    place = own_path(target, inside)
    if COPIES[keeps](source, place) != place:
        die('the copy of %s is not at %s' % (source, place))


def copied_folder(source, target, **how):
    place = own_path(target)
    if shutil.copytree(source, place, **how) != place:
        die('the copy of %s is not at %s' % (source, place))


def linked_file(source, target, inside=None):
    os.link(source, own_path(target, inside))


def linked_folder(source, target):
    SYSTEM.link_folder(source, own_path(target))


def rights_given(path, mode):
    own_path(path).chmod(mode)


def all_extracted(packed, folder, **how):
    packed.extractall(own_path(folder), **how)


def zip_extracted(zipped, members, folder):
    need_own(folder)
    for member in members:
        name = PureWindowsPath(member.filename)
        if name.drive or name.root or '..' in name.parts:
            die('%s in an archive leads out of %s' % (member.filename, folder.as_posix()))
        made, runs = zipped.extract(member, folder), member.external_attr >> 16 & 0o111
        if runs:
            os.chmod(made, os.stat(made).st_mode | runs)


def own_word():
    return os.urandom(8).hex()


def part_beside(path):
    return path.with_name('%s.%s.part' % (path.name, own_word()))


def old_parts(folder, name=None):
    for left in folder.glob('*.part'):
        whole = PART.fullmatch(left.name)
        with contextlib.suppress(OSError):
            if whole and name in (None, whole[1]) and time.time() - left.stat().st_mtime > OLD:
                yield left


def text_there(path):
    return path.read_text(encoding='utf-8', errors='replace') if path.is_file() else None


def need_same(path, *texts):
    if text_there(path) not in texts:
        die('%s changed while this run read it: run the same command again' % path.as_posix())


def need_writable(path):
    if not os.access(path, os.W_OK):
        die('%s can only be read, so this run does not change it: give yourself the right to write it, and run the '
            'command again' % path.as_posix())


def text_given(path, text, old=None, mode=None):
    now = text_there(path)
    need_same(path, old, text)
    path.parent.mkdir(parents=True, exist_ok=True)
    place = Path(SYSTEM.real_path(path))
    for left in old_parts(place.parent, place.name):
        with contextlib.suppress(OSError):
            left.unlink(missing_ok=True)
    part = part_beside(place)
    try:
        if now != text:
            with open(part, 'x', encoding='utf-8', newline='\n') as out:
                put_data(out, text)
            if now is not None:
                need_writable(place)
                part.chmod(stat.S_IMODE(os.stat(place).st_mode))
            need_same(path, now)
            _put_named(part, place)
    finally:
        part.unlink(missing_ok=True)
    if mode:
        place.chmod(mode)
