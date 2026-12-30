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
"""
from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import HERE, draw_project, only_tested
from projects.toml_text import toml_text
from testing.judged_cases import ACTS, SPEAKER, WHOLE, WORDS, drawn_case, drawn_table
from testing.mixed_order import results

EMPTY, SAME = 'a case runs alone in an empty folder', 'a case alone has its result of the full run'
CLAIMS = EMPTY, SAME
FAULTS = {
    'a run of 1 case builds nothing for it': (
        'testing/test.py', 'needed_only(config, values, cases_of(config, values, args), True)',
        'needed_only(config, values, [], True)', EMPTY),
    'a row alone runs its whole table': (
        'testing/cases.py', 'return dict(case, rows=rows, **{NARROWED: True}) if rows else None',
        'return case if rows else None', SAME)}
ONCE, TABLES = 3, 2


def chosen(draw, drawn):
    singles, rows = [], []
    for case, mine in drawn:
        ends = any(row['in'].endswith(('crash', 'end=0')) for row in case.get('rows', []))
        if 'rows' in case and not ends:
            rows += [list(mine)]
        elif 'rows' not in case:
            singles += [[case['name']]]
    return draw.order(singles)[:ONCE] + [[draw.pick(names)] for names in rows]


def holds(draw, world):
    project = draw_project(draw.inner('project'), least=len(LANGUAGES))
    drawn = [drawn_case(draw, act) for act in ACTS] + [drawn_table(draw, WHOLE)]
    drawn += [drawn_table(draw) for _ in range(TABLES)]
    wanted = {name: [green] for _, mine in drawn for name, green in mine.items()}
    root = world.folder('project', project.changed(more=(
        ('tests/cases/drawn.toml', toml_text({'case': [case for case, _ in drawn]})), (WORDS, 'the words'),
        (SPEAKER, (HERE / 'tests' / 'projects' / 'speaker.py').read_text(encoding='utf-8')))))
    whole = results(world.run(root, 'test', '--group', 'drawn'), wanted)
    picks = chosen(draw, drawn)
    for names in picks:
        said = world.run(root, 'test', *(word for name in names for word in ('-k', name)))
        found, right = results(said, wanted), {name: whole.get(name) for name in names}
        claim(found == right, '%s: %s gives %s, and not %s: %s' % (
            SAME, names, found, right, said.text[-2000:]))
    for at, program in enumerate(draw.order(project.programs)[:2] + [
            one for one in project.programs if one.language == 'c']):
        said = world.run(world.folder('alone%d' % at, only_tested(project, [program.name])), 'test', '-k', program.name)
        claim(said.status == 0, '%s: not %s: %s' % (
            EMPTY, program.name, said.text[-2000:]))
    return repr((picks, sorted(whole.items())))
