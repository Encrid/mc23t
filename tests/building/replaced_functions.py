# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""replaced_functions: the functions that we put in place of those of the
compiler give the same result for each input.

On x86_64 Windows, each shared library has our functions of memory. The rule
builds a library that calls them, and loads it into Python, which knows the
right result. It takes each short length with each near overlap, since our code
has a part of its own for each of them. The long ones are drawn. The whole
buffer is compared, so a write beside the part counts too.

Our guard of the stack also stands in place of one: guarded_memory.

compared  Runs in a process of its own, since a fault can end it or never come
          back.
called    Windows can tell Python that a function has used all of its stack. The
          rule then says in its own words that the call did not end.
"""
import ctypes
import subprocess
import sys
from pathlib import Path

from projects.claims import claim
from projects.draw import Draw
from projects.small_projects import Project
from projects.toml_text import toml_text

DIFFERENT, STOPPED = 'gives another result', 'the calls did not come to their end'
MOVE, FILL = 'building/runtime/windows_x86_64_move.c', 'building/runtime/windows_x86_64_fill.c'
CLAIMS = (*(name + ' ' + DIFFERENT for name in (
    'copy', 'move', 'move over itself', 'fill', 'order', 'length')), STOPPED)
FAULTS = {
    'a copy of 9 to 15 bytes loses its end': (
        MOVE, '_mm_storeu_si64(to + len - 8, tail);', '_mm_storeu_si64(to + 8, tail);', 'move ' + DIFFERENT),
    'a copy writes before it has read all': (
        MOVE, '    __m128i tail = _mm_loadu_si64(from + len - 8);\n\n    _mm_storeu_si64(to, head);\n',
        '    _mm_storeu_si64(to, head);\n    __m128i tail = _mm_loadu_si64(from + len - 8);\n\n',
        'move over itself ' + DIFFERENT),
    'a fill of 3 bytes loses 1': (FILL, '        to[len / 2] = to[0];\n', '', 'fill ' + DIFFERENT),
    'a long copy calls itself': (MOVE, 'return (move_memory(to, from, len));', 'return (memcpy(to, from, len));',
                                STOPPED)}
SOURCE = '''#include <stddef.h>
#include <string.h>

#ifdef _WIN32
#define SHARED [[gnu::dllexport]]
#else
#define SHARED [[gnu::visibility("default")]]
#endif

SHARED void *copy(void *to, const void *from, size_t len);
SHARED void *move(void *to, const void *from, size_t len);
SHARED void *fill(void *to, int word, size_t len);
SHARED int order(const void *one, const void *other, size_t len);
SHARED size_t length(const char *text);

void *copy(void *to, const void *from, size_t len)
{
    return (memcpy(to, from, len));
}

void *move(void *to, const void *from, size_t len)
{
    return (memmove(to, from, len));
}

void *fill(void *to, int word, size_t len)
{
    return (memset(to, word, len));
}

int order(const void *one, const void *other, size_t len)
{
    return (memcmp(one, other, len));
}

size_t length(const char *text)
{
    return (strlen(text));
}
'''
ROOM, SHORT = 1 << 13, 140
NEAR = (-65, -64, -33, -17, -16, -15, -9, -8, -7, -5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 33, 64, 65)


class Library:
    def __init__(self, path, draw):
        self.calls, self.draw = ctypes.CDLL(path), draw
        for name in ('copy', 'move', 'fill'):
            getattr(self.calls, name).restype = ctypes.c_void_p
        self.calls.length.restype = ctypes.c_size_t
        self.first = bytes(draw.below(256) for _ in range(ROOM))
        self.room = ctypes.create_string_buffer(self.first, ROOM)
        self.start = ctypes.addressof(self.room)

    def place(self, at):
        return ctypes.c_void_p(self.start + at)

    def called(self, name, *given):
        try:
            return getattr(self.calls, name)(*given)
        except OSError as error:
            sys.exit('%s: %s: %s' % (STOPPED, name, error))

    def copied(self, name, to, at, count):
        wanted = bytearray(self.first)
        wanted[to:to + count] = self.first[at:at + count]
        got = self.called(name, self.place(to), self.place(at), ctypes.c_size_t(count))
        over = ' over itself' if abs(at - to) < count and at != to else ''
        self.judged(name + over, '%d bytes from %d to %d' % (count, at, to), got, to, wanted)

    def filled(self, to, word, count):
        wanted = bytearray(self.first)
        wanted[to:to + count] = bytes([word & 255]) * count
        got = self.called('fill', self.place(to), ctypes.c_int(word), ctypes.c_size_t(count))
        self.judged('fill', '%d bytes at %d with %d' % (count, to, word), got, to, wanted)

    def judged(self, name, what, got, to, wanted):
        if got != self.start + to or self.room.raw != wanted:
            sys.exit('%s %s: %s' % (name, DIFFERENT, what))
        self.room.raw = self.first

    def ordered(self, count):
        one, other = bytearray(self.first[:count]), bytearray(self.first[:count])
        for _ in range(self.draw.below(3) if count else 0):
            other[self.draw.below(count)] = self.draw.below(256)
        got = self.called('order', bytes(one), bytes(other), ctypes.c_size_t(count))
        if (got > 0) - (got < 0) != (one > other) - (one < other):
            sys.exit('order %s: %d bytes' % (DIFFERENT, count))

    def measured(self, count):
        text = bytes(1 + self.draw.below(255) for _ in range(count))
        if self.called('length', text + b'\0' + self.first[:9]) != count:
            sys.exit('length %s: %d bytes' % (DIFFERENT, count))


def compared(path, seed):
    draw = Draw(seed, 'compared')
    library = Library(path, draw)
    middle = ROOM // 2
    lengths = [*range(SHORT), *(SHORT + draw.below(ROOM // 4) for _ in range(40))]
    for count in lengths:
        for shift in (300 + draw.below(100), *NEAR, draw.below(400) - 200):
            library.copied('move', middle + shift, middle, count)
        library.copied('copy', draw.below(ROOM // 8), middle + draw.below(64), count)
        for word in (0, 255, -1, draw.below(1 << 20)):
            library.filled(draw.below(ROOM // 2), word, count)
        library.ordered(count)
        library.measured(count)
    print('%d lengths' % len(lengths))


def holds(draw, world):
    name = draw.word()
    path = 'src/%s/%s.c' % (name, name)
    artifacts = toml_text({'artifact': [{'name': name, 'kind': 'library', 'sources': [path]}]})
    more = {path: SOURCE, 'tests/cases/main.toml': 'code = ["src/*/*"]\n',
            '.toolchain/config/artifacts.toml': artifacts}
    root = world.folder('project', Project(draw.word(), (), tuple(more.items())))
    world.need_good(root, 'build', *(['--debug'] if draw.happens() else []))
    built = next(path for path in (root / 'build').glob('*/scratch/%s.*' % name) if path.suffix in ('.dll', '.so'))
    try:
        done = subprocess.run([sys.executable, '-m', 'building.replaced_functions', str(built), str(draw.seed)],
                              cwd=Path(__file__).resolve().parents[1], capture_output=True,
                              encoding='utf-8', timeout=60)
    except subprocess.TimeoutExpired:
        done = None
    if done and 'Traceback (most recent call last):' in done.stderr:
        world.tools.need_stand(done.returncode, done.stderr)
    claim(done and (DIFFERENT in done.stderr or 'lengths' in done.stdout), '%s: %s' % (
        STOPPED, done.stderr[-2000:] if done else 'no end in 60 s'))
    claim(done.returncode == 0, done.stderr[-2000:])
    return done.stdout + name


if __name__ == '__main__':
    compared(*sys.argv[1:])
