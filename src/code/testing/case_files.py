# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""case_files reads the files of the cases, and stops at each case that cannot
prove what it claims.

main           check runs it, so a wrong key shows before a build.
made_false     The false variant: the case with 1 part made wrong. The claims
               must then be false.
breaks_checked A false variant names 1 claim: by its key, its text or both. A
               rule can name words of its fault.
faulted        A list of faults is 1 case for each fault. Else 1 fault that
               the claims miss could hide behind one that they find.
reads_checked  No program of another target can start here. So a case that
               reads the files of each target starts a tool, and no output.
read_cases     Reads each fault, also when the run needs only the first one.
               Each case gets its place in the file, so a share can name it.
costs_checked  A project with no shares states no cost. If 1 case states one, a
               case without it would go to a share by a guess.
"""
from pathlib import Path

from building.build_setup import ready
from core.arguments import OF_BUILD, arguments
from core.report import die, report
from core.settings import case_tables
from core.shares import NEEDS
from core.stated_claims import claims_checked, each_claim
from instrumenting import failing_calls
from testing import process_signals
from testing.failing_places import changes_calls, fail_checked, hold_checked, traps_of

PROCESS = ('status', 'signal', 'helper', 'command', 'state', 'script')
TOP = 1 << 63
EACH, BUILT, REFUSE = 'each target', ('{out}', '{case}'), '+refuse'


def claims_of(use):
    return each_claim(use['claims']) + each_claim(use.get('helper', {}).get('claims', {})) + traps_of(use)


def claims_named(breaks, claims):
    return ['%s %s' % (key, name) for key, name, _ in claims if breaks in (key, name, '%s %s' % (key, name))]


def breaks_checked(use, claims, is_rule, where):
    named = claims_named(use['breaks'], claims)
    if len(named) > 1:
        die('%s states breaks = "%s", which names %d claims: %s' % (where, use['breaks'], len(named), ', '.join(named)))
    if not named and not is_rule:
        die('%s states breaks = "%s", and its claims are: %s' % (where, use['breaks'], ', '.join(
            '%s %s' % (key, name) for key, name, _ in claims)))


def made_false(case):
    false = case.get('false', {})
    merged = dict(case, **false)
    for key in ('files', 'folders'):
        merged[key] = dict(case.get(key, {}), **false.get(key, {}))
    return merged


def seeds_checked(case, path):
    seeds = case['seeds']
    if not seeds or not all(0 <= one < TOP for one in seeds):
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
        if not row['claims']:
            die('%s: the row %s claims nothing' % (path, row['name']))
        claims_checked(row['claims'], '%s: the row %s' % (path, row['name']))
        breaks_checked(row['false'], each_claim(row['claims']), 'seeds' in case or row['claims'].get('inputs'),
                       '%s: the false input of the row %s' % (path, row['name']))


def ruled(path, cases):
    for case in cases:
        if 'rows' in case and 'process' in case:
            die('%s: the table %s states process, and only a case with no rows has its own process'
                % (path, case['name']))
        if not {'rows', 'seeds', 'process'} & set(case):
            die('%s: the case %s has its own process and states no reason: write process, or make it a row of a table'
                % (path, case['name']))


def reads_checked(case, where):
    if case['reads'] != EACH:
        die('%s states reads = "%s", and the 1 value is "%s"' % (where, case['reads'], EACH))
    for use in (case, made_false(case)):
        for start in [one['run'][0] for one in (use, use.get('helper')) if one]:
            if start.startswith(BUILT):
                die('%s reads the files of each target, so it cannot start %s: no program of another target runs here'
                    % (where, start))
        if changes_calls(use):
            die('%s reads the files of each target, so no call of a program can fail in it' % where)


def case_checked(case, path, config):
    for use in (case, case.get('false', {})):
        claims_checked(use.get('helper', {}).get('claims', {}), '%s: the helper of %s' % (path, case['name']))
        claims_checked(use.get('claims', {}), '%s: the case %s' % (path, case['name']))
    process_signals.allowed(case, path)
    process_signals.allowed(made_false(case), path)
    if not case.get('claims'):
        die('%s: the case %s claims nothing' % (path, case['name']))
    if 'apart' in case and 'rows' not in case:
        die('%s: the case %s states apart, and it has no rows' % (path, case['name']))
    if 'rows' in case:
        rowed(case, path)
    elif 'false' not in case:
        die('%s: the case %s has no false variant' % (path, case['name']))
    else:
        breaks_checked(case['false'], claims_of(made_false(case)), 'seeds' in case,
                       '%s: the false variant of %s' % (path, case['name']))
    if 'seeds' in case:
        seeds_checked(case, path)
    if case.get('slots', 'all') != 'all':
        die('%s: the case %s states slots = "%s", and the 1 value is "all"' % (path, case['name'], case['slots']))
    if 'reads' in case:
        reads_checked(case, '%s: the case %s' % (path, case['name']))
    if case.get('process', PROCESS[0]) not in PROCESS:
        die('%s: the case %s states the process %s, and a process is %s'
            % (path, case['name'], case['process'], ', '.join(PROCESS)))
    if case.get('process') == 'script' and 'script' not in case and 'stdin' not in case:
        die('%s: the case %s states the process script, and it has no script and no stdin' % (path, case['name']))
    for named in (case.get('fail_parts'), case.get('false', {}).get('fail_parts')):
        if named is not None and (not named or any(name not in config.get('parts', {}) for name in named)):
            die('%s: the case %s states fail_parts %s, and each must name a part of the project'
                % (path, case['name'], ' '.join(named) or 'with no part'))
        if named is not None and 'sweep' not in case:
            die('%s: the case %s states fail_parts, and has no sweep: a place of fail names its file'
                % (path, case['name']))


def refuses(row):
    return row.get('in', '').split()[:1] == [REFUSE]


def case_needs_checked(case, path, calls, values, systems):
    where, root = '%s: the case %s' % (path, case['name']), Path(values['root'])
    for call in case.get('sweep', []):
        if calls.get(call.split(':')[0], '') == '':
            die('%s sweeps %s, and [fail.calls] gives no result for it' % (where, call))
    if 'sweep' not in case and any(refuses(row) or refuses(row['false']) for row in case.get('rows', [])):
        die('%s has a row with %s, and it states no sweep, so no call can fail' % (where, REFUSE))
    for use in (case, made_false(case)):
        fail_checked(use, where, calls, root)
        hold_checked(use, where, calls, root)
    if set(case.get('needs', [])) - {*NEEDS}:
        die('%s: the case %s states needs %s, and each need is %s'
            % (path, case['name'], case.get('needs'), ', '.join(NEEDS)))
    if 'systems' in case and not (case['systems'] and set(case['systems']) <= systems):
        die('%s: the case %s states systems %s, and each must be a target or the system of one: %s'
            % (path, case['name'], case['systems'], ' '.join(sorted(systems))))


def faults_checked(faults, name, path):
    if not faults or len({one['name'] for one in faults if len(one) > 1}) < len(faults):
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
    if not inputs or len({one['in'] for one in inputs}) < len(inputs):
        die('%s: the row %s states a list of faults, and each fault is an input of its own' % (path, row.get('name')))
    return [dict(row, name='%s, by the fault %s' % (row.get('name'), one['in']), false=one) for one in inputs]


def each_fault(case, path):
    if 'rows' not in case:
        return faulted(case, path)
    return [dict(case, rows=[one for row in case['rows'] for one in row_faulted(row, path)])]


def first_fault(case, faults):
    if 'rows' in case:
        return dict(case, rows=[dict(row, false=row['false'][0]) if isinstance(row['false'], list) else row
                                for row in case['rows']])
    return dict(case, false=faults[0]['false']) if isinstance(case.get('false'), list) else case


def costs_checked(tables):
    every = [(path, case) for path, table in tables for case in table.get('case', [])]
    for path, case in every if any('cost' in case for _, case in every) else ():
        if len(case.get('cost', ())) != 2:
            die('%s: the case %s states no cost of 2 numbers: the seconds of its good form, and of its false variants'
                % (path, case['name']))


def read_cases(config, values, folder, broken=False):
    root, found, calls = Path(values['root']), [], failing_calls.failing_calls(config, values)
    systems = {*config['targets'], *(target.get('system') for target in config['targets'].values())}
    tables = case_tables(root, config)
    costs_checked(tables)
    for path, table in tables:
        cases = [dict(case, at=at) for at, case in enumerate(table.get('case', []))]
        every = [each_fault(case, path) for case in cases]
        for case in (case for faults in every for case in faults):
            case_checked(case, path, config)
            case_needs_checked(case, path, calls, values, systems)
        ruled(path, cases)
        found.append((Path(path).relative_to(folder).with_suffix('').as_posix(),
                      [case for faults in every for case in faults] if broken else
                      [first_fault(case, faults) for case, faults in zip(cases, every)]))
    return found


def main():
    config, values = ready(arguments(*OF_BUILD))
    groups = read_cases(config, values, config['test'].get('cases', 'tests/cases'))
    report([], sum(len(cases) for _, cases in groups), 'cases')
