# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""resource_leaks tells what each case takes and does not give back.

It needs no tool of the system, so it runs on each target. It can count a
handle of a library as well as memory.

counted_kinds  Each language can have kinds of its own, beside memory. [leaks]
               adds those of the project.
lent_places    An object stays, and it went into a constructor at this place.
               No line shows if the outer object frees it, so a person has to
               look.
report_leaks   realloc with 0 bytes is a fault, since C23 does not define it. A
               run whose cases reach no counted file proves nothing, so it is
               red. --unmeasured lets it pass.
"""
import re
from pathlib import Path

from core.file_classes import languages_in
from core.languages import language_module
from core.report import die
from core.settings import tables

COUNT = re.compile(r'-?[0-9]+')
LENT = 'lent '


def counted_kinds(config, values):
    dropped = []
    for language in sorted(languages_in(Path(values['root']))):
        module = language_module(language, 'changed_copy')
        dropped += module.DROPPED if module else ()
    return list(dict.fromkeys(['memory', *dropped] + [
        kind for table in tables(config, values, 'leaks')
        for kind in [*table.get('pairs', {}), *table.get('kinds', {})]]))


def added(path, files, slots):
    sums, found = [0] * slots, 0
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines() if path.is_file() else []
    for line in lines:
        name, _, rest = line.partition(' ')
        if name not in files:
            continue
        counts = rest.split(' ')
        if len(counts) != slots or not all(COUNT.fullmatch(one) for one in counts):
            die('%s: a line of %s does not match its counts' % (path.as_posix(), name))
        sums, found = [one + int(two) for one, two in zip(sums, counts)], found + 1
    return sums, found


def lent_places(path):
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines() if path.is_file() else []
    return sorted({line.removeprefix(LENT) for line in lines if line.startswith(LENT)})


def report_leaks(files, kinds, cases, unmeasured):
    faults, balanced, empty = [], 0, 0
    for name, path in cases:
        (sums, lines), own = added(path, files, len(kinds) + 1), []
        empty += not lines
        for kind, count in zip(kinds, sums):
            if count > 0:
                own.append('leaks: %s keeps %d %s' % (name, count, kind))
            elif count < 0:
                own.append('leaks: %s gives back %d %s that it did not take' % (name, -count, kind))
        if sums[-1]:
            own.append('leaks: %s calls realloc with 0 bytes' % name)
        own += ['%s: %s keeps this object, and no line shows who frees it' % (place, name)
                for place in (lent_places(path) if own else ())]
        faults += own
        balanced += not own
    for line in faults:
        print(line)
    print('leaks: %d cases, %d give back what they take' % (len(cases), balanced))
    if empty:
        print('leaks: %d of the cases ran no counted file' % empty)
    if empty == len(cases) and files and not unmeasured:
        die('no case ran a counted file, so the leaks of nothing were counted')
    if faults:
        die('cases that do not give back what they take: %d' % (len(cases) - balanced))
