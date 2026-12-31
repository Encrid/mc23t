# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""reached_places gives the counters of a shader their buffer, and writes which
branches it reached into the file that test --branches reads.

PLACES     The writer of the counted copy puts this file beside that one. It
           has the place of each branch, and the files that the run measures.
keep_counts
           Each pass writes at once. So a later pass that never ends takes
           nothing away.
own_file   slangc names a file of the counted copy or of the project. The place
           has the name of the file in the project.
"""
import ctypes
import json
import os
import struct
from pathlib import Path

from building.slang.shader_counters import counters_in, own_file
from core.own_writes import need_at, opened_own, put_data, when_free
from testing.slang.row_answers import Refused

VARIABLE, PLACES, SIZE = 'C23_BRANCHES', 'shader_places.json', 4


class Reached:
    def __init__(self, driver):
        self.driver, self.buffers = driver, {}
        self.hits = os.environ.get(VARIABLE)
        self.table = json.loads(Path(self.hits).with_name(PLACES).read_text(encoding='utf-8')) if self.hits else None

    def buffer_of(self, shader):
        if shader.path not in self.buffers:
            counters = counters_in(shader.code)
            if counters is None:
                raise Refused('%s counts its branches and does not tell where they are' % shader.path)
            size, owned = SIZE * max(1, len(counters)), self.driver.owned
            self.driver.owned = []
            self.buffers[shader.path] = (*self.driver.buffer(bytes(size)), size, self.places_of(counters))
            self.driver.owned = owned
        return self.buffers[shader.path][0], self.buffers[shader.path][2]

    def places_of(self, counters):
        found = {}
        for one in counters if self.table else ():
            file = own_file(one.file, self.table['tops'])
            if file not in self.table['files']:
                continue
            key = '%s:%d:%d:%s' % (file, one.line, one.column, one.side)
            if key not in self.table['places']:
                raise Refused('the branch %s has no place in the results' % key)
            if self.table['places'][key] is not None:
                found[one.number] = self.table['places'][key]
        return found

    def keep_counts(self):
        for _, place, size, places in self.buffers.values() if self.table else ():
            counts = struct.unpack('<%dI' % (size // SIZE), ctypes.string_at(place, size))
            with when_free(lambda: opened_own(self.hits, 'r+b', buffering=0)) as hits:
                for number, at in places.items():
                    if counts[number]:
                        need_at(hits, at)
                        put_data(hits, b'\1')
