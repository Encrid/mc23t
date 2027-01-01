# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""cases_alone: a case that runs alone gives the same result as in the full run.

The rule draws cases and tables, and knows the result of each one. It chooses
some of them by name, and also some rows of a table. The run must give their
results, and those of no other case. A case that starts a built program runs in
an empty folder, so the run must build what the case needs.

chosen   A row that ends its program changes the rows after it, so a row runs
         alone only if its table has no such row.
only_tested
         A run always builds a program that the project ships. So the program
         here is only for the tests, and the run must see that the case needs
         it.
grouped  A project with a part for each program. A folder of cases has the name
         of a part and 1 letter more, so a part is not found by the start of its
         name. `--group` and `--part` must run their own cases and no others.
"""
import tomllib

from projects.claims import claim
from projects.drawn_cases import ACTS, SPEAKER, WHOLE, WORDS, drawn_case, drawn_table, line_said
from projects.languages import LANGUAGES
from projects.small_projects import HERE, draw_project, files_of, only_tested
from projects.toml_text import toml_text
from testing.mixed_order import results

EMPTY, SAME = 'a case runs alone in an empty folder', 'a case alone has its result of the full run'
GROUP, PART = 'a group runs its own cases', 'a part runs its own cases'
CLAIMS = EMPTY, SAME, GROUP, PART
FAULTS = {
    'a run of 1 case builds nothing for it': (
        'testing/test.py', 'needed_only(config, values, cases_of(config, values, args), True)',
        'needed_only(config, values, [], True)', EMPTY),
    'a row alone runs its whole table': (
        'testing/cases.py', 'return dict(case, rows=rows, **{NARROWED: True}) if rows else None',
        'return case if rows else None', SAME),
    'a chosen group runs each group': (
        'testing/cases.py', 'if group in args.group]', 'if group in dict(groups)]', GROUP),
    'a part is found by the start of its name': (
        'core/settings.py', "return path == folder or path.startswith(folder + '/')", 'return path.startswith(folder)',
        PART)}
ONCE, TABLES, ARTIFACTS = 3, 2, '.toolchain/config/artifacts.toml'
SPOKEN = (HERE / 'tests' / 'projects' / 'speaker.py').read_text(encoding='utf-8')


def chosen(draw, drawn):
    singles, rows = [], []
    for case, mine in drawn:
        ends = any(row['in'].endswith(('crash', 'end=0')) for row in case.get('rows', []))
        if 'rows' in case and not ends:
            rows += [list(mine)]
        elif 'rows' not in case:
            singles += [[case['name']]]
    return draw.order(singles)[:ONCE] + [[draw.pick(names)] for names in rows]


def grouped(draw, world):
    project, groups, parts = draw_project(draw.inner('parts'), least=2), {}, {}
    table = tomllib.loads(files_of(project)[ARTIFACTS])
    for program in project.programs:
        parts[draw.word()] = {'name': program.name, 'folder': program.name, 'uses': [], 'third_party': []}
        for folder in (program.name, program.name + 's'):
            groups.update({'%s/%s' % (folder, draw.word()): [drawn_case(draw, line_said) for _ in range(2)]
                           for _ in range(1 + draw.below(2))})
    for row in table['artifact']:
        row['part'] = next(part for part, one in parts.items() if one['name'] == row['name'])
    root = world.folder('grouped', project.changed(more=(
        (ARTIFACTS, toml_text({'parts': parts, **table})), (SPEAKER, SPOKEN), (WORDS, 'the words'),
        *(('tests/cases/%s.toml' % group, toml_text({'case': [case for case, _ in cases]}))
          for group, cases in groups.items()))))
    every = {name: [green] for cases in groups.values() for _, mine in cases for name, green in mine.items()}
    part, some = draw.pick(parts), draw.order(groups)[:2]
    mine = [group for group in groups if group.startswith(parts[part]['folder'] + '/')]
    for name, words, chosen_ones in ((GROUP, [word for group in some for word in ('--group', group)], some),
                                     (PART, ['--part', part], mine)):
        said = world.run(root, 'test', *words)
        right = {name: every[name] for group in chosen_ones for _, held in groups[group] for name in held}
        found = results(said, every)
        claim(found == right, '%s: %s gives %s, and not %s: %s' % (name, words, found, right, said.text[-2000:]))
    return sorted(right.items())


def picked(draw, world):
    project = draw_project(draw.inner('project'), languages=draw.some(LANGUAGES, 1)[:1])
    drawn = [drawn_case(draw, act) for act in ACTS] + [drawn_table(draw, WHOLE)]
    drawn += [drawn_table(draw) for _ in range(TABLES)]
    wanted = {name: [green] for _, mine in drawn for name, green in mine.items()}
    root = world.folder('project', project.changed(more=(
        ('tests/cases/drawn.toml', toml_text({'case': [case for case, _ in drawn]})), (WORDS, 'the words'),
        (SPEAKER, SPOKEN))))
    whole = results(world.run(root, 'test', '--group', 'drawn'), wanted)
    picks = chosen(draw, drawn)
    for names in picks:
        said = world.run(root, 'test', *(word for name in names for word in ('-k', name)))
        found, right = results(said, wanted), {name: whole.get(name) for name in names}
        claim(found == right, '%s: %s gives %s, and not %s: %s' % (
            SAME, names, found, right, said.text[-2000:]))
    return picks, sorted(whole.items())


def alone(draw, world):
    project = draw_project(draw.inner('alone'), least=len(LANGUAGES))
    for at, program in enumerate(draw.order(project.programs)[:2] + [
            one for one in project.programs if one.language == 'c']):
        said = world.run(world.folder('alone%d' % at, only_tested(project, [program.name])), 'test', '-k', program.name)
        claim(said.status == 0, '%s: not %s: %s' % (
            EMPTY, program.name, said.text[-2000:]))


def holds(draw, world):
    return repr([part(draw.inner(part.__name__), world) for part, claims in (
        (picked, (SAME,)), (alone, (EMPTY,)), (grouped, (GROUP, PART))) if world.aimed in ('', *claims)])
