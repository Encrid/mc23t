# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""unpack makes a folder from an archive, also while other runs use the folder.

A folder that is whole stays, since the zig in it can run at this moment. A
new folder gets its name in 1 rename, so no run sees a half of it.

STAMP       The file that states all that decides what is in the folder: the
            digest of each archive, and which of its files the folder gets. So
            a new `keep` unpacks the archive again.
Pack        An archive, and which of its files the folder gets.
RENAMING    The seconds to wait for a program that uses a file of the folder.
is_whole    Reads names and sizes only. A file of the right size with other
            bytes stays if the program still answers. A file that `keep` does
            not name must not be there.
readable    Python reads zstd only from 3.14 on, and the tools run from 3.11.
            So the system changes such an archive into a plain one first. 2
            tools can share the archive, so its lock holds their runs apart.
unpacked    The filter data refuses a path outside the folder.
"""
import contextlib
import dataclasses
import fnmatch
import json
import os
import tarfile
import zipfile

from core.files import sha256
from core.machine import SYSTEM
from core.own_writes import all_extracted, cleared, opened_own, own_path, put_whole, text_written, zip_extracted
from core.report import die
from fetching.download import archive_folder, lock_file, shared_archive

STAMP = 'fetched.txt'
RENAMING = 60
ZIPS = ('.zip', '.nupkg')
ZSTD = '.zst'


@dataclasses.dataclass(frozen=True)
class Pack:
    url: str
    digest: str
    keep: object = None
    mirrors: object = None


def folder_stamp(packs):
    return ' '.join(pack.digest + (':' + sha256(json.dumps(pack.keep).encode())[:16] if pack.keep else '')
                    for pack in packs)


def fetched(url, digest, folder, fetch, keep=None, mirrors=None):
    archive = shared_archive(url, digest, archive_folder(fetch) / digest[:64], fetch, mirrors)
    cleared(folder)
    folder.mkdir(parents=True)
    unpacked(archive, folder, keep)


@contextlib.contextmanager
def one_run(folder):
    folder.parent.mkdir(parents=True, exist_ok=True)
    with opened_own(folder.with_name(folder.name + '.lock'), 'a+b') as lock:
        lock_file(lock)
        yield


def made_whole(packs, folder, fetch, found):
    archives = [(readable(shared_archive(pack.url, pack.digest, archive_folder(fetch) / pack.digest[:64], fetch,
                                         pack.mirrors)), pack.keep) for pack in packs]
    fresh, old = (folder.with_name(folder.name + end) for end in ('.new', '.old'))
    for left in (fresh, old):
        cleared(left)
    if is_whole(archives, folder):
        part = folder / (STAMP + '.part')
        text_written(part, folder_stamp(packs))
        put_whole(part, folder / STAMP)
        if found():
            return
    fresh.mkdir()
    for archive, keep in archives:
        unpacked(archive, fresh, keep)
    text_written(fresh / STAMP, folder_stamp(packs))
    if folder.exists():
        given_name(folder, old)
    given_name(fresh, folder)
    cleared(old, sure=False)


def readable(archive):
    if archive.suffix != ZSTD:
        return archive
    plain = archive.with_name(archive.stem)
    with opened_own(archive.parent / 'lock', 'a+b') as lock:
        lock_file(lock)
        if not plain.is_file():
            part = plain.with_name(plain.name + '.part')
            SYSTEM.plain_archive(archive, own_path(part))
            put_whole(part, plain)
    return plain


def is_whole(archives, folder):
    rows = [(name, size, wanted(name, keep)) for archive, keep in archives for name, size in packed_files(archive)]
    kept = {name for name, _, mine in rows if mine}
    return folder.is_dir() and all(has_size(folder / name, size) if mine else name in kept or not os.path.lexists(
        folder / name) for name, size, mine in rows)


def has_size(path, size):
    return os.path.lexists(path) if size is None else path.is_file() and path.stat().st_size == size


def packed_files(archive):
    if archive.suffix not in ZIPS:
        with tarfile.open(archive) as packed:
            return [(member.name, member.size if member.isreg() else None) for member in packed if not member.isdir()]
    with zipfile.ZipFile(archive) as zipped:
        return [(member.filename, member.file_size) for member in zipped.infolist() if not member.is_dir()]


def given_name(folder, new):
    try:
        put_whole(folder, new, most=RENAMING)
    except PermissionError:
        die('%s cannot get the name %s: a program uses a file of it, or you cannot write there. '
            'Stop that program or change the rights, and run the same command again' % (folder.as_posix(), new.name))


def wanted(name, keep):
    inner = name.split('/', 1)[1] if '/' in name else ''
    return keep is None or any(fnmatch.fnmatchcase(inner, glob) for glob in keep)


def unpacked(path, folder, keep=None):
    if path.suffix not in ZIPS:
        with tarfile.open(path) as packed:
            try:
                return all_extracted(packed, folder, filter='data',
                                     members=(member for member in packed if wanted(member.name, keep)))
            except tarfile.FilterError as error:
                die('%s: %s' % (path.name, error))
    with zipfile.ZipFile(path) as zipped:
        zip_extracted(zipped, [one for one in zipped.infolist() if wanted(one.filename, keep)], folder)
