# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""csharp_rewriter makes the changed copy of the code of C#, beside the copy that
code_rewriter makes of the code of C.

A change adds no line, so each message names the right line.

BUILT          The calls of .NET that always can fail. [fail.calls] adds more.
DROPPED        An object that nobody frees, and an event that nobody leaves.
copied_csharp  Gives the rows of the branches of each file. A file that 2
               programs share is written 1 time. The tests are copied only for
               the leaks, since a test can free what the code took.
finished       Puts the places of the branches in, when the count of all
               branches is known. Those of C come first in the results.
"""
from pathlib import Path

from building.csharp.compile_groups import csharp_groups_of, request_of
from core.file_classes import languages_in
from core.folders import SOURCE
from core.report import die
from core.variables import expanded
from instrumenting.code_rewriter import new_tree
from syntax.csharp.csharp_program import ask_csharp_all

MISSING = 'throw new System.IO.FileNotFoundException( "refused" )'
UNWRITTEN = 'throw new System.IO.IOException( "refused" )'
BUILT = {'ReadAllText': MISSING, 'ReadAllBytes': MISSING, 'ReadAllLines': MISSING, 'OpenRead': MISSING,
         'OpenText': MISSING, 'WriteAllText': UNWRITTEN, 'WriteAllBytes': UNWRITTEN, 'OpenWrite': UNWRITTEN,
         'CreateDirectory': UNWRITTEN}
DROPPED = ('disposable', 'event')
START = 'C23_START'


def is_csharp(values):
    return 'csharp' in languages_in(Path(values['root']))


def probe_written(values, where, calls, kinds, size):
    source = SOURCE / 'instrumenting' / 'runtime' / 'csharp' / 'Probe.cs'
    text = source.read_text(encoding='utf-8')
    keys = ' '.join(key for results in calls.values() for key, _ in results)
    for old, new in (('new byte[1]', 'new byte[%d]' % max(1, size)), ('Slots = 1;', 'Slots = %d;' % (
            len(kinds) + 1 if kinds else 0)), ('Keys = "";', 'Keys = "%s";' % keys)):
        text = text.replace(old, new) if old in text else die('Probe.cs has no text %s' % old)
    (where / source.name).write_text(text, encoding='utf-8')


def copied_csharp(config, values, run, calls, measured=(), kinds=()):
    if not is_csharp(values):
        return {}, []
    where, asked, paths, table = new_tree(values, run), [], [], config.get('leaks', {})
    given = {'mode': 'copy', 'tree': where.as_posix(), 'measured': list(measured), 'kinds': list(kinds),
             'pairs': table.get('pairs', {}), 'disposables': table.get('disposables', []),
             'calls': {name: [{'key': key, 'value': value} for key, value in results]
                       for name, results in calls.items()}}
    runtime = expanded(['{csharp_test_sources}'], values)
    for group in csharp_groups_of(config, values):
        fresh = [path for path in group['files'] if path not in paths
                 and path.startswith(('src/', 'tests/') if kinds else 'src/')]
        paths += fresh
        whole = dict(group, others=list(dict.fromkeys(group['others'] + runtime)))
        asked += [request_of(whole, written=fresh, **given)] if fresh else []
    rows = {path: [] for path in measured}
    for row in (row for answer in ask_csharp_all(config, values, asked) for row in answer['rows']):
        rows[row['path']].append({key: row[key] for key in ('kind', 'line', 'col')})
    probe_written(values, where, calls, kinds, 0)
    return rows, paths


def finished(config, values, run, calls, kinds, found):
    if not is_csharp(values):
        return
    (places, size), where = found, new_tree(values, run)
    for path in (path for path in places if path.endswith('.cs')):
        text = (where / path).read_text(encoding='utf-8')
        (where / path).write_text(text.replace(START, str(places[path][0])), encoding='utf-8', newline='')
    probe_written(values, where, calls, kinds, size)
