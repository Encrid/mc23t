# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""download gets an archive 1 time for all the projects of the machine, and gives
it only after a check of its digest. The length of a digest tells if it is a
sha256 or a sha512.

GONE            The server knows no such file. A maker removes old versions.
ROUNDS          The old bytes can be the fault, so a mirror that goes on from
                some gets 1 more try, from byte 0.
shared_archive  A download that stopped goes on from its bytes. If the digest
                is then wrong, it starts again from byte 0, 1 time, since the
                old bytes can be the fault.
mirrors_of      The mirrors of zig in a random order, so that no mirror gets
                the load of each run. The project of zig asks a tool to use
                them: https://ziglang.org/download/community-mirrors/
mirrored        A slow or broken mirror ends its try, and the next one goes on
                from the bytes that are there.
copied          The limit of the speed starts after grace seconds. It does not
                count the head of the answer, so a mirror that sends its head
                1 byte at a time holds the run.
"""
import functools
import hashlib
import http.client
import random
import sys
import time
import urllib.request

from core.files import own_name, read_whole
from core.folders import WAIT, store_folder
from core.machine import SYSTEM
from core.own_writes import cleared, opened_own, put_whole
from core.report import die

MIRRORS = 'zig-mirrors.txt'
GONE, ROUNDS = (404, 410), 2
REMOVED = '. It has probably removed this version, so state a newer one and its digest'


def lock_file(lock):
    while not SYSTEM.take_lock(lock.fileno()):
        time.sleep(WAIT)


def archive_folder(fetch):
    return store_folder() / fetch['archives']


def continued(url, part, had, timeout):
    try:
        return downloaded(url, part, had, timeout)
    except urllib.error.HTTPError as error:
        die('%s: the server answers %d%s' % (url, error.code, REMOVED if error.code in GONE else ''))


def shared_archive(url, digest, folder, fetch, mirrors=None):
    path = folder / url.rsplit('/', 1)[1]
    part = path.with_name(path.name + '.part')
    folder.mkdir(parents=True, exist_ok=True)
    with opened_own(folder / 'lock', 'a+b') as lock:
        lock_file(lock)
        if path.is_file() and digest_of(path, digest) != digest:
            cleared(path)
            print('%s in the archives has a different digest: downloading it again' % path.name, file=sys.stderr,
                  flush=True)
        if mirrors and not path.is_file():
            ask_mirrors(mirrors(), path, digest, fetch)
        kept = size_of(part) > 0
        while not path.is_file():
            had = size_of(part)
            print('downloading %s from byte %d' % (path.name, had), file=sys.stderr, flush=True)
            if not continued(url, part, had, fetch['timeout']):
                now = size_of(part)
                if now == had:
                    die('%s stops at %d bytes. Look if this machine has the network, and run the same command again. '
                        'The store then keeps the file, so no later run needs the network for it' % (url, now))
                continue
            found = digest_of(part, digest)
            if found != digest:
                cleared(part)
                if kept:
                    kept = False
                    continue
                die('%s is not what the maker publishes: its digest is %s' % (path.name, found))
            put_whole(part, path)
    return path


def ask_mirrors(addresses, path, digest, fetch):
    for address in addresses:
        if mirrored(address, path, digest, fetch):
            break


def size_of(path):
    return path.stat().st_size if path.is_file() else 0


def mirrors_of(zig, fetch, file):
    kept = archive_folder(fetch) / MIRRORS
    if not kept.is_file() or time.time() - kept.stat().st_mtime > fetch['mirrors_age']:
        kept.parent.mkdir(parents=True, exist_ok=True)
        part = own_name(kept)
        try:
            if mirror_gives(zig['mirrors'], part, 0, fetch) and mirror_lines(part):
                put_whole(part, kept)
            cleared(part)
        except OSError as error:
            print('the list of the mirrors stays as it is: %s' % error, file=sys.stderr, flush=True)
    lines = mirror_lines(kept)
    return ['%s/%s?source=%s' % (line, file, zig['source']) for line in random.sample(lines, len(lines))]


def mirror_lines(path):
    try:
        lines = read_whole(path).decode('utf-8', 'replace').split()
    except OSError:
        return []
    return [line for line in lines if line.startswith('https://') and line.isascii()]


def mirrored(url, path, digest, fetch):
    part = path.with_name(path.name + '.part')
    for _ in range(ROUNDS if size_of(part) else 1):
        had = size_of(part)
        print('downloading %s from byte %d' % (url, had), file=sys.stderr, flush=True)
        if not mirror_gives(url, part, had, fetch):
            print('the mirror does not give %s' % path.name, file=sys.stderr, flush=True)
            return False
        if digest_of(part, digest) == digest:
            put_whole(part, path)
            return True
        cleared(part)
        print('the mirror gives %s with a different sha256' % path.name, file=sys.stderr, flush=True)
    return False


def mirror_gives(url, part, had, fetch):
    try:
        return downloaded(url, part, had, fetch['mirror_timeout'], fetch['mirror_rate'], fetch['mirror_size'])
    except (urllib.error.HTTPError, ValueError):
        return False


def digest_of(path, like):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha512' if len(like) == 128 else 'sha256').hexdigest()


def downloaded(url, part, had, timeout, rate=0, most=0):
    asked = urllib.request.Request(url, headers={'Range': 'bytes=%d-' % had} if had else {})
    try:
        with urllib.request.urlopen(asked, timeout=timeout) as got, disk_done(
                part, lambda: opened_own(part, 'ab' if got.getcode() == 206 else 'wb', buffering=0)) as f:
            return copied(got, part, f, (timeout, rate, most))
    except urllib.error.HTTPError as error:
        if error.code != 416 or not had:
            raise
        return True
    except (OSError, http.client.HTTPException):
        return False


def disk_done(path, act):
    try:
        return act()
    except OSError as error:
        die('%s cannot be written: %s' % (path.as_posix(), error))


def block_written(part, f, block):
    rest = memoryview(block)
    while rest:
        rest = rest[disk_done(part, functools.partial(f.write, rest)):]


def copied(got, part, f, limits):
    (grace, rate, most), start, size = limits, time.monotonic(), 0
    while block := got.read1(1 << 16):
        block_written(part, f, block)
        size, spent = size + len(block), time.monotonic() - start
        if getattr(got, 'length', None) == 0:
            return True
        if (most and size > most) or (spent > grace and size < rate * spent):
            return False
    return not getattr(got, 'length', 0)
