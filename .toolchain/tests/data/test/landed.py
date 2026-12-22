# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import sys
import time
from pathlib import Path

OLD = len('old\n')
BIG = 8 * 1024 * 1024


def size(path):
    # A listing opens no file. An open file that does not share the delete would stop the rename of a put on Windows.
    # Only a missing entry gives None. Another error of the listing is transient, so the listing runs again.
    end = time.monotonic() + 10
    while True:
        try:
            with os.scandir(path.parent) as entries:
                return next((entry.stat().st_size for entry in entries if entry.name == path.name), None)
        except FileNotFoundError:
            return None
        except OSError:
            if time.monotonic() > end:
                raise


def waited(test, end):
    while not test() and time.monotonic() < end:
        pass
    return test()


def main():
    case, targets = sys.argv[1], [Path(name) for name in sys.argv[2:]]
    Path(case, 'big.bin').write_bytes(b'x' * BIG)
    spares = [Path('%s.put%d' % (case, number)) for number in range(len(targets))]
    print('ready', flush=True)
    end = time.monotonic() + 60
    if not waited(lambda: any(size(path) != OLD for path in targets), end):
        sys.exit('landed.py: no file of the put changed in 60 seconds')
    copies = [size(spare) for spare in spares]
    now = [size(path) for path in targets]
    whole = all(now[at] != OLD or copies[at] == BIG for at in range(len(targets)))
    print('when a file of the put lands, each other file is new or has its whole copy: %s' % ('yes' if whole else 'no'),
          flush=True)
    if not waited(lambda: size(targets[0]) != OLD, end):
        sys.exit('landed.py: the first file did not change in 60 seconds')
    new = sum(size(path) != OLD for path in targets[1:])
    print('the first file is new, and so are %d of %d other files' % (new, len(targets) - 1), flush=True)


if __name__ == '__main__':
    main()
