# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""stopper runs a tool, and stops it like a loss of power: in the middle of a
write. The file is then there, and it is empty.

    python stopper.py <list> <kind> <tool> <words>

list     Gets the kind of each file that the tool opens for a write.
kind     The stop is at the first file of this kind. With "none", the tool runs
         to its end.
         With "removes", it also runs to its end, and the list has each file
         that it removes. A stop comes before such a file goes.
         Python writes a compiled file only 1 time, so that is no kind.
kind_of  The name with no part that a run draws or computes, so that 2 runs
         give 1 kind to the same file. A file that a run writes again has the
         number of the write behind its name, so a stop can come at each one.
"""
import os
import re
import runpy
import sys

WRITES = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
STOPPED = 86
DRAWN = re.compile(r'tmp[a-z0-9_]{8}|[0-9a-f]{8,}|\d+')


def kind_of(path):
    folder, _, name = path.replace(os.sep, '/').rpartition('/')
    return DRAWN.sub('*', folder.rpartition('/')[2] + '/' + name)


def main():
    record, stop, seen = open(sys.argv[1], 'w', encoding='utf-8'), sys.argv[2], []
    turns = {}

    def stopped_at(kind):
        print(kind, file=record, flush=True)
        return kind == stop

    def heard(event, given):
        if event == 'os.remove' and stop.startswith('removes') and stopped_at(
                'removes ' + kind_of(os.fsdecode(given[0]))):
            os._exit(STOPPED)
        if event != 'open' or not isinstance(given[0], (str, bytes, os.PathLike)) or not (given[2] or 0) & WRITES:
            return
        path = os.fsdecode(given[0])
        if seen or path.endswith('.lock') or '.pyc' in path or path == os.devnull:
            return
        turns[path] = turns.get(path, 0) + 1
        kind = kind_of(path) + (' %d' % turns[path] if turns[path] > 1 else '')
        if stopped_at(kind):
            seen.append(path)
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o666))
            os._exit(STOPPED)

    sys.addaudithook(heard)
    sys.argv = sys.argv[3:]
    sys.path.insert(0, os.path.dirname(sys.argv[0]))
    if runpy.run_path(sys.argv[0], run_name='__main__')['__name__'] != '__main__':
        sys.exit('the tool ran under another name')


if __name__ == '__main__':
    main()
