# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""true_variants makes sure that a true variant passes before --break uses its
false ones. A case can fail for another reason, for example a library that is
not there. Then each false variant fails too, and looks like a proof.

is_alone  A table with 2 rows or more needs none of this, since true rows run
          beside the false ones.
stamp_of  The sizes and the times of the outputs and of each file of the
          project, since a case can place any of them. A true variant that
          passed counts until 1 of them changes. A run
          with --break builds more outputs, and those change nothing. The code
          of the tools judges a case, so it counts too.
variant_key
          The name of the case and the field STATED are no part of it. `test`
          adds this field to a case with seeds, and --break does not. A run
          with other seeds is another variant.
fails     Runs the true variant 1 time for all faults of the case.
"""
import contextlib
import hashlib
import json
import os
import threading
from pathlib import Path

from core.file_classes import files_listed
from core.files import read_whole, write_whole
from core.own_code import code_mark
from testing.case_seeds import STATED
from testing.cases import run_of

FILE, TOOLS = 'passed.json', 'the code of the tools'
WHY = 'proves no claim, since the true variant fails too: %s'


def is_alone(case):
    return len(case.get('rows', [])) < 2


def stamp_of(values, outputs):
    root = Path(values['root'])
    paths = [Path(path) for path in outputs.values()]
    paths += [root / path for path in files_listed(root)]
    found = {TOOLS: code_mark('testing')}
    for path in paths:
        with contextlib.suppress(OSError):
            held = os.stat(path)
            found[path.as_posix()] = [held.st_size, held.st_mtime_ns]
    return found


def is_same(old, new, out):
    return all(old.get(path) == new.get(path) for path in {*old, *new}
               if path in old and path in new or not path.startswith(out + '/'))


def variant_key(group, case):
    kept = {key: value for key, value in run_of(case, False).items() if key not in ('name', STATED)}
    if 'rows' in kept:
        kept['rows'] = [{key: value for key, value in row.items() if key != 'name'} for row in kept['rows']]
    return hashlib.sha256(json.dumps([group, kept], sort_keys=True).encode()).hexdigest()


class TrueVariants:
    def __init__(self, values, outputs):
        self.path, self.stamp, self.gate = Path(values['out']) / FILE, stamp_of(values, outputs), threading.Lock()
        self.passed, self.failed, self.runs = set(), {}, {}
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError, AttributeError):
            held = json.loads(read_whole(self.path))
            if is_same(held['stamp'], self.stamp, Path(values['out']).as_posix()):
                self.passed, self.stamp = set(held['passed']), {**held['stamp'], **self.stamp}

    def keep_end(self, group, case, passed):
        with self.gate:
            if passed:
                self.passed.add(variant_key(group, case))
            else:
                self.passed.discard(variant_key(group, case))

    def fails(self, group, case, run):
        key = variant_key(group, case)
        with self.gate:
            mine = self.runs.setdefault(key, threading.Lock())
        with mine:
            if key not in self.passed and key not in self.failed:
                named, ends = run()
                bad = next((how for _, ok, how in named if not ok), None)
                self.keep_end(group, case, bad is None)
                if bad is not None:
                    self.failed[key] = WHY % bad, ends
        return self.failed.get(key)

    def keep_passed(self):
        write_whole(self.path, json.dumps({'stamp': self.stamp, 'passed': sorted(self.passed)}, indent=1))
