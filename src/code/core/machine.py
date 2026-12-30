# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""machine picks the code that calls the system of this machine.

No other file of the tools asks which system runs. A folder `systems` has 1
file for each system, and the files have the same functions.

SYSTEMS  The name that Python gives to a system, and the name of its file. The
         table of a target has the same name as its `system`. The runs_on of a
         target is slower: it costs 50 ms in each process.
SYSTEM   The calls that all tools use.
"""
import importlib
import os

SYSTEMS = {'nt': 'windows', 'posix': 'posix'}


def machine_file(folder):
    return importlib.import_module('%s.systems.%s' % (folder, SYSTEMS[os.name]))


SYSTEM = machine_file('core')
