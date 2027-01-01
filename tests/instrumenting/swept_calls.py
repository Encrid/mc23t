# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""swept_calls: a sweep refuses each call of the named parts 1 time, and a hold
gives 2 threads 1 order.

A project has 2 parts. Each one has a function that takes some blocks and stops at
the first one that it does not get. A test program calls the 2 functions in a drawn
order. The rule follows the calls, so it knows what each turn gives.

sweep    Each case names its parts in `fail_parts`, or it names none. Then the
         part of the case itself is meant. A call of another part never fails, and
         the sweep does not end at it.
table    A row can refuse calls with `+refuse`. The row after it makes the same
         calls, and none of them fails. The last refusal is for a call that its row
         does not reach, so a plan that stays hits the row after it.
placed   A run of 1 part alone, with a case that starts a program of the other part
         and names a place there.
hold     2 threads write 1 word each. The place of the hold says who waits, so the
         words come in 1 order. The other thread works for 0.3 seconds first, so it
         comes last if nobody waits. `until` has no result, so a case can hold until it
         ran, and cannot make it fail.
aimed    A planted fault runs only the cases of its claim.
WRONG    What a case or a setting cannot say, and the words of the refusal.
"""
import sys

from projects.claims import claim
from projects.small_projects import SETTINGS, Project
from projects.toml_text import toml_text

TAKE = '''#include <stdlib.h>

int {part}_take(int count);

static void *block(void)
{{
    return (malloc(8));
}}

int {part}_take(int count)
{{
    void *blocks[8];
    int got = 0;

    while (got < count && (blocks[got] = block()))
        got++;
    for (int i = 0; i < got; i++)
        free(blocks[i]);
    return (got);
}}
'''
CALLED = '''int {a}_take(int count);
int {b}_take(int count);

static void called(int count, char **words)
{{
    for (int i = 1; i + 1 < count; i += 2) {{
        int asked = atoi(words[i + 1]);

        printf(" %s%d", words[i], words[i][0] == 'a' ? {a}_take(asked) : {b}_take(asked));
    }}
    puts("");
}}
'''
SWEEP = '''#include "sweep.h"

''' + CALLED + '''
int main(int count, char **words)
{{
    unsigned at = 0;

    do {{
        at++;
        sweep_refuse("malloc", at);
        printf("turn %u", at);
        called(count, words);
    }} while (sweep_is_refused());
    return (0);
}}
'''
ROWS = '''#include "rows.h"

''' + CALLED + '''
int32_t rows_run_row(void *held, int32_t count, char **words)
{{
    printf("%s", held ? "held" : "took");
    called(count, words);
    return (0);
}}

int main(void)
{{
    return (rows_run(nullptr));
}}
'''
ORDER = '''#include <time.h>
#include "{a}_turns.h"

int {a}_slow = 0;

void {a}_work(int who)
{{
    struct timespec start = {{0}}, now = {{0}};

    if (who != {a}_slow || !timespec_get(&start, TIME_UTC))
        return;
    do {{
        if (!timespec_get(&now, TIME_UTC))
            return;
    }} while ((now.tv_sec - start.tv_sec) * 10 + (now.tv_nsec - start.tv_nsec) / 100000000 < 3);
}}

int {a}_wait(void)
{{
    return (0);
}}

void {a}_done(void)
{{
}}
'''
TURNS = '''#include <stdio.h>
#include "{a}_turns.h"

void {a}_mine(void)
{{
    if ({a}_wait())
        puts("no turn");
    {a}_work(1);
    printf("first\\n");
    fflush(stdout);
    {a}_done();
}}
'''
WORKER = '''#include <stdio.h>
#include "{a}_turns.h"
{system}
{{
    if ({a}_wait())
        puts("no turn");
    {a}_work(2);
    puts("second");
    fflush(stdout);
    {a}_done();
    return (held ? {end} : {end});
}}

int main(int count, char **words)
{{
    {a}_slow = count > 1 && words[1][0] == 'f' ? 1 : 2;
    {start}
}}
'''
HEADER = '''#ifndef {upper}_TURNS
#define {upper}_TURNS

int {a}_wait(void);
void {a}_done(void);
void {a}_mine(void);
void {a}_work(int who);

extern int {a}_slow;

#endif
'''
SYSTEM = {'system': '#include <windows.h>\n\nstatic DWORD WINAPI run(LPVOID held)', 'end': '0', 'start': (
    'HANDLE thread = CreateThread(nullptr, 0, run, nullptr, 0, nullptr);\n\n    if (!thread)\n        return (1);\n'
    '    {a}_mine();\n    WaitForSingleObject(thread, INFINITE);\n    CloseHandle(thread);\n    return (0);')} \
    if sys.platform == 'win32' else {
        'system': '#include <pthread.h>\n\nstatic void *run(void *held)', 'end': 'nullptr', 'start': (
            'pthread_t thread;\n\n    if (pthread_create(&thread, nullptr, run, nullptr))\n        return (1);\n'
            '    {a}_mine();\n    pthread_join(thread, nullptr);\n    return (0);')}
SWEPT, ROWED = 'each turn of a sweep refuses 1 call of the named parts', 'a refusal of 1 row reaches no other row'
HELD, NOBODY = 'a hold gives 2 threads 1 order', 'the run judges each case'
PLACED = 'a place of another part refuses its call in a run of 1 part'
ENDED = 'the run is green if each case is as written'
SAID = 'the refusal names %s'
CLAIMS_OF = ('no list of the call', 'no fixed count of arguments', 'a value and no result', 'a result and no value',
             'an unknown part', 'a result of a call that has none', 'no list of the end of a hold')
CLAIMS = SWEPT, ROWED, HELD, NOBODY, ENDED, PLACED, *(SAID % one for one in CLAIMS_OF)
FAULTS = {
    'a call of another part ends the sweep': (
        'instrumenting/runtime/c/refused.h', 'if (!own->is_own)', 'if (own->turn < -1)', SWEPT),
    'the plan of a row stays': (
        'testing/runtime/c/rows.h', '        rows_mark(words, count, false);\n', '', ROWED),
    'a hold waits for nothing': (
        'instrumenting/runtime/c/refused.h', 'while (atomic_load_explicit(own->ended',
        'while (false && atomic_load_explicit(own->ended',
        HELD),
    'the part of a place is not found': (
        'core/settings.py', "if top in ('src', 'include', 'tests') else None", 'if False else None', SWEPT),
    'a run of 1 part leaves the part of a place out': (
        'testing/failing_places.py', "part_of_file(config, failing_place(text)['file'])", 'None', PLACED),
    'a sweep of a call with no result passes': (
        'testing/case_files.py', "if calls.get(call.split(':')[0], '') == '':", 'if False:', SAID % CLAIMS_OF[0])}


def turns_of(order, counts, swept):
    turn, lines = 0, []
    while True:
        turn, at, given, met = turn + 1, 0, '', False
        for word in order:
            got = 0
            while got < counts[word]:
                at += word in swept
                if word in swept and at == turn:
                    met = True
                    break
                got += 1
            given += ' %s%d' % (word, got)
        lines.append('turn %d%s' % (turn, given))
        if not met:
            return lines


def refused_row(order, counts, number):
    at, given = 0, ''
    for word in order:
        got = min(counts[word], number - at - 1) if at < number <= at + counts[word] else counts[word]
        at += got + (got < counts[word])
        given += ' %s%d' % (word, got)
    return 'took' + given


def case(name, run, **more):
    return {'name': name, 'run': run, 'process': 'command', 'kind': 'whole', 'catches': 'a call that fails too often',
            'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'order'}, **more}


def swept_cases(draw, parts):
    letters, start = {'a': parts[0], 'b': parts[1]}, ['{out}/%s_sweep{exe}' % parts[0]]
    for number, swept in enumerate((None, 'b', 'ab')):
        order, counts = 'ba' if number != 1 else 'ab', {'a': 1 + draw.below(4), 'b': 1 + draw.below(4)}
        words = [text for word in order for text in (word, str(counts[word]))]
        yield case('swept %s' % swept, start + words, sweep=['malloc'], claims={
            'status': 0, 'order': turns_of(order, counts, swept or 'a')}, **(
                {'fail_parts': [letters[one] for one in swept]} if swept else {}))


def placed_case(parts):
    return case('placed', ['{out}/%s_rows{exe}' % parts[1]], stdin='a 2 b 2\n', fail=[
        {'at': 'src/%s/take.c:block:malloc' % parts[1]}], claims={'status': 0, 'order': ['took a2 b0']})


def table_case(draw, parts):
    rows = []
    for number in range(3):
        order, counts = draw.pick(('ab', 'ba')), {'a': 1 + draw.below(4), 'b': 1 + draw.below(4)}
        words = ' '.join('%s %d' % (word, counts[word]) for word in order)
        at = 1 + (sum(counts.values()) if number == 2 else draw.below(sum(counts.values())))
        for name, mark, line in (('refused', '+refuse malloc=%d ' % at, refused_row(order, counts, at)),
                                 ('whole', '', refused_row(order, counts, 0))):
            rows.append({'name': '%s %d' % (name, number), 'in': mark + words, 'claims': {'line': [line]},
                         'false': {'in': 'a 0', 'breaks': 'line'}})
    return {'name': 'table', 'run': ['{out}/%s_rows{exe}' % parts[0]], 'kind': 'whole', 'sweep': ['malloc'],
            'catches': 'a refusal that stays', 'fail_parts': list(parts), 'claims': {'status': 0}, 'rows': rows}


def held_cases(name):
    run, wait = ['{out}/%s_held{exe}' % name], name + '_wait'
    places = {'first': 'src/%s/worker.c:run:%s' % (name, wait), 'second': 'src/%s/turns.c:%s_mine:%s' % (
        name, name, wait)}
    for early, late in (('first', 'second'), ('second', 'first')):
        yield case('%s goes on' % early, [*run, early], claims={'status': 0, 'order': [early, late]}, hold={
            'at': places[early], 'until': name + '_done', 'times': 1})


def files_for(parts):
    a, b = parts
    words = {'a': a, 'b': b, 'upper': a.upper(), 'end': SYSTEM['end'], 'system': SYSTEM['system'],
             'start': SYSTEM['start'].format(a=a)}
    return {'src/%s/take.c' % a: TAKE.format(part=a), 'src/%s/take.c' % b: TAKE.format(part=b),
            'src/%s/%s_turns.h' % (a, a): HEADER.format(**words), 'src/%s/turns.c' % a: TURNS.format(**words),
            'src/%s/order.c' % a: ORDER.format(**words),
            'src/%s/worker.c' % a: WORKER.format(**words), 'tests/%s/sweep.c' % a: SWEEP.format(**words),
            'tests/%s/rows.c' % a: ROWS.format(**words)}


def settings_of(name, parts, calls):
    a, b = parts
    takes, runtime = ['src/%s/take.c' % a, 'src/%s/take.c' % b], ['{toolchain}/testing/runtime/c']
    flags = [] if sys.platform == 'win32' else ['-lpthread']
    artifacts = [
        {'name': a + '_sweep', 'sources': [*takes, 'tests/%s/sweep.c' % a], 'include': runtime, 'test': True},
        {'name': a + '_rows', 'sources': [*takes, 'tests/%s/rows.c' % a], 'include': runtime, 'test': True},
        {'name': b + '_rows', 'sources': [*takes, 'tests/%s/rows.c' % a], 'include': runtime, 'test': True, 'part': b},
        {'name': a + '_held', 'sources': ['src/%s/%s.c' % (a, one) for one in ('order', 'turns', 'worker')],
         'include': ['src/' + a], 'flags': flags}]
    more = toml_text({
        'parts': {a: {'name': a, 'folder': a, 'uses': [b], 'third_party': []},
                  b: {'name': b, 'folder': b, 'uses': [], 'third_party': []}}, 'fail': {'calls': calls},
        'artifact': [{'part': a, **one, 'kind': 'program'} for one in artifacts]})
    return {'.toolchain/project.toml': SETTINGS.format(name=name, layers='"src"'),
            '.toolchain/config/artifacts.toml': more}


def wrong_ways(parts, calls):
    a, start = parts[0], ['{out}/%s_sweep{exe}' % parts[0], 'a', '1']
    good = {'claims': {'status': 0, 'order': ['turn 1']}}
    done, wait = a + '_done', a + '_wait'
    held = {'at': 'src/%s/worker.c:run:%s' % (a, wait), 'until': done, 'times': 1}
    run = ['{out}/%s_held{exe}' % a]
    return dict(zip(CLAIMS_OF, (
        (calls, case('wrong', start, sweep=['take_none'], **good),
         'sweeps take_none, and [fail.calls] gives no result'),
        ({**calls, 'printf': '-1'}, case('wrong', run, hold=held, **good),
         'printf takes a list of arguments of no fixed length'),
        ({**calls, done: '1'}, case('wrong', run, hold=held, **good), 'gives no result, so its value'),
        ({**calls, wait: ''}, case('wrong', run, hold=held, **good), 'gives a result, so its value'),
        (calls, case('wrong', start, sweep=['malloc'], fail_parts=['nobody'], **good),
         'each must name a part of the project'),
        (calls, case('wrong', run, fail=[{'at': 'src/%s/worker.c:run:%s' % (a, done)}], **good),
         'that call gives no result'),
        (calls, case('wrong', run, hold={**held, 'until': 'nobody'}, **good), 'does not list it'))))


def as_written(world, root, cases):
    said = world.run(root, 'test')
    claim(' as written' in said.text, '%s: %s' % (NOBODY, said.text[-3000:]))
    named = [(claim_of(one), [row['name'] for row in one.get('rows', [one])]) for one in cases]
    red = {what for what, names in named for one in names if '%s: as written' % one not in said.text}
    claim(not red, *('%s: %s' % (what, said.text[-3000:]) for what in sorted(red)))
    claim(said.status == 0, '%s: status %d: %s' % (ENDED, said.status, said.text[-3000:]))


def claim_of(one):
    return ROWED if 'rows' in one else SWEPT if 'sweep' in one else HELD


def holds(draw, world):
    name, parts = draw.word(), (draw.word(), draw.word())
    calls = {parts[0] + '_wait': '-1', parts[0] + '_done': ''}
    cases = [*swept_cases(draw, parts), table_case(draw, parts), *held_cases(parts[0])]
    files = {**files_for(parts), **settings_of(name, parts, calls)}

    def folder(cases, more=()):
        main = 'code = ["src/*/*"]\n' + toml_text({'case': cases})
        return world.folder('project', Project(name, (), tuple({
            **files, **dict(more), 'tests/cases/%s/main.toml' % parts[0]: main}.items())))

    chosen = [one for one in cases if world.aimed in ('', NOBODY, ENDED, claim_of(one))]
    if chosen:
        as_written(world, folder(chosen), chosen)
    if world.aimed in ('', PLACED):
        said = world.run(folder([placed_case(parts)]), 'test', '--part', parts[0])
        claim('placed: as written' in said.text, '%s: %s' % (PLACED, said.text[-2000:]))
    for what, (listed, one, words) in wrong_ways(parts, calls).items():
        if world.aimed in ('', SAID % what):
            said = world.run(folder([one], settings_of(name, parts, listed)), 'test')
            claim(said.status and words in said.text, '%s: %d %s' % (SAID % what, said.status, said.text[-1500:]))
    return repr((cases, parts))
