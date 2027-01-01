# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""cases chooses the cases of a run, and what each one needs.

flipped_of      Gives the false input to some rows of a table, and the true one
                to the others.
masks_of        The bits of the number of a row decide in which runs it is
                false. So 2 rows differ in 1 run or more.
had             Tells if the machine has what a case needs. The output names
                each case that it leaves out.
needed_only     A test program that no chosen case names is not built. A case
                that names a folder, or {out}, needs each output in it. A
                program can open a library whose name no case has, so each
                library is built. A program of each language is a program,
                whatever the end of its name is.
counted_modules  A module writes no file, so only the cases that name it can
                tell that it ran. Its kind links the area of the counts, and
                an archive that it links can have its files.
left_out_told   A program can open an output by a name in its code, and no tool
                sees that. So the case must name it.
ready_cases     Leaves out a case for another system, or one that needs what
                this machine lacks.
groups_here     A gate names the same groups on each machine. A group with no
                case for this one is told, and is no fault. A name that no
                file of cases has is one.
cases_shared    A share is for a machine that fetch made ready for it. So a
                case that needs LLVM stops the run there, if LLVM is not there.
                To leave it out would prove nothing, and the run would be good.
                Each false variant has the place of its case, so it is in the
                same share. A case for another system stays in the share, since
                it can read the files of that target.
left_told       The last lines of a run name each case that did not run. At the
                start nobody would read them, and such a case proves nothing.
                Only the look for this machine names them. A look with `reads`
                is for another target.
