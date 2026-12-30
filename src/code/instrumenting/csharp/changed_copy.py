# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_copy lets the C# program of my_toolchain rewrite the sources of 1 run.

A change adds no line, so each message names the right line.

BUILT          The calls of .NET that always can fail. [fail.calls] adds more.
DROPPED        An object that nobody frees, and an event that nobody leaves.
HOLD           No call waits for another one.
changed_copy   A file that 2 programs share is written 1 time. The tests are
               copied only for the leaks, since a test can free what the code
               took. The places of the branches go in last, when the count of
               the branches is known.
"""
from pathlib import Path

from building.csharp.compile_groups import csharp_groups_of, request_of, runtime_of
from core.file_classes import CODE, taken
from core.folders import SOURCE
from core.report import die
from instrumenting.branch_places import parts
from instrumenting.call_results import named_results
from instrumenting.copied_trees import new_tree
from syntax.csharp.csharp_program import ask_csharp_all

MISSING = 'throw new System.IO.FileNotFoundException( "refused" )'
UNWRITTEN = 'throw new System.IO.IOException( "refused" )'
BUILT = {'ReadAllText': MISSING, 'ReadAllBytes': MISSING, 'ReadAllLines': MISSING, 'OpenRead': MISSING,
         'OpenText': MISSING, 'WriteAllText': UNWRITTEN, 'WriteAllBytes': UNWRITTEN, 'OpenWrite': UNWRITTEN,
         'CreateDirectory': UNWRITTEN}
DROPPED = ('disposable', 'event')
HOLD = False
START = 'C23_START'


def probe_written(where, calls, kinds, size):
    source = SOURCE / 'instrumenting' / 'runtime' / 'csharp' / 'Probe.cs'
    text = source.read_text(encoding='utf-8')
    keys = ' '.join(key for results in calls.values() for key, _ in results)
    for old, new in (('new byte[1]', 'new byte[%d]' % max(1, size)), ('Slots = 1;', 'Slots = %d;' % (
            len(kinds) + 1 if kinds else 0)), ('Keys = "";', 'Keys = "%s";' % keys)):
        text = text.replace(old, new) if old in text else die('Probe.cs has no text %s' % old)
    (where / source.name).write_text(text, encoding='utf-8')


def changed_copy(config, values, change):
    where, asked, paths, table = new_tree(values, change.run), [], [], config.get('leaks', {})
    calls = {name: named_results(name, value) for name, value in change.calls.items()}
    measured = [path for path in taken(Path(values['root']), (CODE,), ('csharp',))
                if change.measures and change.claimed(path)]
    given = {'mode': 'copy', 'tree': where.as_posix(), 'measured': measured, 'kinds': change.kinds,
             'pairs': table.get('pairs', {}), 'disposables': table.get('disposables', []),
             'calls': {name: [{'key': key, 'value': value} for key, value in results]
                       for name, results in calls.items()}}
    runtime = runtime_of(values)
    for group in csharp_groups_of(config, values):
        fresh = [path for path in group['files'] if path not in paths
                 and path.startswith(('src/', 'tests/') if change.kinds else 'src/')]
        paths += fresh
        more = [path for path in runtime if path not in group['files']]
        whole = dict(group, others=list(dict.fromkeys(group['others'] + more)))
        asked += [request_of(whole, written=fresh, **given)] if fresh else []
    rows = {path: [] for path in measured}
    for row in (row for answer in ask_csharp_all(config, values, asked) for row in answer['rows']):
        rows[row['path']].append({key: row[key] for key in ('kind', 'line', 'col')})
    places, size = parts(rows, change.first)
    for path, (start, _) in places.items():
        text = (where / path).read_text(encoding='utf-8')
        (where / path).write_text(text.replace(START, str(start)), encoding='utf-8', newline='')
    probe_written(where, calls, change.kinds, size if change.measures else 0)
    return rows, {}, paths if change.kinds else []
