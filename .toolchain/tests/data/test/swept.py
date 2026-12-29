# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import toolset

test = toolset.Tools(sys.argv[1]).view('test')


def main():
    out, passed = Path(sys.argv[2]), sys.argv[3] == 'pass'
    values = {'build': str(out / 'build'), 'out': str(out / 'out'), 'root': str(out), 'system': 'none'}
    (out / 'out').mkdir(parents=True, exist_ok=True)
    written = {'branches': ([], [], {}), 'leaks': ([], [])}
    test.changed = lambda args, run, *given, **named: ({}, values, written[run], {}, [])
    test.test = lambda *given, **named: [] if passed else ['a case']
    test.branches.parts = lambda probes: (None, [])
    test.branches.report_branches = lambda *given: None
    test.leaks.report_leaks = lambda *given: None
    args = argparse.Namespace(broken=False, toolchain=False, copies=None, rounds=None, part=None, group=None,
                              branches=False, workers=1)
    for run in (test.measured, test.tallied):
        folder = Path(values['build']) / 'tmp' / 'seeds' / test.RUN
        folder.mkdir(parents=True, exist_ok=True)
        run(args)
        print('%s: the seeds of the run are %s' % (run.__name__, 'there' if folder.exists() else 'removed'))


if __name__ == '__main__':
    main()
