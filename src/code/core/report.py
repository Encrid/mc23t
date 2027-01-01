# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""report holds what each tool says: its faults, its stops and its times.

It sets the output of each tool to UTF-8, so a tool that reads the output of
another one reads each character on each system.

Phases  Writes the time of each part of a pass. MTC_PHASES_CUT leaves out 1
        part, and only a case of the tools can set it.
die     Ends the tool, with its name before the reason.
need_nothing
        A tool calls some functions through a name that can mean each of them.
        If such a function gives a value, it can be a fault that nobody sees.
said_at_once
        For a tool that ends in this moment. Nothing waits in a buffer.
"""
import os
import sys
import time
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')


class Phases:
    def __init__(self, label):
        self.label, self.at, self.cut = label, time.monotonic(), os.environ.get('MTC_PHASES_CUT')
        if self.cut is not None and os.environ.get('MTC_TEST') != '1':
            die('MTC_PHASES_CUT is set, and only a case of test.py can set it')

    def phase_done(self, name):
        now = time.monotonic()
        if name != self.cut:
            print('the %s pass: %s took %.1f s' % (self.label, name, now - self.at), flush=True)
        self.at = now


def die(why):
    sys.exit('%s: %s' % (Path(sys.argv[0]).name, why))


def need_nothing(given, what):
    if given is not None:
        die('%s gives a value that nobody reads: %s' % (what, ascii(given)[:200]))


def said_at_once(text):
    left = text.encode('ascii', 'replace')
    while left:
        left = left[os.write(2, left):]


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
