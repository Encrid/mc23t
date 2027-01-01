# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""refused_calls: a call is refused at the places that a case names, and nowhere
else. A case is red if it meets a trap, or does not meet a place that it names.

Each program makes the calls that its arguments name, 1 letter for each, and
writes what each one gave. The calls stand in 2 sources and in the test, and
some go through a pointer. The model follows them, so it knows which ones fail.

send     A function of the project. It can fail in 2 ways, and it counts the
         calls that reach it. A refused one never does.
ACTS     For each letter: the function that the program calls. A call of the
         test never fails. A variable with the name of a function is no call.
met      What the run does with a plan: the lines, the rows that refuse, the
         traps with a call, and the places that ran.
settled  Takes away each row that the run would not meet, and each trap that it
         would meet. Without that, no drawn case could be good.
LATE     The calls of the second case of each program. The first call is before the
         one of `after`, so only the third one fails. Each seed has C#.
unmet    2 rows, and each of them must make its case red: a trap with a call, and
         a place that does not run.
SECOND   Each case of it asks for the second result of a call.
UNFIT    Results that no call of the project can have. The compiler refuses them
         in the changed copy, which is no file of the project.
aimed    A planted fault runs only the program that its claim names, and one of a
         silent case runs only that case.
of       The words of a fault name the language, since C# has tools of its own.
"""
import re

from projects.claims import claim
from projects.put_files import put_text
from projects.small_projects import Project
from projects.toml_text import toml_text

PLACE = 'a refused call is not at its place'
SILENT = 'a case is good, and it does not meet its places'
NATIVE, SHARP_ONLY = ' in a native program', ' in a program of C#'
VALUE = 'a result that a call cannot have is named with its setting'
NOBODY, ENDED = 'a case with a refused call runs', 'the run is green if each case is as written'
CLAIMS = (*(PLACE + one for one in (NATIVE, SHARP_ONLY)), *(SILENT + one + ' with ' + way for one in (
    NATIVE, SHARP_ONLY) for way in ('a trap', 'a place')), NOBODY, ENDED, *(
        VALUE + one for one in (NATIVE, SHARP_ONLY)))
FAULTS = {
    'a call before the one of after is refused in C': (
        'instrumenting/runtime/c/places.h', 'return (mtc_places_is_ended(&row));', 'return (true);', PLACE + NATIVE),
    'a call before the one of after is refused in C#': (
        'instrumenting/runtime/csharp/CasePlaces.cs', "return _text[row.State] == '!';", 'return true;',
        PLACE + SHARP_ONLY),
    '2 functions of 1 file are the same place': (
        'instrumenting/c/code_rewriter.py', 'COUNTING if name in counted else prefix, rows[name, owner])',
        'COUNTING if name in counted else prefix, min(rows[key] for key in rows if key[0] == name))', PLACE + NATIVE),
    'only the first result of a call can come': (
        'instrumenting/c/refused_calls.py', 'enumerate(zip(words, named_results(name, value))))',
        'enumerate(zip(words[:1], named_results(name, value))))', PLACE + NATIVE),
    'a trap says nothing in C': (
        'instrumenting/runtime/c/places.h', 'if (mtc_places_is(row, "trap") &&', 'if (mtc_places_is(row, "none") &&',
        SILENT + NATIVE + ' with a trap'),
    'the program does not tell a place whose call has a result': (
        'syntax/csharp/change/Refusals.cs', 'if ( call == "Refuse" )',
        'if ( call == "Refuse" && IsVoid( node, draft ) )', NOBODY),
    'a trap says nothing in C#': (
        'instrumenting/runtime/csharp/CasePlaces.cs', 'if ( row.Is( Text, "trap" )', 'if ( row.Is( Text, "none" )',
        SILENT + SHARP_ONLY + ' with a trap'),
    'the compiler names a line of the copy in C': (
        'instrumenting/c/refused_calls.py', '#line 1 "[fail.calls] gives %(s)s for %(n)s"\\n', '', VALUE + NATIVE),
    'nobody looks at a result in C#': (
        'syntax/csharp/change/Refusals.cs', '\t\t\tCheckValue( node, one, draft );\n\t\t}\n\t\tdraft.Say( " ? " );',
        '\t\t}\n\t\tdraft.Say( " ? " );', VALUE + SHARP_ONLY)}
UNFIT = {NATIVE: ('"%s"', '&(struct { int %s; }){ 1 }', '%s_is_nowhere'),
         SHARP_ONLY: ('"%s"', '1.5', 'new %s()', '( 1')}
HEADER = '''#ifndef {upper}
#define {upper}

int {name}_send(int number);
void {name}_first(int word, int at);
void {name}_second(int word, int at);

#endif
'''
SEND = '''#include "{name}.{header}"

int {name}_send(int number)
{{
    static int count;

    return (number + ++count);
}}
'''
CALLS = '''#include "{name}.{header}"

#include <stdio.h>
#include <stdlib.h>

static int say(int at, int value)
{{
    return (printf("%d %d\\n", at, value));
}}

static int take(void)
{{
    void *block = malloc(8);
    int got = block != nullptr;

    free(block);
    return (got);
}}

static int take_too(void)
{{
    void *block = malloc(8);
    int got = block != nullptr;

    free(block);
    return (got);
}}

{head}(int word, int at)
{{
    int (*const send)(int number) = {name}_send;
    int malloc_count = 0;
    int said = 0;

    if (word == 'm')
        said = say(at, take());
    else if (word == 'n')
        said = say(at, take_too());
    else if (word == 's')
        said = say(at, {name}_send(10));
    else if (word == 'p')
        said = say(at, send(10));
    else
        said = say(at, malloc_count);
    if (said < 0)
        exit(1);
}}
'''
MAIN = '''
int main(int count, char **words)
{{
    for (int i = 1; i < count; i++) {{
        if (words[i][0] == 't')
            in_test('m', i);
        else if (words[i][0] < 'a')
            {name}_second(words[i][0] + 32, i);
        else
            {name}_first(words[i][0], i);
    }}
    return (puts("done") < 0);
}}
'''
SHARP = '''using System;
using System.IO;

namespace {title}Space;

public static class {title}{role}
{{
	private static int count;

	public static int Send{title}( int number )
	{{
		return number + ++count;
	}}

	private static int Take()
	{{
		try
		{{
			return File.ReadAllText( "readme.md" ).Length > 0 ? 1 : 2;
		}}
		catch ( FileNotFoundException )
		{{
			return 0;
		}}
	}}

	private static int TakeToo()
	{{
		try
		{{
			return File.ReadAllText( "readme.md" ).Length > 0 ? 1 : 2;
		}}
		catch ( FileNotFoundException )
		{{
			return 0;
		}}
	}}

	public static void Act( int word, int at )
	{{
		int value = word == 'm' ? Take() : word == 'n' ? TakeToo() : word == 's' ? {title}.Send{title}( 10 ) : 0;

		Console.WriteLine( $"{{at}} {{value}}" );
	}}
{main}}}
'''
SHARP_MAIN = '''
	public static void Main( string[] words )
	{{
		for ( int i = 1; i <= words.Length; i++ )
		{{
			char word = words[i - 1][0];

			if ( word == 't' )
			{{
				Act( 'm', i );
			}}
			else if ( word < 'a' )
			{{
				{title}Second.Act( word + 32, i );
			}}
			else
			{{
				{title}.Act( word, i );
			}}
		}}
		Console.WriteLine( "done" );
	}}
'''
KINDS = {'c': ('c', 'h'), 'cxx': ('cpp', 'hpp'), 'csharp': ('cs', None)}
ACTS = {'m': 'take', 'M': 'take', 'n': 'take_too', 'N': 'take_too', 's': 'send', 'S': 'send', 'p': 'send', 'v': '',
        't': ''}
SHARP_ACTS = tuple('mMnNsSvt')
ARTIFACTS = '.toolchain/config/artifacts.toml'
RESULTS, CASES, LATE, SECOND = {'full': -1, 'broken': -2}, 6, 'mnm', 'sn'


def files_for(name, title, language):
    ending, header = KINDS[language]
    words = {'name': name, 'upper': name.upper(), 'title': title, 'header': header}
    top, test = 'src/%s/' % name, 'tests/%s/' % name
    if language == 'csharp':
        texts = {top + title + '.cs': ('', ''), top + title + 'Second.cs': ('Second', ''),
                 test + title + 'Main.cs': ('Main', SHARP_MAIN.format(**words))}
        return {path: SHARP.format(role=role, main=main, **words) for path, (role, main) in texts.items()}
    return {top + '%s.%s' % (name, header): HEADER.format(**words),
            top + '%s_send.%s' % (name, ending): SEND.format(**words),
            **{top + '%s_%s.%s' % (name, part, ending): CALLS.format(head='void %s_%s' % (name, part), **words)
               for part in ('first', 'second')},
            test + '%s_main.%s' % (name, ending): CALLS.format(
                head='static void in_test', **words) + MAIN.format(**words)}


def places_of(name, title, language, calls):
    top, found = 'src/%s/' % name, {}
    for letter in SHARP_ACTS if language == 'csharp' else ACTS:
        act, second = ACTS[letter], letter.isupper()
        if not act:
            continue
        if language == 'csharp':
            of = title + 'Second' * second
            found[letter] = '%s%s.cs:%s.%s:%s' % (top, of, of, {'take': 'Take', 'take_too': 'TakeToo', 'send': 'Act'}[
                act], calls['send' if act == 'send' else 'memory'])
        else:
            of = '%s_%s' % (name, 'second' if second else 'first')
            found[letter] = '%s%s.%s:%s:%s' % (top, of, KINDS[language][0], of if act == 'send' else act,
                                               calls['send' if act == 'send' else 'memory'])
    return found


def refusing(plan, place, ended):
    rows = [(number, row) for number, row in enumerate(plan) if 'at' in row and row.get('after', place) in ended
            or 'at' in row and 'after' not in row]
    for result in ('', *RESULTS):
        for number, row in rows:
            if row['at'] == place + (result and ':' + result):
                return number, RESULTS.get(result, 0)
    return None


def met(words, places, plan):
    ended, ran, refused, trapped, reached, lines = set(), set(), set(), set(), 0, []
    for at, word in enumerate(words, 1):
        place, failed = places.get(word), None
        if place:
            ran.add(place)
            trapped |= {number for number, row in enumerate(plan) if row.get('trap') == place
                        and ('after' not in row or row['after'] in ended)}
            failed = refusing(plan, place, ended)
            refused |= {failed[0]} if failed else set()
            ended.add(place)
        reached += ACTS[word] == 'send' and not failed
        given = failed[1] if failed else 10 + reached if ACTS[word] == 'send' else int(word != 'v')
        lines.append('%d %d' % (at, given))
    return [*lines, 'done'], refused, trapped, ran


def wrong_rows(words, places, plan):
    _, refused, trapped, ran = met(words, places, plan)
    return [row for number, row in enumerate(plan) if number in trapped or 'at' in row and number not in refused
            or row.get('after', None) not in {None, *ran}]


def settled(words, places, plan):
    while wrong_rows(words, places, plan):
        plan = [row for row in plan if row != wrong_rows(words, places, plan)[0]]
    return plan


def planned(draw, places):
    plan, every = [], sorted(set(places.values()))
    for _ in range(draw.below(5)):
        place, key = draw.pick(every), draw.pick(('at', 'at', 'trap'))
        named = key == 'at' and place == places['s'] or key == 'at' and place == places['S']
        row = {key: place + ':' + draw.pick(tuple(RESULTS)) if named else place}
        plan.append({**row, 'after': draw.pick(every)} if draw.below(2) else row)
    return [row for number, row in enumerate(plan) if row not in plan[:number]]


def case_of(draw, language, run, places, late=False, second=False):
    words = [draw.pick(SHARP_ACTS if language == 'csharp' else tuple(ACTS)) for _ in range(3 + draw.below(8))]
    words = [*LATE, *words] if late else words
    plan = [{'at': places[LATE[0]], 'after': places[LATE[1]]}] if late else settled(
        words, places, planned(draw, places))
    if second:
        words, plan = [*SECOND, *words], [{'at': places['s'] + ':broken'}]
    return {'name': draw.word(), 'run': run + words, 'process': 'command', 'kind': 'whole',
            'catches': 'a call that fails too early', 'fail': plan,
            'claims': {'status': 0, 'line': met(words, places, plan)[0]},
            'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line done'}}


def unmet(draw, case, places):
    words = case['run'][-len(case['claims']['line']) + 1:]
    called = sorted({places[word] for word in words if word in places})
    others = sorted(set(places.values()).difference(called))
    found = [{**case, 'fail': [{'trap': draw.pick(called)}]}]
    for place in [draw.pick(others)] if others else []:
        found.append({**case, 'fail': [{'at': place + ':full' if place in (places['s'], places['S']) else place}]})
    return found


def program_of(draw, language):
    name = draw.word()
    title = ''.join(part.title() for part in name.split('_'))
    files, sharp = files_for(name, title, language), language == 'csharp'
    artifact = {'name': name, 'kind': 'program', 'test': True, 'sources': [path for path in files if not path.endswith(
        ('.h', '.hpp'))], **({} if sharp else {'include': ['src/' + name]})}
    calls = {'memory': 'ReadAllText' if sharp else 'malloc', 'send': 'Send' + title if sharp else name + '_send'}
    run = ['{csharp_run}', '{out}/%s.dll' % name] if sharp else ['{out}/%s{exe}' % name]
    places = places_of(name, title, language, calls)
    cases = [case_of(draw, language, run, places, number == 1, number == 2) for number in range(CASES)]
    return files, artifact, calls['send'], cases, unmet(draw, cases[1], places)


def all_met(world, root, cases, of):
    said = world.run(root, 'test')
    claim('as written' in said.text, '%s: %s' % (NOBODY, said.text[-3000:]))
    red = sorted({of[case['name']] for case in cases if '%s: as written' % case['name'] not in said.text})
    claim(not red, *('%s%s: %s' % (PLACE, one, said.text[-3000:]) for one in red))
    claim(said.status == 0, '%s: status %d' % (ENDED, said.status))


def unfit(draw, world, root, settings, asked):
    for language, send in asked.items():
        if world.aimed not in ('', VALUE + language):
            continue
        value = draw.pick(UNFIT[language]).replace('%s', draw.word())
        calls = {**settings['fail']['calls'], send: {**settings['fail']['calls'][send], 'broken': value}}
        put_text(root / ARTIFACTS, toml_text({**settings, 'fail': {'calls': calls}}))
        said = world.run(root, 'test')
        errors = [line for line in said.lines() if re.search(r':\d+:\d+: error: | error CS', line)]
        told = ("[fail.calls] gives '%s:broken' a result that this call cannot have" % send if language == SHARP_ONLY
                else '[fail.calls] gives %s for %s:1:' % (value, send))
        lone = all(line.startswith('[fail.calls]') for line in errors)
        claim(said.status and told in said.text and lone, '%s: %s: %s' % (
            VALUE + language, value, said.text[-3000:]))


def holds(draw, world):
    files, artifacts, calls, cases, wrong, of, asked = {}, [], {}, [], [], {}, {}
    for language in draw.order((('c', 'cxx')[int(draw.seed) % 2], 'csharp')):
        if (NATIVE if language == 'csharp' else SHARP_ONLY) in world.aimed:
            continue
        mine, artifact, send, rows, bad = program_of(draw, language)
        files.update(mine)
        artifacts.append(artifact)
        asked[SHARP_ONLY if language == 'csharp' else NATIVE] = send
        calls[send] = {result: str(value) for result, value in RESULTS.items()}
        cases += rows
        of.update({row['name']: SHARP_ONLY if language == 'csharp' else NATIVE for row in rows})
        wrong += bad
    settings = {'artifact': artifacts, 'fail': {'calls': calls}}
    files[ARTIFACTS] = toml_text(settings)
    files['tests/cases/main.toml'] = 'code = ["src/*/*"]\n' + toml_text({'case': cases})
    root = world.folder('project', Project(draw.word(), (), tuple(files.items())))
    if not world.aimed.startswith((SILENT, VALUE)):
        all_met(world, root, cases, of)
    for bad in wrong:
        ((key, place),) = bad['fail'][0].items()
        silent = '%s%s with %s' % (SILENT, of[bad['name']], {'trap': 'a trap'}.get(key, 'a place'))
        if world.aimed not in ('', silent):
            continue
        text = 'code = ["src/*/*"]\n' + toml_text({'case': [bad]})
        put_text(root / 'tests' / 'cases' / 'main.toml', text)
        said = world.run(root, 'test')
        claim(said.status != 0 and place in said.text, '%s: %s: %s' % (silent, place, said.text[-3000:]))
    put_text(root / 'tests' / 'cases' / 'main.toml', files['tests/cases/main.toml'])
    unfit(draw, world, root, settings, asked)
    return repr([(case['run'], case['fail'], case['claims']['line']) for case in (*cases, *wrong)])
