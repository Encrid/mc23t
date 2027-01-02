# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""false_variants: a false variant counts only if the true one passes with the
same files, and the claim that it names is what fails.

The rule draws cases, and for each one a way in which the false variant ends. Only
the first ways are right. `test --break` must name exactly the others.

WAYS     What the false variant does. Each gives the acts, the claim that it
         names, and if it counts.
absent   The true variant shows a file that is not there, so it is red. Its false
         variant then fails for the same reason, and proves nothing.
placed   The case places a file that is in no folder of the tests. A new text
         of it makes the true variant red.
         The same files with other tools are judged again too.
CASES    So many cases for each way, so each seed has each of them.
again    A case with seeds tells in a file each time that its true variant runs.
         `test` runs it, and a green run counts for --break with the same words.
         1 of 2 seeds does this with each share of 2, as CI does. A red run and
         one with other seeds do not count for it. What the program shows is
         outside of the project, so the tools do not see that it changed. An
         output has no claim here: it changes only with a source or a tool, and
         the build puts the right one back.
"""
import tomllib

from projects.claims import claim, need_refusal
from projects.drawn_cases import SPEAKER, WORDS
from projects.languages import LANGUAGES
from projects.put_files import put_text
from projects.small_projects import HERE, draw_project, files_of
from projects.toml_text import toml_text

JUDGED = 'other tools make the true variant run again'
KEPT = 'a true variant that passed in test does not run again'
RED, SEEDS = 'a true variant that failed in test runs again', 'a pass with other seeds does not count'
TRUES, MAIN = 'testing/true_variants.py', 'tests/cases/main.toml'
SHARES = ('--share', '1/2'), ('--share', '2/2')
FAULTS = {
    'a false variant that breaks another claim counts': (
        'testing/claims.py', 'if named and named[0] in false or not named and', 'if named or', 'another claim counts'),
    'a false variant counts if the true one is red': (
        'testing/test_runner.py', 'void = broken and is_alone(case) and', 'void = False and',
        'a red true variant counts'),
    'a false variant with a crash counts': (
        'testing/claims.py', 'why = broken and absent(ends) or crash_of(run)', 'why = broken and absent(ends)',
        'a crash counts'),
    'a false variant that does not know its input counts': (
        'testing/claims.py', 'why = broken and not held and unproved(', 'why = False and unproved(',
        'the status 2 counts'),
    'only the tests and the tools count as files of a case': (
        'testing/true_variants.py', 'for path in files_listed(root)]',
        "for path in files_listed(root) if path.startswith(('tests/', 'tools/'))]",
        'a changed file that a case places makes its true variant run again'),
    'a true variant passed with the tools of before': (
        'testing/true_variants.py', "{TOOLS: code_mark('testing')}", '{}', JUDGED),
    'the stated seeds make another case of it': (TRUES, "key not in ('name', STATED)", "key != 'name'", KEPT),
    'the seeds are no part of the case': (TRUES, "('name', STATED)", "('name', STATED, 'seeds')", SEEDS),
    'a true variant that failed counts as one that passed': (TRUES, 'if passed:', 'if True:', RED)}
CASES = 2


def lines(draw, word, other):
    return ['say=' + other, 'say=' + draw.word(), 'end=0'], word, True


def status(draw, word, other):
    return ['say=' + word, 'say=' + other, 'end=%d' % (3 + draw.below(9))], 'status', True


def both(draw, word, other):
    return ['say=' + draw.word(), 'end=1'], draw.pick(('status', word, other)), True


def nothing(draw, word, other):
    return ['say=' + word, 'say=' + other, 'say=' + draw.word(), 'end=0'], draw.pick(('status', word)), False


def another(draw, word, other):
    return ['say=' + word, 'end=0'], word, False


def crash(draw, word, other):
    return ['say=' + other, 'crash'], word, False


def refusal(draw, word, other):
    return ['say=' + other, 'say=runtime error: ' + draw.word(), 'end=0'], word, False


def no_input(draw, word, other):
    return ['say=' + other, 'end=2'], word, False


def no_program(draw, word, other):
    return [], word, False


def absent(draw, word, other):
    return ['say=' + other, 'end=0'], word, False


WAYS = {lines: 'the lines do not count', status: 'the status does not count', both: '2 claims do not count',
        nothing: 'a variant with no change counts', another: 'another claim counts', crash: 'a crash counts',
        refusal: 'a refusal counts', no_input: 'the status 2 counts', no_program: 'no program counts',
        absent: 'a red true variant counts'}


PLACED = 'a changed file that a case places makes its true variant run again'
AGAIN = RED, KEPT, SEEDS
CLAIMS = *WAYS.values(), PLACED, JUDGED, *AGAIN, 'the run of false variants ends with 1'


def drawn(draw, way):
    word, other = draw.word(), draw.word()
    acts, breaks, counts = way(draw, word, other)
    first = ['show={case}/none.txt', 'end=1'] if way is absent else ['say=' + word, 'say=' + other]
    script = SPEAKER if acts else 'tests/none.py'
    return {'name': draw.word(), 'run': ['{python}', '{root}/' + SPEAKER, *first],
            'claims': {'status': 0, 'line': [word, other]}, 'process': 'status',
            'false': {'run': ['{python}', '{root}/' + script, *acts], 'breaks': breaks}}, counts


def shown(name, word, path):
    return {'name': name, 'run': ['{python}', '{root}/' + SPEAKER, 'show={case}/held/%s' % path.rpartition('/')[2],
        'end=0'],
            'folders': {'{case}/held': [path]}, 'process': 'status', 'claims': {'status': 0, 'line': ['shown ' + word]},
            'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}}


def judged(draw, world, project, speaker):
    name, word, path = draw.word(), draw.word(), 'data/%s.txt' % draw.word()
    root = world.folder('judged', project.changed(more=((SPEAKER, speaker), (path, word), (
        'tests/cases/judged.toml', toml_text({'case': [shown(name, word, path)]})))))
    tools = world.tools.copied(world.place / 'judges')
    said = tools.run(root, 'test', '--group', 'judged', '--break')
    claim(said.status == 0, '%s: with the same tools: %d: %s' % (JUDGED, said.status, said.text[-1500:]))
    tools.put_change('testing/claims.py', "|runtime error:'", "|runtime error:|shown %s'" % word)
    need_refusal(tools.run(root, 'test', '--group', 'judged', '--break'), JUDGED, name,
                 'proves no claim, since the true variant fails too: ')


def placed(draw, world, project, speaker):
    name, word, path = draw.word(), draw.word(), 'data/%s.txt' % draw.word()
    case = shown(name, word, path)
    for text in (word, draw.word() + ' of it'):
        root = world.folder('placed', project.changed(more=(
            (SPEAKER, speaker), (path, text), ('tests/cases/placed.toml', toml_text({'case': [case]})))))
        said = world.run(root, 'test', '--group', 'placed', '--break')
        if text == word:
            claim(said.status == 0, '%s: %s holds %s: %d: %s' % (PLACED, path, text, said.status, said.text[-1500:]))
        else:
            need_refusal(said, PLACED, name, 'proves no claim, since the true variant fails too: ')


def told_each(draw, word, place):
    first = '{python}', '{root}/' + SPEAKER, 'seeds={seeds}'
    return {'name': draw.word(), 'run': [*first, 'add=%s' % (place / 'heard.txt'), 'show=%s' % (place / 'shown.txt'),
                                         'end=0'],
            'seeds': draw.order(range(1, 9))[:2], 'cost': [1, 1], 'claims': {'status': 0, 'line': ['shown ' + word]},
            'false': [{'name': draw.word(), 'run': [*first, 'say=' + draw.word(), 'end=0'], 'breaks': 'line'}
                      for _ in range(2)]}


def again(draw, world, project, speaker):
    word, place = draw.word(), world.place.resolve()
    cases = [{**case, 'cost': [1, 1]} for case in tomllib.loads(files_of(project)[MAIN])['case']]
    root = world.folder('again', project.changed(more=(
        (SPEAKER, speaker), (MAIN, toml_text({'code': ['src/*/*'], 'case': cases})),
        ('tests/cases/told.toml', toml_text({'case': [told_each(draw, word, place)]})))))

    def need_runs(name, runs, first=(), words=(), red=False):
        put_text(place / 'shown.txt', draw.word() + ' of it' if red else word)
        for more in ((*first, *words), (*words, '--break')):
            (place / 'heard.txt').unlink(missing_ok=True)
            said = world.run(root, 'test', *more)
            claim(said.status == red, '%s: %s: %d: %s' % (name, ' '.join(more), said.status, said.text[-1500:]))
        claim((place / 'heard.txt').is_file() == runs, '%s: with %s: %s' % (name, ' '.join(words), said.text[-1500:]))

    if world.aimed in ('', RED):
        need_runs(RED, True, red=True)
    for words in draw.order(SHARES if int(draw.seed) % 2 else [()]) if world.aimed in ('', KEPT) else ():
        need_runs(KEPT, False, words=words)
    if world.aimed in ('', SEEDS):
        put_text(root / 'readme.md', '# %s\n' % draw.word())
        need_runs(SEEDS, True, first=('--seeds', str(1 + draw.below(4))))


def holds(draw, world):
    project = draw_project(draw.inner('project'), languages=draw.some(LANGUAGES, 1)[:1])
    speaker = (HERE / 'tests' / 'projects' / 'speaker.py').read_text(encoding='utf-8')
    if world.aimed in ('', JUDGED):
        judged(draw.inner('judged'), world, project, speaker)
    if world.aimed in ('', *AGAIN):
        again(draw.inner('again'), world, project, speaker)
    if world.aimed in ('', PLACED):
        placed(draw.inner('placed'), world, project, speaker)
    cases = [(way, *drawn(draw, way)) for way in draw.order([*WAYS] * CASES)]
    root = world.folder('project', project.changed(more=(
        ('tests/cases/drawn.toml', toml_text({'case': [case for _, case, _ in cases]})), (WORDS, 'the words'),
        (SPEAKER, speaker))))
    said = world.run(root, 'test', '--group', 'drawn', '--break')
    red = said.text.rpartition('made false: ')[2].partition('\n')[0].split(', ')
    wrong = ['%s: %s\n%s' % (WAYS[way], case['name'], said.text[-5000:])
             for way, case, counts in cases if counts == (case['name'] in red)]
    claim(not wrong, *wrong)
    claim(said.status == 1, 'the run of false variants ends with 1: %d' % said.status)
    return repr([(way.__name__, case['name']) for way, case, _ in cases])
