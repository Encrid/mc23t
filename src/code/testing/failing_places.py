# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""failing_places reads the places of the code where a case refuses a call. A case
can also set a trap there, or hold a thread. After the run, this tells which of
them it met.

place      Has 3 parts, and no number of the call: that would change with each
           edit of the code around it. A function of C++ has its class before
           it, as in `Pool::take`.
plan_of    The text that the changed program reads. A row of `fail` has 1
           number, so the program knows which `after` belongs to it.
missed     A place that the run did not meet proves nothing, so it is a fault
           and not a detail.
trapped    A trap is a claim: no call comes to its place. So a false variant
           can break it.
unknown_places
           A place that the changed code does not have is a wrong name.
"""
import re
from pathlib import Path

from core.languages import HEADERS, LANGUAGES, lacking, language_named
from core.report import die
from core.settings import part_of_file
from instrumenting.call_results import named_results

PLACE = re.compile(r'(?P<file>[^:]+):(?P<function>[^:]+(?:::[^:]+)*):(?P<call>[^:]+)(?::(?P<result>[^:]+))?')


def failing_place(text):
    found = PLACE.fullmatch(text)
    return {key: value for key, value in found.groupdict().items() if value} if found else {}


def without_result(text):
    place = failing_place(text)
    return '%(file)s:%(function)s:%(call)s' % place


def fail_rows(use):
    return [(key, row[key], number) for number, row in enumerate(use.get('fail', []), 1) for key in row]


def changes_calls(use):
    return bool(use.get('fail') or use.get('sweep') or use.get('hold'))


def stated_places(use):
    return [text for _, text, _ in fail_rows(use)] + ([use['hold']['at']] if use.get('hold') else [])


def parts_changed(config, use):
    found = {part_of_file(config, failing_place(text)['file']) for text in stated_places(use)} - {None}
    return sorted(found | set(use.get('fail_parts', [])))


def plan_of(use):
    hold = use.get('hold')
    rows = ['%s@%s=%d' % row for row in fail_rows(use)]
    rows += ['hold@%(at)s=1' % hold, 'until@%(until)s=1' % hold, '@times=%(times)d' % hold] if hold else []
    return ''.join(' ' + row for row in rows)


def place_checked(text, where, calls, root, results=False):
    place = failing_place(text)
    if not place or ' ' in text or 'result' in place and not results:
        die('%s names the place %s, and a place is <file>:<function that makes the call>:<call>%s'
            % (where, text, ' or that and :<result>' if results else ''))
    language = language_named(place['file'])
    if not language or place['file'].endswith(HEADERS) or not (root / place['file']).is_file():
        die('%s names the place %s, and its file is no source of the project' % (where, text))
    if 'changed_copy' in LANGUAGES[language]['lacks']:
        die('%s: %s' % (where, lacking(language, 'changed_copy')))
    if place['call'] not in calls:
        die('%s names the place %s, and [fail.calls] does not list %s' % (where, text, place['call']))
    return place, language


def refused_checked(place, where, calls):
    word = ':'.join(place[key] for key in ('call', 'result') if key in place)
    sides = [side for side, _ in named_results(place['call'], calls[place['call']])]
    if word not in sides:
        die('%s makes %s fail, and its results are: %s' % (where, word, ' '.join(sides)))
    if calls[place['call']] == '':
        die('%s makes %s fail, and that call gives no result, so no case can make it fail' % (where, word))


def fail_checked(use, where, calls, root):
    for row in use.get('fail', []):
        if ('at' in row) == ('trap' in row):
            die('%s: each row of fail has the key at or the key trap' % where)
        for key, text in row.items():
            place, _ = place_checked(text, where, calls, root, key == 'at')
            if key == 'at':
                refused_checked(place, where, calls)


def hold_checked(use, where, calls, root):
    hold = use.get('hold')
    if not hold:
        return
    _, language = place_checked(hold['at'], where, calls, root)
    if hold['until'] not in calls:
        die('%s holds a thread until %s ran, and [fail.calls] does not list it' % (where, hold['until']))
    if 'hold' in LANGUAGES[language]['lacks']:
        die('%s: %s' % (where, lacking(language, 'hold')))


def met_of(path):
    if not Path(path).is_file():
        return set()
    return set(Path(path).read_text(encoding='utf-8').splitlines())


def missed(use, met):
    for number, row in enumerate(use.get('fail', []), 1):
        after = row.get('after')
        if after and 'ran ' + after not in met:
            return 'fails a call after %s, and that call never ran' % after
        if 'at' in row and 'refused %d' % number not in met:
            ran = 'ran ' + without_result(row['at']) in met
            return 'fails the call %s, and %s' % (row['at'], 'it ran only before the call at after' if ran else
                                                  'it never ran')
    at = use['hold']['at'] if use.get('hold') else None
    return 'holds the call %s, and it never ran' % at if at and 'ran ' + at not in met else None


def traps_of(use):
    return [('trap', row['trap'], number) for number, row in enumerate(use.get('fail', []), 1) if 'trap' in row]


def trapped(use, met):
    return ['trap ' + name for _, name, number in traps_of(use) if 'trapped %d' % number in met]


def unknown_places(uses, places):
    found = sorted({place for use in uses for place in stated_places(use)} - set(places))
    if found:
        file = failing_place(found[0])['file']
        near = [place for place in sorted(places) if place.startswith(file + ':')]
        die('a case names the place %s, and the code has no such call. The places of that file: %s'
            % (found[0], ', '.join(near) or 'none'))
