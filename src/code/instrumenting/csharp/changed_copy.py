# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_copy lets the C# program of my_toolchain rewrite the sources of 1 run.

A change adds no line, so each message names the right line.

BUILT          The calls of .NET that always can fail. [fail.calls] adds more.
DROPPED        An object that nobody frees, and an event that nobody leaves.
HOLD           As in C.
COUNTS         The end of a file that counts. As in C, the file has a line in
               the counts of each program that has it, also if it took nothing.
CONDITION      A type that can be null has a `?` too, with no space before it.
STARTS         The place of the first branch of a file. It is known when all
               branches are counted, so it stands at the end of the copy.
changed_copy   A file that 2 programs share is written 1 time. The tests are
               copied only for the leaks, since a test can free what the code
               took. The program says what a copy has, and nothing here reads
               the text of a copy. A measured file with no copy is in no
               artifact, so no compiler reads it.
probe_written  A file of the project has another namespace, so the copy opens
               the functions of ChainExtensions to all of them.
"""
import re
from pathlib import Path

from building.csharp.compile_groups import csharp_groups_of, request_of
from core.folders import SOURCE
from core.own_writes import text_written
from core.report import die
from instrumenting.branch_places import UNPROVED, parts
from instrumenting.call_results import named_results
from instrumenting.copied_trees import copied_ones, new_tree
from instrumenting.unmeasured_files import unread
from syntax.csharp.csharp_program import ask_csharp_all, fault_row

MISSING = 'throw new System.IO.FileNotFoundException( "refused" )'
UNWRITTEN = 'throw new System.IO.IOException( "refused" )'
BUILT = {'ReadAllText': MISSING, 'ReadAllBytes': MISSING, 'ReadAllLines': MISSING, 'OpenRead': MISSING,
         'OpenText': MISSING, 'WriteAllText': UNWRITTEN, 'WriteAllBytes': UNWRITTEN, 'OpenWrite': UNWRITTEN,
         'CreateDirectory': UNWRITTEN}
DROPPED = ('disposable', 'event')
HOLD = True
CONDITION = re.compile(rb'\b(?:if|while|for|switch)\s*\(|\bswitch\s*\{|\bcatch\b|&&|\|\||\s\?|\?[?.]|\?\[(?!\])')
COUNTS = '''
file static class MtcCounts
{
\t[System.Runtime.CompilerServices.ModuleInitializer]
\tinternal static void Open()
\t{
\t\tglobal::Toolchain.Probe.Load( "%s" );
\t}
}
'''
STARTS = '''
file static class MtcStart
{
\tinternal const int At = %d;
}
'''


def probe_written(where, calls, kinds, size):
    source = SOURCE / 'instrumenting' / 'runtime' / 'csharp' / 'Probe.cs'
    chain = source.with_name('ChainExtensions.cs')
    text = source.read_text(encoding='utf-8')
    keys = ', '.join('"%s"' % key for results in calls.values() for key, _ in results)
    for old, new in (('new byte[1]', 'new byte[%d]' % max(1, size)), ('Slots = 1;', 'Slots = %d;' % (
            len(kinds) + 1 if kinds else 0)), ('Keys = [];', 'Keys = [%s];' % keys)):
        text = text.replace(old, new) if old in text else die('Probe.cs has no text %s' % old)
    text_written(where / source.name, text)
    text_written(where / chain.name, 'global using static Toolchain.%s;\n%s' % (
        chain.stem, chain.read_text(encoding='utf-8')))


def asked_places(answer, calls):
    units = answer['text'].encode('utf-16-le')
    for one in answer['asked']:
        place, call = units[2 * one['start']:2 * one['end']].decode('utf-16-le'), one['call']
        yield from (place + key for key in ('', *(key[len(call):] for key, _ in calls[call])))


def copies(answer):
    start, units = 0, answer['text'].encode('utf-16-le')
    for one in answer['copies']:
        yield one['path'], units[2 * start:2 * one['end']].decode('utf-16-le'), one['counts']
        start = one['end']


def stop_at_faults(answers):
    faults = {fault_row(one) for answer in answers for one in answer['faults']}
    if faults:
        die('no copy can have this code:\n%s' % '\n'.join('%s:%d: %s' % (path, line, what)
                                                          for path, line, _, what in sorted(faults)))


def changed_copy(config, values, change):
    where, table = new_tree(values, change.run), config.get('leaks', {})
    asked, paths, counting = [], [], []
    calls = {name: named_results(name, value) for name, value in change.calls.items()}
    measured = [path for path in copied_ones(Path(values['root']), 'csharp')
                if change.measures and change.claimed(path)]
    given = {'mode': 'copy', 'measured': measured, 'kinds': change.kinds,
             'pairs': table.get('pairs', {}), 'disposables': table.get('disposables', []),
             'calls': [{'call': name, 'key': key, 'value': value}
                       for name, results in calls.items() for key, value in results]}
    for group in csharp_groups_of(config, values):
        fresh = [path for path in group['files'] if path not in paths
                 and path.startswith(('src/', 'tests/') if change.kinds else 'src/')]
        paths += fresh
        more = [path for path in group['tested'] if path not in group['files']]
        whole = dict(group, others=list(dict.fromkeys(group['others'] + more)))
        libraries = [Path(path).stem for path in group['references'] if path not in values['system_libraries']]
        asked += [request_of(whole, written=fresh, libraries=libraries, **given)] if fresh else []
    answers = ask_csharp_all(config, values, asked)
    stop_at_faults(answers)
    texts = {}
    for path, text, counts in (one for answer in answers for one in copies(answer)):
        counting += [path] if counts else []
        texts[path] = text + (COUNTS % path if counts else '')
    rows, gaps = {path: [] for path in measured if path in texts}, unread(config, values, measured, texts, CONDITION)
    change.places.update(place for answer in answers for place in asked_places(answer, calls))
    for row in (row for answer in answers for row in answer['rows']):
        table = gaps if row['kind'] == UNPROVED else rows
        table.setdefault(row['path'], []).append({key: row[key] for key in ('kind', 'line', 'col')})
    places, size = parts(rows, change.first)
    for path, (start, _) in places.items():
        texts[path] += STARTS % start
    for path, text in texts.items():
        (where / path).parent.mkdir(parents=True, exist_ok=True)
        text_written(where / path, text, '')
    probe_written(where, calls, change.kinds, size if change.measures else 0)
    return rows, gaps, counting
