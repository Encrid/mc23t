# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""held_uses takes what the code of a case uses, for as long as the case runs.

runs_at_once
        The copies of a case that can meet, so not more than the slots allow.
USES    A case can run a command of the tools. If a case of that command needs
        what the outer one holds, its wait never ends. So this variable tells
        the command what the outer case holds, and it takes none of it again.
given_uses
        Only the locks of the same folders count. The outer case holds a use
        for 1 program, so 2 cases of the command never run at once.
need_given
        A run that holds 1 use and waits for another can meet a run that does
        the opposite. So a command in such a case takes no other use.
BY      The line with the name of the outer case.
"""
import contextlib
import os
from pathlib import Path

from core import locks
from core.folders import lock_folder, machine_folder
from core.report import die

USES, GIVEN_USES = 'C23_USES', 'the uses that a command in the case need not take'
ALL, BY = 'all', 'by'


def runs_at_once(names, slots, case, copies):
    return 1 if 'slots' in case else min([copies, *(slots.get(name, 1) for name in names)])


def use_places(names, slots):
    return {name: str(machine_folder() / ('use.' + name) if name in slots else lock_folder() / name) for name in names}


def given_uses():
    rows = [line.partition(' ') for line in os.environ.get(USES, '').split('\n') if line]
    return {path: amount == ALL for amount, _, path in rows if Path(path).parent in (lock_folder(), machine_folder())}


def outer_case():
    return [line.partition(' ')[2] for line in os.environ[USES].split('\n') if line.startswith(BY + ' ')][-1]


def need_given(where, places, given, whole):
    lost = sorted(name for name, path in places.items() if path not in given)
    if lost:
        die('%s uses %s, and it runs in the case %s, which holds other uses. 2 such runs can wait for each other. In '
            'the project of the outer case, name a file of its group in [test.uses] %s' % (
                where, ' '.join(lost), outer_case(), ' '.join(lost)))
    part = sorted(name for name, path in places.items() if whole and not given[path])
    if part:
        die('%s takes each slot of %s, and it runs in the case %s, which holds 1. Write slots = "all" there too' % (
            where, ' '.join(part), outer_case()))


@contextlib.contextmanager
def held_uses(names, slots, group, case, copies):
    places, given, whole = use_places(names, slots), given_uses(), 'slots' in case
    if places and given:
        need_given('%s: the case %s' % (group, case['name']), places, given, whole)
        with contextlib.ExitStack() as held:
            for name in sorted(names):
                held.enter_context(locks.run_lock(places[name]))
            yield 1, os.environ[USES]
        return
    count = runs_at_once(names, slots, case, copies)
    told = ['%s %s: %s' % (BY, group, case['name'])]
    told += ['%s %s' % (ALL if whole or name not in slots else 'one', places[name]) for name in names]
    with locks.uses_locked([name for name in names if name not in slots], group), \
            locks.counted_uses({name: slots[name] for name in names if name in slots}, group,
                               None if 'slots' in case else count):
        yield count, '\n'.join([*filter(None, [os.environ.get(USES)]), *told]) if names else os.environ.get(USES)
