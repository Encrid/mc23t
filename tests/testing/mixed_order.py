# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""mixed_order: the order of the cases, their number at the same time and the
mix of the rows change no result.

The rule draws cases and tables, and knows the result of each one. It then
divides them over files in another order, mixes the rows of the tables, and runs
them with another number of workers. Each run must give the same results.

pair     2 cases that use the same name of a file in {case}. Each must find no
         file at first.
left_files
         What these files hold after the run. A case empties its folder first, so
         2 cases with 1 folder leave only 1 of the 2 files, also if they never
         run at the same time.
mixed    A row that ends its program changes the rows after it, so only a table
         with no such row can be mixed.
with_red_row
         The first row is red and the last one is green. The order of its rows
         stays, so an answer of another row is always seen.
needing  A table whose second row has its right answer only after the first one.
         In the stated order each row is right, and the table must still be red.
"""
from pathlib import Path

from projects.claims import claim
from projects.drawn_cases import ACTS, SPEAKER, WHOLE, WORDS, drawn_case, drawn_table
from projects.languages import LANGUAGES
from projects.small_projects import HERE, draw_project
from projects.toml_text import toml_text

OWN, ANSWER = 'a case has a folder of its own', 'a row gets its own answer'
NEEDS = 'a row that needs an earlier one is red'
CLAIMS = OWN, ANSWER, NEEDS, 'the order of the cases changes no result'
FAULTS = {
    'all cases have 1 folder': (
        'testing/case_runs.py', "folder = Path(values['out']) / 'cases' / where",
        "folder = Path(values['out']) / 'cases' / where.partition('/')[0]", OWN),
    'the answers of the rows go to the wrong rows': (
        'testing/test_runner.py', "for row, (ok, how) in zip(case['rows'], found)]",
        "for row, (ok, how) in zip(case['rows'][::-1], found)]", ANSWER),
    'a table runs only in its stated order': (
        'testing/table_runs.py', 'forward[::-1])', 'forward)', NEEDS)}
TABLES, FILES, ORDERS = 3, 3, 2


def pair(draw):
    name = '{case}/%s.txt' % draw.word()
    return [{'name': word, 'run': ['{python}', '{root}/' + SPEAKER, 'show=' + name, 'make=%s=%s' % (name, word),
                                   'show=' + name],
             'claims': {'line': ['no file', 'shown ' + word]}, 'process': 'state',
             'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line no file'}}
            for word in (draw.word(), draw.word())]


def left_files(root, pairs):
    name = Path(pairs[0]['run'][2]).name
    return {path.read_text(encoding='utf-8') for path in (root / 'build').rglob(name)}


def needing(draw):
    names = [draw.word() for _ in range(2)]
    rows = [{'name': name, 'in': 'turn', 'claims': {'line': ['turn %d' % at]},
             'false': {'in': 'say=no', 'breaks': 'line turn %d' % at}} for at, name in enumerate(names, 1)]
    return {'name': draw.word(), 'run': ['{python}', '{root}/' + SPEAKER, 'rows', '0'], 'claims': {'status': 0},
            'rows': rows}, dict.fromkeys(names, [False])


def mixed(draw, case):
    rows = case.get('rows', [])
    ends = any(row['in'].endswith(('crash', 'end=0')) for row in rows)
    return {**case, 'rows': draw.order(rows)} if rows and not ends else case


def with_red_row(draw):
    case, wanted = drawn_table(draw, WHOLE)
    gone, red = case['rows'].pop()['name'], case['rows'][0]
    case['run'][-1] = '0'
    red.update(claims={'line': ['none']}, false={'in': red['in'], 'breaks': 'line none'})
    return case, {name: name != red['name'] for name in wanted if name != gone}


def placed(draw, cases, stated):
    files = {'tests/cases/drawn%d.toml' % at: [] for at in range(FILES)}
    for case in draw.order(cases):
        files[draw.pick(files)].append(mixed(draw, case))
    files[draw.pick(files)] += draw.order(stated)
    return tuple((name, toml_text({'case': held})) for name, held in files.items() if held)


def results(said, wanted):
    found = {}
    for name, _, how in (line.partition(': ') for line in said.lines()):
        if name in wanted:
            found.setdefault(name, []).append(how == 'as written')
    return found


def holds(draw, world):
    project = draw_project(draw.inner('project'), languages=draw.some(LANGUAGES, 1)[:1])
    drawn = [drawn_case(draw, act) for act in ACTS] + [drawn_table(draw) for _ in range(TABLES)]
    pairs, (table, rows), (state, needs) = pair(draw), with_red_row(draw), needing(draw)
    cases, stated = [case for case, _ in drawn], [*pairs, table, state]
    wanted = {name: [green] for _, mine in drawn for name, green in mine.items()}
    wanted.update({case['name']: [True] for case in pairs} | {name: [green] for name, green in rows.items()})
    own = {**{case['name']: OWN for case in pairs}, **dict.fromkeys(rows, ANSWER), **dict.fromkeys(needs, NEEDS)}
    wanted.update(needs)
    more = ((SPEAKER, (HERE / 'tests' / 'projects' / 'speaker.py').read_text(encoding='utf-8')), (WORDS, 'the words'))
    for workers in (1, 2 + draw.below(5), 2 + draw.below(5))[:1 + ORDERS]:
        root = world.folder('project', project.changed(more=(*placed(draw, cases, stated), *more)))
        said = world.run(root, 'test', '--workers', str(workers))
        found = results(said, wanted)
        kept = left_files(root, pairs)
        claim(kept == {case['name'] for case in pairs}, '%s: after the run, the files hold %s: %s' % (
            OWN, sorted(kept), said.text[-900:]))
        wrong = {name: found.get(name) for name, good in wanted.items() if found.get(name) != good}
        claim(not wrong, *('%s: not %s with %d workers: %s\n%s' % (
            own.get(name, CLAIMS[-1]), name, workers, how, said.text[-3000:]) for name, how in wrong.items()))
    return repr(sorted(wanted.items()))
