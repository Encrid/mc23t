# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""download gets an archive 1 time for all the worktrees of a checkout, and gives
it only after a check of its digest. The length of a digest tells if it is a
sha256 or a sha512.

archive_folder  The folder of the archives, in the main checkout. A project
                inside a different repository keeps its own.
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
import hashlib
import http.client
import os
import random
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from core.folders import HERE
from core.report import die

if os.name == 'nt':
    import msvcrt
else:
    import fcntl

MIRRORS = 'zig-mirrors.txt'


def archive_folder(fetch):
    asked = ['git', 'rev-parse', '--path-format=absolute', '--show-toplevel', '--git-common-dir']
    said = subprocess.run(asked, cwd=HERE, capture_output=True, text=True) if shutil.which('git') else None
    top, common = (said.stdout.split('\n') + ['', ''])[:2] if said and said.returncode == 0 else ('', '')
    own = top and Path(top).resolve() == HERE.resolve()
    return (Path(common).parent if own else HERE) / fetch['archives']


def shared_archive(url, digest, folder, fetch, mirrors=None):
    path = folder / url.rsplit('/', 1)[1]
    part = path.with_name(path.name + '.part')
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / 'lock', 'a+b') as lock:
        lock_file(lock)
        if path.is_file() and digest_of(path, digest) != digest:
            path.unlink()
            print('%s in the archives has a different digest: downloading it again' % path.name, file=sys.stderr,
                  flush=True)
        if mirrors and not path.is_file():
            any(mirrored(address, path, digest, fetch) for address in mirrors())
        kept = size_of(part) > 0
        while not path.is_file():
            had = size_of(part)
            print('downloading %s from byte %d' % (path.name, had), file=sys.stderr, flush=True)
            if not downloaded(url, part, had, fetch['timeout']):
                now = size_of(part)
                if now == had:
                    die('%s stops at %d bytes: run fetch again' % (path.name, now))
                continue
            found = digest_of(part, digest)
            if found != digest:
                part.unlink()
                if kept:
                    kept = False
                    continue
                die('%s is not what the maker publishes: its digest is %s' % (path.name, found))
            part.replace(path)
    return path


def size_of(path):
    return path.stat().st_size if path.is_file() else 0


def mirrors_of(zig, fetch, file):
    kept = archive_folder(fetch) / MIRRORS
    if not kept.is_file() or time.time() - kept.stat().st_mtime > fetch['mirrors_age']:
        kept.parent.mkdir(parents=True, exist_ok=True)
        part = kept.with_name('%s.%d.part' % (kept.name, os.getpid()))
        try:
            if mirror_gives(zig['mirrors'], part, 0, fetch) and mirror_lines(part):
                part.replace(kept)
            part.unlink(missing_ok=True)
        except OSError as error:
            print('the list of the mirrors stays as it is: %s' % error, file=sys.stderr, flush=True)
    lines = mirror_lines(kept)
    return ['%s/%s?source=%s' % (line, file, zig['source']) for line in random.sample(lines, len(lines))]


def mirror_lines(path):
    try:
        lines = path.read_text(encoding='utf-8', errors='replace').split()
    except OSError:
        return []
    return [line for line in lines if line.startswith('https://') and line.isascii()]


def mirrored(url, path, digest, fetch):
    part = path.with_name(path.name + '.part')
    had = size_of(part)
    print('downloading %s from byte %d' % (url, had), file=sys.stderr, flush=True)
    if not mirror_gives(url, part, had, fetch):
        print('the mirror does not give %s' % path.name, file=sys.stderr, flush=True)
        return False
    if digest_of(part, digest) == digest:
        part.replace(path)
        return True
    part.unlink()
    print('the mirror gives %s with a different sha256' % path.name, file=sys.stderr, flush=True)
    return had > 0 and mirrored(url, path, digest, fetch)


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
        with urllib.request.urlopen(asked, timeout=timeout) as got, open(part,
                                                                         'ab' if got.getcode() == 206 else 'wb') as f:
            return copied(got, f, timeout, rate, most)
    except urllib.error.HTTPError as error:
        if error.code != 416 or not had:
            raise
        return True
    except (OSError, http.client.HTTPException):
        return False


def copied(got, out, grace, rate, most):
    start, size = time.monotonic(), 0
    while block := got.read1(1 << 16):
        out.write(block)
        size, spent = size + len(block), time.monotonic() - start
        if getattr(got, 'length', None) == 0:
            return True
        if (most and size > most) or (spent > grace and size < rate * spent):
            return False
    return not getattr(got, 'length', 0)


def lock_file(lock):
    if os.name != 'nt':
        return fcntl.flock(lock, fcntl.LOCK_EX)
    lock.seek(0)
    while True:
        try:
            return msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        except OSError:
            pass
