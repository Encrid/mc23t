# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""same_sources tells the cache of zig that a source is still the same file.

zig has a list for each object in its cache. It names the files that made it,
with the size, the number, the time and the digest of each one. A new unpack or
a new checkout gives each file a new number and a new time. zig 0.17.1 then
compiles the source again, also if it has the same bytes. The cause is
checkInputPath in Cache.zig: it compares the new digest with an empty field.
For the C runtime of Windows that takes minutes, and no cache of CI can keep
the number of a file.

FORM           The only zig whose lists this module knows. Its next version
               compares right, and has other flags. So this module goes away
               with the next pin of zig. With another pin it changes nothing.
lists_renewed  Only the bytes decide. If they have the digest of the list, the
               list gets the number and the time of the file. If not, nothing
               changes, and zig compiles. Only a fetch that unpacked zig calls
               it. In each other run, the files of zig still have their number.
new_stat       The source is the first file of a list. For each other one, zig
               compares the digests right.
whole_list     A list that differs from the form in anything stays as it is.
HEAD           What a list says of a file, before its path. A zero byte ends
               the path, and the next file begins right after it. 1 more zero
               byte ends the list.
TOPS           The folder of the path, by the flags of the file: the project,
               or the library of zig. Each other value is no plain file there.
TICK           A file can change again at the same time of the clock of its
               disk. So zig trusts no time that is not over. Such a list stays
               too. The clock of FAT has steps of 2 seconds. Those of NTFS and
               ext4 are far smaller.
old_enough     An unpack of a zip gives each file the time of now. So a source
               of zig can be newer than TICK, and its list would stay. All
               these files are older than the first look. So all waits together
               take about TICK at most. A time after now is wrong, and nobody
               waits for it.
seen           It reads the number and the time of a file, and then its bytes.
               So a file that changes after that has another time, and zig sees
               it. A number that has no place in a list changes nothing.
seen_once      All lists with the same file get what 1 look at it gave. With a
               new time and an old digest, zig would take an old object.
renewed        True: the list has the new number and time. False: it needs
               none. None: it stays, since a build that uses it holds its lock.
renewed_or_left
               None also if nobody can open the list, or if it is outside of
               our folders. A cache can be a link to a folder of somebody else.
               This only saves time, so it ends no fetch.
lists_in       A folder that nobody can read counts as 1 list that stays.
zig_digest     SipHash-1-3 with 128 bits, and the key of Cache.zig.
"""
import os
import stat
import struct
import time
from pathlib import Path

from core.folders import build_names, store_folder
from core.machine import SYSTEM
from core.own_writes import is_own, need_at, opened_own, put_data

FORM = '0.17.1'
HEAD, STAT, STAT_AT = struct.Struct('<QQq16sB'), struct.Struct('<Qq'), 8
TOPS = {0: 'project', 4: 'library'}
TICK, MASK = 21 * 10 ** 8, (1 << 64) - 1
KEY = struct.unpack('<QQ', bytes.fromhex('02e9fafee0958155f55a15cb4af40009'))
START = 0x736f6d6570736575, 0x646f72616e646f6d ^ 0xee, 0x6c7967656e657261, 0x7465646279746573


def turned(value, bits):
    return (value << bits | value >> 64 - bits) & MASK


def mixed(a, b, c, d):
    a, c = a + b & MASK, c + d & MASK
    b, d = turned(b, 13) ^ a, turned(d, 16) ^ c
    a, c = turned(a, 32) + d & MASK, c + b & MASK
    return a, turned(b, 17) ^ c, turned(c, 32), turned(d, 21) ^ a


def zig_digest(data):
    a, b, c, d = (start ^ key for start, key in zip(START, KEY * 2))
    padded = data + bytes(7 - len(data) % 8) + bytes([len(data) & 255])
    for word, in struct.iter_unpack('<Q', padded):
        a, b, c, d = mixed(a, b, c, d ^ word)
        a ^= word
    halves = []
    for before, after in ((0, 0xee), (0xdd, 0)):
        b, c = b ^ before, c ^ after
        for _ in range(3):
            a, b, c, d = mixed(a, b, c, d)
        halves.append(a ^ b ^ c ^ d)
    return struct.pack('<QQ', *halves)


def whole_list(data):
    at = 0
    while at + HEAD.size < len(data):
        end = data.find(b'\0', at + HEAD.size)
        if end < 0:
            return False
        at = end + 1
    return 0 < at == len(data) - 1 and not data[at]


def old_enough(path):
    left = os.stat(path).st_mtime_ns + TICK - time.time_ns()
    if 0 <= left <= TICK:
        time.sleep(left / 10 ** 9 + 0.05)
    return os.stat(path)


def seen(path):
    try:
        found = old_enough(path)
        over = 0 < found.st_mtime_ns < time.time_ns() - TICK
        if not (over and stat.S_ISREG(found.st_mode) and found.st_ino <= MASK):
            return None
        data = Path(path).read_bytes()
    except (OSError, ValueError):
        return None
    return STAT.pack(found.st_ino, found.st_mtime_ns), (len(data), zig_digest(data))


def seen_once(path, known):
    if path not in known:
        known[path] = seen(path)
    return known[path]


def new_stat(data, tops, known):
    if not whole_list(data):
        return None
    size, _, _, digest, flags = HEAD.unpack_from(data)
    if flags not in TOPS:
        return None
    name = data[HEAD.size:data.index(b'\0', HEAD.size)].decode('utf-8', 'surrogateescape')
    there = seen_once(os.path.join(tops[TOPS[flags]], name), known)
    same = there and there[1] == (size, digest) and there[0] != data[STAT_AT:STAT_AT + STAT.size]
    return there[0] if same else None


def renewed(path, tops, known):
    with opened_own(path, 'r+b') as opened:
        if not SYSTEM.take_lock(opened.fileno()):
            return None
        try:
            found = new_stat(opened.read(), tops, known)
            if found:
                need_at(opened, STAT_AT)
                put_data(opened, found)
                opened.flush()
        finally:
            SYSTEM.give_lock(opened.fileno())
    return bool(found)


def renewed_or_left(path, tops, known):
    try:
        return renewed(path, tops, known) if is_own(path) else None
    except OSError:
        return None


def lists_in(folder):
    try:
        return sorted(folder.iterdir(), key=Path.as_posix) if os.path.lexists(folder) else []
    except OSError:
        return [folder]


def lists_renewed(root, zig, version):
    if version != FORM:
        return 0, 0
    tops, known = {'project': str(root), 'library': str(Path(zig).parent / 'lib')}, {}
    caches = store_folder() / 'zig-cache', Path(root) / build_names()['cache']
    ends = [renewed_or_left(path, tops, known) for cache in caches for path in lists_in(cache / 'h')]
    return ends.count(True), ends.count(None)
