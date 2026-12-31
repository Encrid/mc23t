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
untold         A counted file that ran in a case, and no program of the case
               told its counts. A program tells that it began, so one that a
               signal or `_exit` ends is known. A library of .NET tells that
               nobody listens. A module of wasm can tell nothing, so it is a
               fault if no case that names it has a count. It cannot see
               what a child keeps before a kill or `_exit`, if a
               different program of the case told the same files.
early_told     Such a child is no fault, since a test can kill a program. The
               run tells the least number of them. For 2 programs with no
               file in common, that is 1.
report_leaks   realloc with 0 bytes is a fault, since C23 does not define it. A
               run whose cases reach no counted file proves nothing, so it is
               red. --unmeasured lets it pass. A case that states a crash is
               known to keep something that nobody can count.
"""
import collections
import re
from pathlib import Path

from core.file_classes import languages_in
from core.languages import language_module
from core.report import die
from core.settings import tables

COUNT = re.compile(r'-?[0-9]+')
LENT, BEGAN, UNHEARD = 'lent ', 'began ', 'unheard '


def counted_kinds(config, values):
    dropped = []
    for language in languages_in(Path(values['root'])):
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


def lines_with(path, word):
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines() if path.is_file() else []
    return [line.removeprefix(word) for line in lines if line.startswith(word)]


def lent_places(path):
    return sorted({*lines_with(path, LENT)})


def said_places(name, places, what):
    more = ' and %d more' % (len(places) - 1) if len(places) > 1 else ''
    return ['leaks: %s: %s%s %s' % (name, places[0], more, what)] if places else []


def told_files(path):
    return collections.Counter(line.partition(' ')[0] for line in lines_with(path, ''))


def untold(name, path, crashes):
    begun = sorted({*lines_with(path, BEGAN)} - {*told_files(path)})
    lone = sorted({*lines_with(path, UNHEARD)})
    return said_places(name, lone, 'ran, and the program that loaded it does not count') + (
        [] if crashes else said_places(name, begun, 'began and told no counts: a signal or _exit ended its program'))


def early_told(cases):
    found = {}
    for name, path, crashes in cases:
        began, told = collections.Counter(lines_with(path, BEGAN)), told_files(path)
        if not crashes and not {*began} - {*told} and began - told:
            found[name] = max((began - told).values())
    names = ', '.join([*found][:3]) + (' and %d more' % (len(found) - 3) if len(found) > 3 else '')
    return ['leaks: at least %d programs ended early, and others told the counts of their files: %s' % (
        sum(found.values()), names)] if found else []


def silent_modules(modules, cases):
    ran = [{line.partition(' ')[0] for line in lines_with(path, '')} for _, path, _ in cases]
    return ['leaks: the module %s told no counts in the %d cases that name it' % (module, len(named))
            for module, own, named in modules if not own & set().union(*(ran[at] for at in named))]


def report_leaks(files, kinds, cases, unmeasured, modules=()):
    silent, balanced, empty = silent_modules(modules, cases), 0, 0
    faults = [*silent]
    for name, path, crashes in cases:
        (sums, lines), own = added(path, files, len(kinds) + 1), untold(name, path, crashes)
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
    for line in faults + early_told(cases):
        print(line)
    print('leaks: %d cases, %d give back what they take' % (len(cases), balanced))
    crashed = sum(1 for *_, crashes in cases if crashes)
    if crashed:
        print('leaks: %d of the cases state a crash, so nobody knows what they keep' % crashed)
    if empty == len(cases) and files and not unmeasured:
        die('no case ran a counted file, so the leaks of nothing were counted')
    if faults:
        die('cases that do not give back what they take: %d, and modules with no counts: %d' % (
            len(cases) - balanced, len(silent)))
