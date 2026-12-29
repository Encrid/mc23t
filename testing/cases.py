# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""cases reads the files of the cases, and stops at each case that cannot prove
what it claims.

made_false      Gives the false variant: the case with 1 part made wrong. The
                claims must then be false.
flipped_of      Gives the false input to some rows of a table, and the true one
                to the others.
masks_of        The bits of the number of a row decide in which runs it is
                false. So 2 rows differ in 1 run or more.
had             Tells if the machine has what a case needs. The output names
                each case that it leaves out.
ready_cases     Leaves out a case for another system, and writes its name.
"""
import os
import re
import tomllib
from pathlib import Path

from building import fetch
from building.project_parts import artifacts
from building.step_inputs import output_of
from core.files import files, own_places
from core.report import die, known
from core.settings import in_part, part_of
from core.variables import expand
from testing import failing_calls, process_signals

NEEDS = ('llvm', 'sanitize')
SANITIZED = 'x86_64-linux-gnu'


def expanded_hold(hold, values):
    return dict(hold, **{key: expand(hold[key], values) for key in ('file', 'call', 'until') if isinstance(hold[key],
                                                                                                           str)})


def hold_text(hold, values):
    return ' hold@%(file)s@%(call)s=%(at)d until@%(until)s=1 @times=%(times)d' % expanded_hold(hold,
                                                                                               values) if hold else ''


def hold_checked(hold, name, path, calls, values):
    if not isinstance(hold, dict) or set(hold) != {'file', 'call', 'at', 'until', 'times'}:
        die('%s: the case %s states hold, and a hold has exactly the keys file, call, at, until and times' % (path,
                                                                                                              name))
    hold, root = expanded_hold(hold, values), Path(values['root'])
    for key in ('call', 'until'):
        if hold[key] not in calls:
            die('%s: the case %s holds at %s %s, and [fail.calls] does not list it'
                % (path, name, key, hold[key]))
    if not (isinstance(hold['file'], str) and hold['file'].endswith('.c') and ' ' not in hold['file']
            and (root / hold['file']).is_file()):
        die('%s: the case %s holds in %s, and the file of a hold is a C file of the project' % (path, name,
                                                                                                hold['file']))
    for key in ('at', 'times'):
        if not (isinstance(hold[key], int) and not isinstance(hold[key], bool) and hold[key] >= 1):
            die('%s: the case %s states the hold %s %s, and it is a count of 1 or more' % (path, name, key, hold[key]))


def made_false(case):
    false = case.get('false', {})
    merged = dict(case, **false)
    for key in ('files', 'folders'):
        merged[key] = dict(case.get(key, {}), **false.get(key, {}))
    return merged


def run_of(case, broken):
    if broken:
        return made_false(case)
    rows = [{key: value for key, value in row.items() if key != 'false'} for row in case.get('rows', [])]
    return dict({key: value for key, value in case.items() if key != 'false'}, **{'rows': rows} if rows else {})


def flipped_of(broken, at):
    return at in broken if isinstance(broken, frozenset) else bool(broken)


def typed_rows(use, broken, order, values):
    return ''.join(expand(use['rows'][at]['false' if flipped_of(broken, at) else 'in'], values) + '\n'
                   for at in order)


OUTPUTS, PARTED = 'outputs.txt', re.compile(r'''[\s'",\[\]]+''')
GIVEN = {'masks': None, 'seeds': None}
TOP = 1 << 63
SEED = re.compile(r'^seed (\d+): ', re.M)


def masks_of(config):
    masks = GIVEN['masks'] or config.get('test', {}).get('masks', 1)
    if masks == 'all':
        return 16
    if isinstance(masks, str) and masks.isdigit():
        masks = int(masks)
    if isinstance(masks, bool) or not isinstance(masks, int) or not 1 <= masks <= 16:
        die('[test] masks and --masks are a count from 1 to 16, or all')
    return masks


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


PROCESS = ('status', 'signal', 'helper', 'command', 'state', 'script')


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
        sides = [side for side, _ in failing_calls.named_results(call, calls[call])]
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


def ready_cases(config, values, group, cases):
    mine = [case for case in cases if values.get('system') in case.get('systems', [values.get('system')])]
    if len(mine) < len(cases):
        print('%s: %d cases for another system: %s' % (group, len(cases) - len(mine),
                                                       ', '.join(case['name'] for case in cases if case not in mine)))
    ready = [case for case in mine if all(had(config, values, need) for need in case.get('needs', []))]
    if len(ready) < len(mine):
        print('%s: %d cases need what this machine lacks: %s' % (group, len(mine) - len(ready), ', '.join(
            '%s (%s)' % (case['name'], ' '.join(case['needs'])) for case in mine if case not in ready)))
    return ready


def groups_of(config, values, folder):
    root, found, calls = Path(values['root']), [], failing_calls.failing_calls(config, values)
    systems = {target.get('system') for target in config['targets'].values()}
    own_places(root, [folder + '/**/*.toml'])
    for path in files(root, [folder + '/**/*.toml']):
        cases = tomllib.loads((root / path).read_text(encoding='utf-8')).get('case', [])
        for case in cases:
            case_checked(case, path, config)
            case_needs_checked(case, path, calls, values, systems)
        if config.get('test', {}).get('tables'):
            ruled(path, cases)
        group = Path(path).relative_to(folder).with_suffix('').as_posix()
        found.append((group, ready_cases(config, values, group, cases)))
    return [(group, cases) for group, cases in found if cases]


def had(config, values, need):
    found = 'llvm' in config and fetch.llvm_found(config['llvm'])
    return bool(found) and (need == 'llvm' or values.get('home') == SANITIZED)


def narrowed(case, texts):
    if any(text in case['name'] for text in texts):
        return case
    rows = [row for row in case.get('rows', []) if any(text in row['name'] for text in texts)]
    return dict(case, rows=rows) if rows else None


def chosen(groups, texts):
    for text in texts:
        if not any(narrowed(case, [text]) for _, cases in groups for case in cases):
            die('no case has %s in its name' % text)
    found = [(group, [one for one in (narrowed(case, texts) for case in cases) if one]) for group, cases in groups]
    return [(group, cases) for group, cases in found if cases]


def part_of_group(config, group):
    found = part_of(config, group)
    return ' %s ' % found if found else False


def chosen_groups(config, groups, args):
    if args.part:
        folders = [config['parts'][part]['folder'] for part in args.part]
        groups = [(group, cases) for group, cases in groups if any(in_part(group,
                                                                                  folder) for folder in folders)] \
            or die('no case group is in the parts %s' % ' '.join(args.part))
    if args.group:
        missing = [name for name in args.group if name not in dict(groups)]
        if missing:
            die('no case group %s' % missing[0])
        groups = [(group, cases) for group, cases in groups if group in args.group]
    return chosen(groups, args.k) if args.k else groups


def strings(item):
    if isinstance(item, str):
        return [item]
    if isinstance(item, dict):
        return [text for value in item.values() for text in strings(value)]
    return [text for value in item for text in strings(value)] if isinstance(item, list) else []


def stem(text):
    name = text.replace(chr(92), '/').rsplit('/', 1)[-1].replace('{exe}', '')
    return name[:-4] if name.endswith('.exe') else name


def stems(text):
    parts = [part for part in PARTED.split(text) if part] if '{out}/' in text else []
    return list(dict.fromkeys([stem(text)] + [stem(part) for part in parts]))


def needed_only(config, values, uses, shipped=False):
    named, order = {}, []
    for artifact in artifacts(config):
        mine, output = output_of(config, values, artifact)
        for name in dict.fromkeys([stem(output.name), mine['name']]):
            named.setdefault(name, []).append(artifact)
        program = config['kinds'][artifact['kind']].get('output', '').endswith('{exe}')
        order.append((artifact, program and (artifact.get('test') or not shipped)))
    kept, seen, waiting = set(), set(), [name for text in strings(uses) for name in stems(text)]
    todo = [artifact for artifact, droppable in order if not droppable]
    while todo or waiting:
        if waiting:
            name = waiting.pop()
            todo += [] if name in seen else named.get(name, [])
            seen.add(name)
            continue
        artifact = todo.pop()
        if id(artifact) not in kept:
            kept.add(id(artifact))
            waiting += [name for text in strings({key: value for key, value in artifact.items() if key != 'name'})
                        for name in stems(text)]
    return dict(config, module={}, modules=[],
                artifact=[dict(artifact, variants=[]) for artifact, _ in order if id(artifact) in kept])


def cases_of(config, values, args):
    groups = groups_of(config, values, config.get('test', {}).get('cases', 'tests/cases'))
    return [run_of(case, args.broken) for _, cases in (chosen_groups(config, groups, args) if groups else [])
            for case in cases]


def cased(path):
    return os.path.normcase(os.path.abspath(path))
