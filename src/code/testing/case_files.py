# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""case_files reads the files of the cases, and stops at each case that cannot
prove what it claims.

main           check runs it, so a wrong key shows before a build.
made_false     The false variant: the case with 1 part made wrong. The claims
               must then be false.
faulted        A list of faults is 1 case for each fault. Else 1 fault that the
               claims miss could hide behind another one that they find.
read_cases     Reads each fault, also when the run needs only the first one.
"""
import tomllib
from pathlib import Path

from building.build_setup import ready
from core.arguments import arguments
from core.files import files, own_places
from core.languages import HEADERS, LANGUAGES, lacking, language_named
from core.report import die, known, report
from core.variables import expand
from instrumenting import call_results, failing_calls
from testing import process_signals
from testing.near_numbers import near_checked

NEEDS = ('llvm', 'sanitize')
PROCESS = ('status', 'signal', 'helper', 'command', 'state', 'script')
TOP = 1 << 63


def expanded_hold(hold, values):
    return dict(hold, **{key: expand(hold[key], values) for key in ('file', 'call', 'until') if isinstance(hold[key],
                                                                                                           str)})


def hold_checked(hold, name, path, calls, values):
    if not isinstance(hold, dict) or set(hold) != {'file', 'call', 'at', 'until', 'times'}:
        die('%s: the case %s states hold, and a hold has exactly the keys file, call, at, until and times' % (path,
                                                                                                              name))
    hold, root = expanded_hold(hold, values), Path(values['root'])
    for key in ('call', 'until'):
        if hold[key] not in calls:
            die('%s: the case %s holds at %s %s, and [fail.calls] does not list it'
                % (path, name, key, hold[key]))
    language = language_named(hold['file']) if isinstance(hold['file'], str) else None
    if not language or hold['file'].endswith(HEADERS) or ' ' in hold['file'] or not (root / hold['file']).is_file():
        die('%s: the case %s holds in %s, and the file of a hold is a source of the project' % (path, name,
                                                                                                hold['file']))
    if set(LANGUAGES[language]['lacks']) & {'hold', 'changed_copy'}:
        die('%s: %s: %s' % (path, lacking(language, 'hold'), name))
    for key in ('at', 'times'):
        if not (isinstance(hold[key], int) and not isinstance(hold[key], bool) and hold[key] >= 1):
            die('%s: the case %s states the hold %s %s, and it is a count of 1 or more' % (path, name, key, hold[key]))


def made_false(case):
    false = case.get('false', {})
    merged = dict(case, **false)
    for key in ('files', 'folders'):
        merged[key] = dict(case.get(key, {}), **false.get(key, {}))
    return merged


def seeds_checked(case, path):
    seeds = case['seeds']
    if not (isinstance(seeds, list) and seeds and all(isinstance(one, int) and not isinstance(one, bool)
                                                       and 0 <= one < TOP for one in seeds)):
        die('%s: the case %s states seeds, and seeds is a list of 1 or more whole numbers from 0 to 2^63 - 1'
            % (path, case['name']))
    if '{seeds}' not in str(case.get('run')):
        die('%s: the case %s states seeds, and its run does not hold {seeds}' % (path, case['name']))
    rest = {key: value for key, value in case.items() if key not in ('seeds', 'run', 'false')}
    rest['false'] = {key: value for key, value in case.get('false', {}).items() if key != 'run'}
    if '{seeds}' in str(rest):
        die('%s: the case %s holds {seeds} outside its run and the run of its false variant' % (path, case['name']))


def rowed(case, path):
    for key in ('false', 'stdin', 'script'):
        if key in case:
            die('%s: the table %s has rows, and a table has no key %s' % (path, case['name'], key))
    if not case['rows']:
        die('%s: the table %s has no row' % (path, case['name']))
    for row in case['rows']:
        known(row, 'row', path)
        missing = [key for key in ('name', 'in', 'claims', 'false') if key not in row]
        if missing:
            die('%s: a row of the table %s has no key %s' % (path, case['name'], missing[0]))
        if not known(row['claims'], 'claim of a row', path):
            die('%s: the row %s claims nothing' % (path, row['name']))
        near_checked(row['claims'], '%s: the row %s' % (path, row['name']))


def ruled(path, cases):
    by_hand = {}
    for case in cases:
        if 'rows' in case and 'process' in case:
            die('%s: the table %s states process, and only a case with no rows has its own process'
                % (path, case['name']))
        if 'rows' not in case and 'process' not in case:
            die('%s: the case %s has its own process and states no reason: write process, or make it a row of a table'
                % (path, case['name']))
        if len(case.get('fail', {})) == 1:
            by_hand.setdefault((tuple(case['run']), *case['fail']), []).append(case['name'])
    for (_, call), names in by_hand.items():
        if len(names) > 2:
            die('%s: %d cases refuse the calls of %s one after the other, from the case %s: write a sweep'
                % (path, len(names), call, names[0]))


def refusals_checked(case, path):
    uses = [case, case.get('false', {}), case.get('helper', {})] + case.get('rows', [])
    texts = [text for use in uses for claims in (use, use.get('claims', {})) for text in claims.get('refused', [])]
    if not all(isinstance(text, str) and text.strip() for text in texts):
        die('%s: the case %s has a refused text that is empty, and an empty text names each line'
            % (path, case['name']))


def case_checked(case, path, config):
    known(case, 'case', path)
    known(case.get('false', {}), 'false', path)
    known(case.get('helper', {}), 'helper', path)
    for use in (case, case.get('false', {})):
        known(use.get('helper', {}).get('claims', {}), 'claim of a helper', path)
        near_checked(use.get('helper', {}).get('claims', {}), '%s: the helper of %s' % (path, case['name']))
    near_checked(case.get('claims', {}), '%s: the case %s' % (path, case['name']))
    process_signals.allowed(case, path)
    process_signals.allowed(made_false(case), path)
    if not case.get('claims'):
        die('%s: the case %s claims nothing' % (path, case['name']))
    for key in ('alone', 'apart'):
        if not isinstance(case.get(key, False), bool):
            die('%s: the case %s states %s %r, and it must be true or false' % (path, case['name'], key, case[key]))
    if not isinstance(case.get('false', {}).get('crash', False), bool):
        die('%s: the false variant of the case %s states crash, and it must be true or false' % (path, case['name']))
    if 'apart' in case and 'rows' not in case:
        die('%s: the case %s states apart, and it has no rows' % (path, case['name']))
    if 'rows' in case:
        rowed(case, path)
    elif 'false' not in case:
        die('%s: the case %s has no false variant' % (path, case['name']))
    if 'seeds' in case:
        seeds_checked(case, path)
    refusals_checked(case, path)
    if case.get('process', PROCESS[0]) not in PROCESS:
        die('%s: the case %s states the process %s, and a process is %s'
            % (path, case['name'], case['process'], ', '.join(PROCESS)))
    if case.get('process') == 'script' and 'script' not in case and 'stdin' not in case:
        die('%s: the case %s states the process script, and it has no script and no stdin' % (path, case['name']))
    for named in (case.get('fail_parts'), case.get('false', {}).get('fail_parts')):
        if named is not None and (not named or any(name not in config.get('parts', {}) for name in named)):
            die('%s: the case %s states fail_parts %s, and each must name a part of the project'
                % (path, case['name'], ' '.join(named) or 'with no part'))


def case_needs_checked(case, path, calls, values, systems):
    for word in [*case.get('fail', {}), *case.get('false', {}).get('fail', {}), *case.get('sweep', [])]:
        call = word.split(':')[0]
        if call not in calls:
            die('%s: the case %s makes %s fail, and [fail.calls] does not list it'
                % (path, case['name'], call))
        sides = [side for side, _ in call_results.named_results(call, calls[call])]
        if word not in sides and word not in case.get('sweep', []):
            die('%s: the case %s makes %s fail, and its results are: %s' % (path, case['name'], word, ' '.join(sides)))
        if calls[call] == '':
            die('%s: the case %s makes %s fail, and %s gives no result, so no case can make it fail'
                % (path, case['name'], call, call))
    for hold in (case.get('hold'), case.get('false', {}).get('hold')):
        if hold is not None:
            hold_checked(hold, case['name'], path, calls, values)
    if not isinstance(case.get('needs', []), list) or set(case.get('needs', [])) - set(NEEDS):
        die('%s: the case %s states needs %s, and each need is %s'
            % (path, case['name'], case.get('needs'), ', '.join(NEEDS)))
    if 'systems' in case and not (isinstance(case['systems'], list) and case['systems']
                                  and all(system in systems for system in case['systems'])):
        die('%s: the case %s states systems %s, and each must be the system of a target: %s'
            % (path, case['name'], case['systems'], ' '.join(sorted(systems))))


def faults_checked(faults, name, path):
    good = [one for one in faults if isinstance(one, dict) and isinstance(one.get('name'), str) and len(one) > 1]
    if not faults or len({one['name'] for one in good}) < len(faults):
        die('%s: the case %s states a list of faults, and each fault is a table with a name of its own and a change'
            % (path, name))


def faulted(case, path):
    if not isinstance(case.get('false'), list):
        return [case]
    faults_checked(case['false'], case['name'], path)
    return [dict(case, name='%s, by the fault %s' % (case['name'], fault['name']),
                 false={key: value for key, value in fault.items() if key not in ('name', 'systems')},
                 **{key: fault[key] for key in ('systems',) if key in fault}) for fault in case['false']]


def row_faulted(row, path):
    inputs = row.get('false')
    if not isinstance(inputs, list):
        return [row]
    if not inputs or not all(isinstance(one, str) for one in inputs) or len(set(inputs)) < len(inputs):
        die('%s: the row %s states a list of faults, and each fault is an input of its own' % (path, row.get('name')))
    return [dict(row, name='%s, by the fault %s' % (row.get('name'), one), false=one) for one in inputs]


def each_fault(case, path):
    if 'rows' not in case:
        return faulted(case, path)
    return [dict(case, rows=[one for row in case['rows'] for one in row_faulted(row, path)])]


def first_fault(case, faults):
    if 'rows' in case:
        return dict(case, rows=[dict(row, false=row['false'][0]) if isinstance(row['false'], list) else row
                                for row in case['rows']])
    return dict(case, false=faults[0]['false']) if isinstance(case.get('false'), list) else case


def read_cases(config, values, folder, broken=False):
    root, found, calls = Path(values['root']), [], failing_calls.failing_calls(config, values)
    systems = {target.get('system') for target in config['targets'].values()}
    own_places(root, [folder + '/**/*.toml'])
    for path in files(root, [folder + '/**/*.toml']):
        try:
            cases = tomllib.loads((root / path).read_text(encoding='utf-8')).get('case', [])
        except tomllib.TOMLDecodeError as error:
            die('%s: the case file is not TOML: %s' % (path, error))
        every = [each_fault(case, path) for case in cases]
        for case in (case for faults in every for case in faults):
            case_checked(case, path, config)
            case_needs_checked(case, path, calls, values, systems)
        if config.get('test', {}).get('tables'):
            ruled(path, cases)
        found.append((Path(path).relative_to(folder).with_suffix('').as_posix(),
                      [case for faults in every for case in faults] if broken else
                      [first_fault(case, faults) for case, faults in zip(cases, every)]))
    return found


def main():
    config, values = ready(arguments())
    groups = read_cases(config, values, config.get('test', {}).get('cases', 'tests/cases'))
    report([], sum(len(cases) for _, cases in groups), 'cases')
