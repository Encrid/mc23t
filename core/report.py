# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import sys
import time
from pathlib import Path

KEYS = {'step': {'run', 'cwd', 'section', 'text', 'contains', 'copy', 'rename'},
        'case': {'name', 'run', 'env', 'stdin', 'script', 'helper', 'files', 'folders', 'fail', 'fail_parts', 'hold',
                 'claims', 'false', 'alone', 'apart',
                 'ignore', 'rows', 'sweep', 'process', 'systems', 'needs', 'seeds', 'kind', 'catches'},
        'row': {'name', 'in', 'claims', 'false', 'refused', 'kind', 'catches'},
        'claim of a row': {'line', 'has', 'lacks', 'matches', 'matches_not', 'order', 'output', 'refused', 'inputs'},
        'false': {'run', 'env', 'stdin', 'script', 'helper', 'files', 'folders', 'fail', 'fail_parts', 'hold',
                  'ignore', 'refused', 'crash'},
        'helper': {'run', 'wait', 'stdin', 'claims'},
        'claim of a helper': {'status', 'status_not', 'line', 'has', 'lacks', 'matches', 'matches_not', 'order',
                              'output', 'files', 'refused'},
        'script': {'wait', 'put', 'remove', 'type', 'close', 'signal', 'pause'},
        'claims': {'status', 'status_not', 'line', 'has', 'lacks', 'matches', 'matches_not', 'order', 'output',
                   'files', 'refused', 'inputs'},
        'source': {'name', 'url', 'sha256', 'into', 'top', 'patches'},
        'part': {'name', 'folder', 'uses', 'third_party', 'package'},
        'kind': {'takes', 'gives'}}
ORIGIN = {}
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')


class Phases:
    def __init__(self, label):
        self.label, self.at, self.cut = label, time.monotonic(), os.environ.get('C23_PHASES_CUT')
        if self.cut is not None and os.environ.get('C23_TEST') != '1':
            die('C23_PHASES_CUT is set, and only a case of test.py can set it')

    def done(self, name):
        now = time.monotonic()
        if name != self.cut:
            print('the %s pass: %s took %.1f s' % (self.label, name, now - self.at), flush=True)
        self.at = now


def die(why):
    sys.exit('%s: %s' % (Path(sys.argv[0]).name, why))


def known(table, what, where):
    unknown = sorted(set(table) - KEYS[what])
    if unknown:
        die('%s: a %s has no key %s' % (where, what, ' '.join(unknown)))
    return table


def report(faults, count, items='files'):
    for fault in faults:
        print(fault)
    if faults:
        print('faults: %d' % len(faults))
        sys.exit(1)
    print('no fault in %d %s' % (count, items))
