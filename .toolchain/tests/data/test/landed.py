# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import sys
import time
from pathlib import Path

OLD = len('old\n')
BIG = 8 * 1024 * 1024
WAIT = 60


def size(path, end):
    # A listing opens no file. An open file that does not share the delete would stop the rename of a put on Windows.
    # Only a missing entry gives None. Another error of the listing is transient, so the listing runs again,
    # for up to 10 seconds and never past the end of the wait.
    start = time.monotonic()
    while True:
        try:
            with os.scandir(path.parent) as entries:
                return next((entry.stat().st_size for entry in entries if entry.name == path.name), None)
        except FileNotFoundError:
            return None
        except OSError as error:
            now = time.monotonic()
            if now > end:
                sys.exit('landed.py: the wait of %d seconds ended while the listing of %s failed: %s'
                         % (WAIT, path.parent, error))
            if now > start + 10:
                sys.exit('landed.py: the listing of %s fails for %.1f seconds: %s' % (path.parent, now - start, error))


def waited(test, end):
    while not test() and time.monotonic() < end:
        pass
    return test()


def main():
    case, targets = sys.argv[1], [Path(name) for name in sys.argv[2:]]
    Path(case, 'big.bin').write_bytes(b'x' * BIG)
    spares = [Path('%s.put%d' % (case, number)) for number in range(len(targets))]
    print('ready', flush=True)
    end = time.monotonic() + WAIT
    if not waited(lambda: any(size(path, end) != OLD for path in targets), end):
        sys.exit('landed.py: no file of the put changed in %d seconds' % WAIT)
    copies = [size(spare, end) for spare in spares]
    now = [size(path, end) for path in targets]
    whole = all(now[at] != OLD or copies[at] == BIG for at in range(len(targets)))
    print('when a file of the put lands, each other file is new or has its whole copy: %s' % ('yes' if whole else 'no'),
          flush=True)
    if not waited(lambda: size(targets[0], end) != OLD, end):
        sys.exit('landed.py: the first file did not change in %d seconds' % WAIT)
    new = sum(size(path, end) != OLD for path in targets[1:])
    print('the first file is new, and so are %d of %d other files' % (new, len(targets) - 1), flush=True)


if __name__ == '__main__':
    main()
