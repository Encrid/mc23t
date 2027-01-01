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
whole_list       A list that differs from the form in anything stays as it is.
HEAD           What a list says of a file, before its path.
TOPS           The folder of the path, by the flags of the file: the project,
               or the library of zig. Each other value is no plain file there.
TICK           A file can change again at the same time of the system clock.
               So zig trusts no time that is not over. Such a list stays too.
seen           It reads the number and the time of a file, and then its bytes.
               So a file that changes after that has another time, and zig sees
               it. A number that has no place in a list changes nothing.
seen_once      All lists with the same file get what 1 look at it gave. With a
               new time and an old digest, zig would take an old object.
renewed        A build that uses the list holds its lock. The list then stays
               as it is, and that build decides.
zig_digest     SipHash-1-3 with 128 bits, and the key of Cache.zig.
"""
import os
import stat
import struct
import time
from pathlib import Path

from core.folders import build_names, store_folder
from core.machine import SYSTEM
from core.own_writes import need_at, opened_own, put_data

FORM = '0.17.1'
HEAD, STAT, STAT_AT = struct.Struct('<QQq16sB'), struct.Struct('<Qq'), 8
TOPS = {0: 'project', 4: 'library'}
TICK, MASK = 10 ** 8, (1 << 64) - 1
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
    while 0 <= (end := data.find(b'\0', at + HEAD.size)) < len(data) - 2:
        at = end + 8 - end % 8
    return 0 < end == len(data) - 2 and not data[-1]


def seen(path):
    try:
        found = os.stat(path)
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
            return 0
        try:
            found = new_stat(opened.read(), tops, known)
            if found:
                need_at(opened, STAT_AT)
                put_data(opened, found)
                opened.flush()
        finally:
            SYSTEM.give_lock(opened.fileno())
    return 1 if found else 0


def lists_renewed(root, zig, version):
    if version != FORM:
        return 0
    tops, known = {'project': str(root), 'library': str(Path(zig).parent / 'lib')}, {}
    caches = [cache / 'h' for cache in (store_folder() / 'zig-cache', Path(root) / build_names()['cache'])]
    return sum(renewed(path, tops, known) for cache in caches if cache.is_dir()
               for path in sorted(cache.iterdir(), key=Path.as_posix))
