# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""counted_resources: what the code took and did not give back, or gave back and
did not take, is reported, and nothing else.

Each program does the acts that its arguments name, 1 word for each act: a
letter, and the number of a place that holds a value. A big letter is an act of
the test itself, which counts too. So 1 build serves many cases, and a model of
a few lines knows what each case keeps.

NATIVE   C and C++ have the same text. A door is a pair of functions, and a room
         is a kind that comes through an argument.
SHARP    C# has objects with Dispose, and functions that an event holds.
ACTS     For each letter: the kind, what it adds, and what the place holds then.
         An act on a place needs what it holds.
FORCED   The acts of some cases of each program, so each seed has a kept text, a
         block that comes back, and a value that nobody took.
both     A program of C# and one of C write into the file of 1 case at the same
         time.
NONE     Its case is a program of Python, so no code that counts runs.
STATIC   Gives back a door that nobody opened.
EMPTY    realloc with 0 bytes. Its case has a line of its own.
"""
import collections
import re

from instrumenting.drawn_code import TOGETHER
from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

DIFFER = 'the report of the leaks'
LOST, STATUS = 'the report of the leaks is there', 'the run is red if a case is wrong'
NONE = 'a run whose cases reach no counted file is red'
THINGS = 'a memory', 'an event', 'an object', 'a resource'
VERBS = {'keeps': 'keeps', 'gives': 'gives back', 'calls': 'takes with 0 bytes'}
CLAIMS = (*('%s %s %s that a case %s' % (DIFFER, how, thing, verb) for how in ('lacks', 'has also')
            for thing in THINGS for verb in VERBS.values()), LOST, STATUS, NONE)
OPENS = '\t\tusing FileStream file = LockedFile.Open( path );\n'
ENDS = '\t\tusing StreamWriter lines = new( file );\n\t\tint row = 0;\n\n\t\tfile.Position = file.Length;\n'
FAULTS = {
    'a run that counts nothing is green': (
        'instrumenting/resource_leaks.py', 'if empty == len(cases) and files and not unmeasured:', 'if False:', NONE),
    'a block that comes back does not count': (
        'instrumenting/c/counted_calls.py', "'++' if act == 'take' else '--'", "'++' if act == 'take' else '+= 0'",
        DIFFER + ' has also a memory that a case keeps'),
    'nobody says what came back and was not taken': (
        'instrumenting/resource_leaks.py', 'elif count < 0:', 'elif count < -99:',
        DIFFER + ' lacks a resource that a case gives back'),
    'strdup takes no memory': ('instrumenting/c/counted_calls.py', "'aligned_alloc', 'strdup', 'strndup'), ('take'",
                               "'aligned_alloc', 'strndup'), ('take'", DIFFER + ' lacks a memory that a case keeps'),
    'a program of C# writes its counts where another one wrote': (
        'instrumenting/runtime/csharp/CountPage.cs', OPENS + ENDS,
        '\t\tlong end = File.Exists( path ) ? new FileInfo( path ).Length : 0L;\n'
        '\t\tSystem.Threading.Thread.Sleep( 3000 );\n' + OPENS + ENDS.replace(
            'file.Position = file.Length', 'file.SetLength( end );\n\t\tfile.Position = end'),
        DIFFER + ' lacks a memory that a case keeps'),
    'an event of C# keeps nothing': ('syntax/csharp/change/Resources.cs',
                                     'SyntaxKind.AddAssignmentExpression ) ? 1 : -1',
                                     'SyntaxKind.AddAssignmentExpression ) ? 0 : 0',
                                     DIFFER + ' lacks an event that a case keeps')}
ACT = '''
{head}
{{
    static char other;

    switch (word | 32) {{
        case 'm': return (malloc(8));
        case 'c': return (calloc(2, 4));
        case 's': return (strdup("a text"));
        case 'r': return (realloc(held, 32));
        case 'z': return (realloc(held, 0));
        case 'f': free(held); return (nullptr);
        case 'o': return ({name}_open());
        case 'x': {name}_close(held); return (nullptr);
        case 'g': {name}_enter(&held); return (held);
        case 'l': {name}_leave(held); return (nullptr);
        case 'y': {name}_close(&other); return (held);
        default: return (held);
    }}
}}
'''
HEADER = '''#ifndef {upper}
#define {upper}

void *{name}_open(void);
void {name}_close(void *door);
void {name}_enter(void **room);
void {name}_leave(void *room);
void *{name}_act(int word, void *held);

#endif
'''
USES = '#include "{name}.{header}"\n\n#include <stdio.h>\n#include <stdlib.h>\n#include <string.h>\n'
DOORS = '''#include "{name}.{header}"

static char thing;

void *{name}_open(void) {{ return (&thing); }}
void {name}_close(void *door) {{ thing = door != nullptr; }}
void {name}_enter(void **room) {{ *room = &thing; }}
void {name}_leave(void *room) {{ thing = room != nullptr; }}
'''
MAIN = '''
int main(int count, char **words)
{{
    void *held[4] = {{}};

    for (int i = 1; i < count; i++) {{
        int at = words[i][1] - '0';
        held[at] = words[i][0] < 'a' ? act(words[i][0], held[at]) : {name}_act(words[i][0], held[at]);
    }}
    return (puts("done") < 0);
}}
'''
SHARP = '''using System;
using System.IO;

namespace {title}Space;

public static class {title}{role}
{{
	private static event Action? Changed;

	private static void Hear()
	{{
	}}

	public static IDisposable? Act( int word, IDisposable? held )
	{{
		switch ( word | 32 )
		{{
			case 'm':
				return new MemoryStream();
			case 's':
				return new StringReader( "a text" );
			case 'f':
				held?.Dispose();
				return null;
			case 'e':
				Changed += Hear;
				return held;
			case 'u':
				Changed -= Hear;
				return held;
			default:
				Changed?.Invoke();
				return held;
		}}
	}}
{main}}}
'''
SHARP_MAIN = '''
	public static void Main( string[] words )
	{{
		IDisposable?[] held = new IDisposable?[4];

		foreach ( string word in words )
		{{
			int at = word[1] - '0';
			held[at] = word[0] < 'a' ? Act( word[0], held[at] ) : {title}.Act( word[0], held[at] );
		}}
		Console.WriteLine( "done" );
	}}
'''
STATIC, EMPTY = 'y', 'z'
ACTS = {'c': {'m': ('memory', 1, 'memory'), 'c': ('memory', 1, 'memory'), 's': ('memory', 1, 'memory'),
              'o': ('{name}_open', 1, 'door'), 'g': ('{name}_room', 1, 'room'), STATIC: ('{name}_open', -1, None)},
        'csharp': {'m': ('disposable', 1, 'disposable'), 's': ('disposable', 1, 'disposable'), 'e': ('event', 1, None),
                   'u': ('event', -1, None)}}
GIVES = {'c': {'memory': 'f', 'door': 'x', 'room': 'l'}, 'csharp': {'disposable': 'f'}}
KINDS = {'c': ('c', 'h'), 'cxx': ('cpp', 'hpp'), 'csharp': ('cs', None)}
CASES, FORCED = 6, {'c': ('s', 'y', 'mf'), 'csharp': ('e', 'u')}
LINE = re.compile(r'^leaks: (\w+ (?:keeps|gives back|calls realloc) .+)$', re.M)


class Case:
    def __init__(self, draw, name, language):
        self.draw, self.name, self.kind = draw, name, 'csharp' if language == 'csharp' else 'c'
        self.words, self.held, self.counts, self.empty = [], [None] * 4, collections.Counter(), False

    def act(self, letter, at):
        self.words.append((letter.upper() if self.draw.happens(4) else letter) + str(at))

    def give(self, at):
        kind = self.held[at]
        self.act(GIVES[self.kind][kind], at)
        self.counts[{'door': '{name}_open', 'room': '{name}_room'}.get(kind, kind)] -= 1
        self.held[at] = None

    def step(self):
        at = self.draw.below(4)
        if self.held[at] and self.draw.happens():
            return self.give(at)
        if self.kind == 'c' and self.held[at] in (None, 'memory') and self.draw.happens(4):
            self.act('r', at)
            self.counts['memory'] += self.held[at] is None
            self.held[at] = 'memory'
            return None
        letter = self.draw.pick(ACTS[self.kind])
        kind, count, holds = ACTS[self.kind][letter]
        self.act(letter, at)
        self.counts[kind] += count
        self.held[at] = holds or self.held[at]
        return None

    def take(self, letter):
        kind, count, self.held[0] = ACTS[self.kind][letter]
        self.act(letter, 0)
        self.counts[kind] += count

    def forced(self, letters):
        for letter in letters:
            self.give(0) if letter == GIVES[self.kind].get(self.held[0]) else self.take(letter)
        return self

    def drawn(self):
        for _ in range(1 + self.draw.below(8)):
            self.step()
        if self.kind == 'c' and 'memory' in self.held and self.draw.happens(6):
            self.act(EMPTY, self.held.index('memory'))
            self.empty = True
        for at in range(4) if self.draw.happens() else ():
            if self.held[at]:
                self.give(at)
        return self

    def lines(self, name):
        rows = [(self.name, count, kind.format(name=name)) for kind, count in self.counts.items() if count]
        return ['%s keeps %d %s' % (case, count, kind) if count > 0 else
                '%s gives back %d %s that it did not take' % (case, -count, kind) for case, count, kind in rows]


def both(draw):
    case = Case(draw, draw.word(), 'c')
    case.words, case.counts = ['m0'], collections.Counter(memory=1, disposable=2)
    return case


def files_for(name, language):
    ending, header = KINDS[language]
    title = ''.join(part.title() for part in name.split('_'))
    words = {'name': name, 'upper': name.upper(), 'title': title, 'header': header}
    top, test = 'src/%s/' % name, 'tests/%s/' % name
    if language == 'csharp':
        return {top + words['title'] + '.cs': SHARP.format(role='', main='', **words),
                test + words['title'] + 'Main.cs': SHARP.format(role='Main', main=SHARP_MAIN.format(**words), **words)}
    return {top + '%s.%s' % (name, header): HEADER.format(**words),
            top + '%s_doors.%s' % (name, ending): DOORS.format(**words),
            top + '%s.%s' % (name, ending): USES.format(**words) + ACT.format(
                head='void *%s_act(int word, void *held)' % name, **words),
            test + '%s_main.%s' % (name, ending): USES.format(**words) + ACT.format(
                head='static void *act(int word, void *held)', **words) + MAIN.format(**words)}


def project_of(draw, languages):
    files, cases, artifacts, leaks, names = {}, [], [], {'pairs': {}, 'kinds': {}}, {}
    for language in languages:
        name = names[language] = draw.word()
        mine = files_for(name, language)
        files.update(mine)
        artifacts.append({'name': name, 'kind': 'program', 'test': True, 'include': ['src/' + name],
                          'sources': [path for path in mine if not path.endswith(('.h', '.hpp'))]})
        if language == 'csharp':
            del artifacts[-1]['include']
        else:
            leaks['pairs'][name + '_open'] = name + '_close'
            leaks['kinds'][name + '_room'] = {'takes': {name + '_enter': '*1'}, 'gives': {name + '_leave': '1'}}
        cases += [(name, language, Case(draw, draw.word(), language).drawn()) for _ in range(CASES)]
        cases += [(name, language, Case(draw, draw.word(), language).forced(letters))
                  for letters in FORCED['csharp' if language == 'csharp' else 'c']]
    run = {'csharp': ['{csharp_run}', '{out}/%s.dll'], TOGETHER: [
        '{python}', '-c', TOGETHER, '{csharp_run}', '{out}/%s.dll' % names['csharp'], 'm0', '{out}/%s{exe}']}
    cases.append((next(name for language, name in names.items() if language != 'csharp'), TOGETHER, both(draw)))
    files['.toolchain/config/artifacts.toml'] = toml_text({'artifact': artifacts}) + toml_text({'leaks': leaks})
    files['tests/cases/main.toml'] = 'code = ["src/*/*"]\n' + toml_text({'case': [
        {'name': case.name,
         'run': [one.replace('%s', name) for one in run.get(language, ['{out}/%s{exe}'])] + case.words,
         'process': 'command', 'kind': 'whole', 'catches': 'a value that nobody gives back',
         'claims': {'status': 0, 'line': ['done']},
         'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}}
        for name, language, case in cases]})
    return Project(draw.word(), (), tuple(files.items())), cases


def thing_of(line):
    _, verb, *words = line.split()
    kind = {'memory': 'a memory', 'event': 'an event', 'disposable': 'an object'}.get(words[-1], 'a resource')
    return '%s that a case %s' % (kind, VERBS[verb])


def reaches_none(draw, world, project):
    name = draw.word()
    case = {'name': name, 'run': ['{python}', '-c', "print('done')"], 'process': 'command', 'kind': 'whole',
            'claims': {'status': 0, 'line': ['done']}, 'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}}
    root = world.folder('project', project.changed(more=(*project.more, (
        'tests/cases/main.toml', 'code = ["src/*/*"]\n' + toml_text({'case': [case]})))))
    said = world.run(root, 'test', '--leaks')
    claim(said.status == 1 and 'no case ran a counted file' in said.text, '%s: %d: %s' % (
        NONE, said.status, said.text[-900:]))
    world.good(root, 'test', '--leaks', '--unmeasured')


def holds(draw, world):
    project, cases = project_of(draw, draw.order(('csharp', ('c', 'cxx')[int(draw.seed) % 2])))
    if world.aimed in ('', NONE):
        reaches_none(draw.inner('none'), world, project)
    said = world.run(world.folder('project', project), 'test', '--leaks')
    claim('leaks: %d cases, ' % len(cases) in said.text, '%s: %s' % (LOST, said.text[-3000:]))
    empty = {case.name for *_, case in cases if case.empty}
    wanted = {line for name, _, case in cases for line in case.lines(name) if case.name not in empty}
    wanted |= {'%s calls realloc with 0 bytes' % name for name in empty}
    found = {line for line in LINE.findall(said.text)
             if line.partition(' ')[0] not in empty or line.endswith('0 bytes')}
    claim(found == wanted, *('%s %s %s: %s' % (DIFFER, how, thing_of(line), line) for how, lines in (
        ('lacks', wanted - found), ('has also', found - wanted)) for line in sorted(lines)))
    claim(said.status == bool(wanted), '%s: %d faults, status %d' % (STATUS, len(wanted), said.status))
    return repr([(case.words, sorted(case.lines(name))) for name, _, case in cases])
