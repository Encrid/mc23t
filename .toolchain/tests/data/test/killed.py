# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1]) / '.toolchain' / 'tools'))
import test


class Called:
    def __init__(self, calls):
        self.calls = calls

    def __getattr__(self, name):
        return lambda *given, **named: self.calls.append(name)


def main():
    case, mode = Path(sys.argv[2]), sys.argv[3]
    case.mkdir(parents=True, exist_ok=True)
    if mode == 'here':
        (case / 'gone.txt').write_text('here\n', encoding='utf-8')
    calls = []
    running = {'watch': Called(calls), 'proc': Called(calls)}
    values = {'root': case.as_posix(), 'case': case.as_posix()}
    try:
        test.scripted(running, [{'remove': ['gone.txt']}], {}, values)
        stopped = 'no stop'
    except SystemExit as error:
        stopped = str(error.code)
    print('calls before the stop: %s' % (', '.join(calls) or 'none'))
    print('stop: %s' % stopped)


if __name__ == '__main__':
    main()