"""
import re
from pathlib import Path

from building.code_of_others import packed_in
from building.project_parts import artifacts, is_kind
from building.step_inputs import output_of
from core.report import die
from core.settings import in_part, part_of, tools_table
from core.shares import llvm_needed, cases_of_share
from core.variables import expand, strings
from fetching.pins import pin_found
from instrumenting.branch_places import AREA_FILE
from testing.case_files import made_false, read_cases
from testing.case_seeds import NARROWED

ENDS = {row['exe'] for row in tools_table()['targets'].values()}


def run_of(case, broken):
    if broken:
        return made_false(case)
    rows = [{key: value for key, value in row.items() if key != 'false'} for row in case.get('rows', [])]
    return dict({key: value for key, value in case.items() if key != 'false'}, **{'rows': rows} if rows else {})


def flipped_of(broken, at):
    return at in broken if isinstance(broken, frozenset) else bool(broken)


def typed_rows(use, broken, order, values):
    rows = [use['rows'][at]['false'] if flipped_of(broken, at) else use['rows'][at] for at in order]
    return ''.join(expand(row['in'], values) + '\n' for row in rows)


LEFT = 'the outputs that no chosen case names'
PARTED = re.compile(r'''[\s'",\[\]]+''')
GIVEN, LEFT_OUT = {'masks': None, 'seeds': None}, {}


def masks_of():
    need_masks()
    return stated_masks()


def need_masks():
    masks = stated_masks()
    if isinstance(masks, bool) or not isinstance(masks, int) or not 1 <= masks <= 16:
        die('--masks is a count from 1 to 16, or all')


def stated_masks():
    masks = GIVEN['masks'] or 1
    if masks == 'all':
        return 16
    return int(masks) if isinstance(masks, str) and masks.isdigit() else masks


def ready_cases(config, values, group, cases, told):
    here = {values.get('system'), values.get('target')}
    mine = [case for case in cases if 'systems' not in case or here & set(case['systems'])]
    if len(mine) < len(cases):
        told[group, 0] = '%s: %d cases for another system: %s' % (
            group, len(cases) - len(mine), ', '.join(case['name'] for case in cases if case not in mine))
    ready = [case for case in mine if all(had(config, values, need) for need in case.get('needs', []))]
    if len(ready) < len(mine):
        told[group, 1] = '%s: %d cases need what this machine lacks: %s' % (
            group, len(mine) - len(ready), ', '.join(
                '%s (%s)' % (case['name'], ' '.join(case['needs'])) for case in mine if case not in ready))
    return ready


def left_told():
    for line in LEFT_OUT.values():
        print('did not run: ' + line, flush=True)


def groups_of(config, values, broken=False, reads=False):
    told = {} if reads else LEFT_OUT
    found = [(group, ready_cases(config, values, group, [case for case in cases if 'reads' in case or not reads], told))
             for group, cases in read_cases(config, values, config['test'].get('cases', 'tests/cases'), broken)]
    return [(group, cases) for group, cases in found if cases]


def groups_here(config, values, names, broken):
    here = {group for group, _ in groups_of(config, values, broken)}
    known = here | {group for group, _ in LEFT_OUT}
    for name in names:
        if name not in known:
            die('no case group %s' % name)
    return [name for name in names if name in here]


def groups_shared(config, values, shared, broken):
    return sorted(group for group, cases in groups_of(config, values, broken)
                  if any((group, case['at']) in shared for case in cases))


def cases_shared(config, values, share):
    cases = cases_of_share(Path(values['root']), config, share)
    if llvm_needed(config, values['home'], cases) and not pin_found(config, 'llvm'):
        die('the share %s has a case that needs LLVM, and it is not there: run fetch with --share %s' % (share, share))
    return {(group, at) for group, at, _ in cases}


def had(config, values, need):
    found = pin_found(config, 'llvm')
    home = config['targets'].get(values.get('home'), {})
    return bool(found) and (need == 'llvm' or bool(home.get('sanitize')))


def narrowed(case, texts):
    if any(text in case['name'] for text in texts):
        return case
    rows = [row for row in case.get('rows', []) if any(text in row['name'] for text in texts)]
    return dict(case, rows=rows, **{NARROWED: True}) if rows else None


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
    if args.shared:
        groups = [(group, [case for case in cases if (group, case['at']) in args.shared]) for group, cases in groups]
    return chosen(groups, args.k) if args.k else groups


def stem(text):
    name = text.replace(chr(92), '/').rsplit('/', 1)[-1].replace('{exe}', '')
    return next((name.removesuffix(end) for end in ENDS if end and name.endswith(end)), name)


def stems(text):
    parts = [part for part in PARTED.split(text) if part] if '{out}/' in text else []
    return list(dict.fromkeys([stem(text)] + [stem(part) for part in parts]))


def named_folders(text):
    parts = [part.split('{out}', 1)[1] for part in PARTED.split(text) if '{out}' in part]
    return [re.split(r'[*?{]', part.lstrip('/'))[0] for part in parts if part[:1] in ('', '/')]


def held_in_folders(uses, places):
    named = {folder.rstrip('/') for text in strings(uses) for folder in named_folders(text)}
    return [artifact for place, artifact in places
            if any(not folder or (place + '/').startswith(folder + '/') for folder in named)]


def needed_only(config, values, uses, shipped=False):
    named, order, places = {}, [], []
    for artifact in artifacts(config):
        mine, output = output_of(config, values, artifact)
        for name in dict.fromkeys([stem(output.name), mine['name']]):
            named.setdefault(name, []).append(artifact)
        places.append((output.relative_to(values['out']).as_posix(), artifact))
        linked = is_kind(artifact, 'program') or config['kinds'][artifact['kind']].get('output', '').endswith(
            ('{exe}', '.a'))
        order.append((artifact, artifact.get('demand') or linked and (artifact.get('test') or not shipped)))
    kept, seen, waiting = set(), set(), [name for text in strings(uses) for name in stems(text)]
    todo = [artifact for artifact, droppable in order if not droppable] + held_in_folders(uses, places)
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


def counted_modules(config, values, counting, cases):
    found = []
    named = [{name for text in strings(run_of(case, False)) for name in stems(text)} for case in cases]
    for artifact in artifacts(config):
        if not any(AREA_FILE in text for text in strings(config['kinds'][artifact['kind']])):
            continue
        mine, output = output_of(config, values, artifact)
        alone = dict(config, module={}, modules=[], artifact=[dict(artifact, variants=[], test=False)])
        own = {path for *_, whole in packed_in(config, alone, values) for path in whole['sources']} & {*counting}
        users = [at for at, names in enumerate(named) if names & {stem(output.name), mine['name']}]
        found += [(mine['name'], own, users)] if own and users else []
    return found


def unbuilt(config, values, needed):
    outputs = [{output_of(whole, values, artifact)[1] for artifact in artifacts(whole)} for whole in (config, needed)]
    return sorted(output.relative_to(values['out']).as_posix() for output in outputs[0] - outputs[1])


def left_out_told(values, ends):
    said = '\n'.join(text for _, text in ends)
    found = [place for place in values.get(LEFT, []) if re.search(r'(?<![\w-])%s(?![\w-])' % re.escape(
        Path(place).stem), said)]
    return ''.join('; the output names %s, which this run did not build, since no chosen case names it: '
                   'write {out}/%s into the case' % (Path(place).name, place) for place in found)


def cases_of(config, values, args):
    groups = groups_of(config, values, args.broken)
    return [case if args.built or args.broken else run_of(case, False)
            for _, cases in (chosen_groups(config, groups, args) if groups else []) for case in cases]
