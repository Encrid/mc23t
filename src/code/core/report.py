# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""report holds what each tool says: its faults, its stops, and the keys that it
takes from a settings file.

It sets the output of each tool to UTF-8, so a tool that reads the output of
another one reads each character on each system.

KEYS    The keys of each table of the cases and of the build. A key with a
        wrong name stops the run, since a key that nobody reads tests nothing.
Phases  Writes the time of each part of a pass. C23_PHASES_CUT leaves out 1
        part, and only a case of the tools can set it.
die     Ends the tool, with its name before the reason.
"""
import os
import sys
import time
from pathlib import Path

KEYS = {'step': {'run', 'cwd', 'section', 'text', 'contains', 'copy', 'rename'},
        'case': {'name', 'run', 'stdin', 'script', 'helper', 'files', 'folders', 'fail', 'fail_parts', 'hold',
                 'claims', 'false', 'alone', 'apart',
                 'ignore', 'rows', 'sweep', 'process', 'systems', 'needs', 'seeds', 'kind', 'catches'},
        'row': {'name', 'in', 'claims', 'false', 'refused', 'kind', 'catches'},
        'claim of a row': {'line', 'near', 'has', 'lacks', 'matches', 'matches_not', 'order', 'output', 'refused',
                           'inputs'},
        'near claim': {'line', 'absolute', 'relative'},
        'false': {'run', 'stdin', 'script', 'helper', 'files', 'folders', 'fail', 'fail_parts', 'hold',
                  'ignore', 'refused', 'crash'},
        'helper': {'run', 'wait', 'stdin', 'claims'},
        'claim of a helper': {'status', 'status_not', 'line', 'near', 'has', 'lacks', 'matches', 'matches_not',
                              'order', 'output', 'files', 'refused'},
        'script': {'wait', 'put', 'remove', 'type', 'close', 'signal', 'pause'},
        'claims': {'status', 'status_not', 'line', 'near', 'has', 'lacks', 'matches', 'matches_not', 'order',
                   'output', 'files', 'refused', 'inputs'},
        'source': {'name', 'url', 'sha256', 'into', 'top', 'patches'},
        'part': {'name', 'folder', 'uses', 'third_party', 'package'},
        'artifact': {'name', 'kind', 'part', 'target', 'test', 'demand', 'sources', 'link', 'archives', 'include',
                     'inputs', 'flags', 'defines', 'manifest', 'folder', 'beside', 'path', 'variants', 'unstamped'},
        'form of a kind': {'output', 'each', 'steps', 'flags', 'probed', 'tested', 'always'},
        'kind of a resource': {'takes', 'gives'}}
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
    if 'env' in unknown:
        die('%s: a %s sets the environment with env: give the value as an argument, so that the case shows it'
            % (where, what))
    if unknown:
        die('%s: a %s has no key %s' % (where, what, ' '.join(unknown)))
    return table


def report(faults, count, items='files', absent=None):
    if not count and not faults and absent:
        return print('nothing to read: %s' % absent)
    if not count and not faults:
        faults = ['no %s to read, so this check proves nothing' % items]
    for fault in faults:
        print(fault)
    if faults:
        print('faults: %d' % len(faults))
        sys.exit(1)
    print('no fault in %d %s' % (count, items))
