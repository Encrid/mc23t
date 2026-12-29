# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""check_exceptions reads the exceptions of all checks in 1 way, and finds the
ones that excuse nothing.

An old exception hides the next fault at its place, so it is a fault too.

NEEDED      Each exception states why it is there.
MORE        The keys that only 1 check takes, by its table.
entries_of  With a root, it leaves out an exception of toolchain.toml whose
            file this project does not have.
listed      Gives the good exceptions, each with a count of its uses, and the
            faults of the others.
excused     The test of the checks of a style. Other checks match by other
            keys, and then count with used.
stale       The exceptions with no use. An exception of a different system is
            left out.
"""
import fnmatch

from core.report import ORIGIN

NEEDED = ('rule', 'path', 'why')
TOOLCHAIN = 'toolchain.toml:'
KINDS = {'line': int, 'col': int, 'may_reach': bool, 'side': str, 'system': str, 'case': str, 'kind': str,
         'sets': list}
NAMES = {int: 'a whole number', bool: 'true or false', str: 'a text', list: 'a list'}
MORE = {'style': (), 'repeated_text': (), 'branch_coverage': ('line', 'col', 'side', 'system', 'may_reach'),
        'leaks': ('case', 'kind', 'system'), 'environment_variables': ('sets',)}


def entries_of(settings, table, root=None):
    entries = settings.get(table, {}).get('exception', [])
    return [entry for entry in entries
            if root is None or not place_of(entry).startswith(TOOLCHAIN) or path_found(root, entry)]


def path_found(root, entry):
    where = str(entry.get('path', '')).partition(':')[0]
    return bool(where) and any(root.glob(where))


def place_of(entry):
    return ORIGIN.get(id(entry), '.toolchain/project.toml:1')


def fault_of(entry, table, rules):
    unknown = sorted(set(entry) - set(NEEDED) - set(MORE[table]))
    if unknown:
        return 'the exception has no key %s' % ' '.join(unknown)
    missing = [key for key in NEEDED if not (isinstance(entry.get(key), str) and entry[key].strip())]
    if missing:
        return "the exception for '%s' states no %s" % (entry.get('path', '?'), missing[0])
    wrong = [key for key in sorted(entry) if key in KINDS and type(entry[key]) is not KINDS[key]]
    if wrong:
        return "the exception for '%s' has a %s that is not %s" % (entry['path'], wrong[0], NAMES[KINDS[wrong[0]]])
    if entry['rule'] not in rules:
        return "the exception for '%s' names the rule %s, and [[%s.exception]] takes %s" \
            % (entry['path'], entry['rule'], table, ', '.join(rules))
    return None


def listed(entries, table, rules=None):
    kept, faults = [], []
    for entry in entries:
        fault = fault_of(entry, table, rules or (table,))
        if fault:
            faults.append('%s: %s' % (place_of(entry), fault))
        else:
            kept.append(dict(entry, hits=0, place=place_of(entry)))
    return kept, faults


def is_path(entry, path):
    return fnmatch.fnmatch(path, entry['path'])


def is_system(entry, system):
    return not entry.get('system') or entry['system'] == system


def used(entry):
    entry['hits'] += 1
    return True


def excused(entries, rule, path, function=None):
    found = False
    for entry in entries:
        where, _, name = entry['path'].partition(':')
        if entry['rule'] == rule and fnmatch.fnmatch(path, where) and name in ('', function or ''):
            found = used(entry)
    return found


def stale(kept, system=None):
    return ["%s: %s the exception for '%s' excuses nothing" % (entry['place'], entry['rule'], entry['path'])
            for entry in kept if not entry['hits'] and is_system(entry, system)]
