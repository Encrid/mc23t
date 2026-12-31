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
SHARP    C# has objects with Dispose, and functions that an event holds. An
         object also comes from a function of .NET, and a structure can have
         Dispose too. A door is a pair of functions here as well. A door that
         does not open, a task, and an object of `using` count nothing. An object
         can go into another one, which frees it, or leaves it open, or ends with
         an error before it owns it. A class of the project does the same with its
         `base`: its body can end with an error, also after it disposed itself.
         Another thread can also free the object while it goes into a constructor.
         Its fault waits for that, since a false variant has only 1 processor.
         If .NET makes such a class, no `new` shows that its constructor ended.
         A writer of JSON frees nothing, and nothing
         in .NET says so. If the object stays in the last 3 of these cases, the
         report names the place. A switch there has no section, and that is right.
OWNED    For each letter that names a place: the text there, with `;` before the
         object. The test has a place of its own only for 'j'.
ACTS     For each letter: the kind, what it adds, and what the place holds then.
         An act on a place needs what it holds.
FORCED   The acts of some cases of each program, so each seed has a kept text, a
         block that comes back, and a value that nobody took.
both     A program of C# and one of C write into the file of 1 case at the same
         time.
NONE     Its case is a program of Python, so no code that counts runs.
RAN      Each language has a case that takes nothing.
alone    Only C# has events and objects, and it has resources too. So a fault that
         breaks a claim about them needs no other language. The faults of LOST
         and RAN are in C# too, and NONE has no language.
STATIC   Gives back a door that nobody opened.
EMPTY    realloc with 0 bytes. Its case has a line of its own.
"""
import collections
import itertools
import re

from instrumenting.drawn_code import TOGETHER
from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

DIFFER = 'the report of the leaks'
PLACED = 'the report %s the place where an object can have got another owner'
LOST, STATUS = 'the report of the leaks is there', 'the run is red if a case is wrong'
NONE = 'a run whose cases reach no counted file is red'
RAN = 'a program that takes nothing has its counted files in the counts'
THINGS = 'a memory', 'an event', 'an object', 'a resource'
VERBS = {'keeps': 'keeps', 'gives': 'gives back', 'calls': 'takes with 0 bytes'}
CLAIMS = (*('%s %s %s that a case %s' % (DIFFER, how, thing, verb) for how in ('lacks', 'has also')
            for thing in THINGS for verb in VERBS.values()), *(PLACED % how for how in ('lacks', 'has also')), LOST,
          STATUS, NONE, RAN)
OPENS = '\t\tusing FileStream file = LockedFile.Open( path );\n'
ENDS = '\t\tusing StreamWriter lines = new( file );\n\t\tint row = 0;\n\n\t\tfile.Position = file.Length;\n'
FAULTS = {
    'a run that counts nothing is green': (
        'instrumenting/resource_leaks.py', 'if empty == len(cases) and files and not unmeasured:', 'if False:', NONE),
    'a file of C# that takes nothing counts as not run': (
        'instrumenting/csharp/changed_copy.py', "text + (COUNTS % path if path in counting else '')", 'text', RAN),
    'a block that comes back does not count': (
        'instrumenting/c/counted_calls.py', "'add' if act == 'take' else 'sub'", "'add' if act == 'take' else 'or'",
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
    'an event of C# keeps nothing': ('syntax/csharp/change/Pairs.cs',
                                     'SyntaxKind.AddAssignmentExpression ) ? 1 : -1',
                                     'SyntaxKind.AddAssignmentExpression ) ? 0 : 0',
                                     DIFFER + ' lacks an event that a case keeps'),
    'a function of .NET gives no new object': (
        'syntax/csharp/change/Resources.cs', '			InvocationExpressionSyntax => IsNew( node, draft ),\n', '',
        DIFFER + ' lacks an object that a case keeps'),
    'an object of C# that owns another one does not free it': (
        'syntax/csharp/change/Owners.cs', 'if ( IsLent( one, draft ) && IsFirst(', 'if ( false && IsFirst(',
        DIFFER + ' has also an object that a case keeps'),
    'a class of the project owns nothing': (
        'instrumenting/runtime/csharp/Counts.cs', 'Give( _makings.Finish( mark ) );',
        'Give( _makings.Finish( mark ) is null ? null : null );',
        DIFFER + ' has also an object that a case keeps'),
    'nobody reads leaveOpen': (
        'syntax/csharp/change/Owners.cs', '? "" : "!" );', '? "" : "true || " );',
        DIFFER + ' lacks an object that a case keeps'),
    'an object has a new owner before the constructor ended': (
        'instrumenting/runtime/csharp/Probe.cs', 'Turn<T>( bool _, T value )\n\t{\n',
        'Turn<T>( bool _, T value )\n\t{\n\t\tFree( value );\n', DIFFER + ' lacks an object that a case keeps'),
    'a class of the project owns its object before its constructor ended': (
        'instrumenting/runtime/csharp/Counts.cs', 'Doubt( place, held );', 'Give( held );',
        DIFFER + ' lacks an object that a case keeps'),
    'a class that disposes itself in its constructor frees nothing': (
        'instrumenting/runtime/csharp/Counts.cs', 'Give( _makings.Drop( maker ) );',
        'Give( _makings.Drop( maker ) is null ? null : null );',
        DIFFER + ' has also an object that a case keeps'),
    'a constructor that goes on in another thread owns nothing': (
        'instrumenting/runtime/csharp/Makings.cs', 'AsyncLocal<', 'ThreadLocal<',
        DIFFER + ' has also an object that a case keeps'),
    'a type parameter with the interface takes nothing': (
        'syntax/csharp/change/Resources.cs', 'return IsAskedFor( open );', 'return false && IsAskedFor( open );',
        DIFFER + ' lacks an object that a case keeps'),
    'an object that another thread frees comes back': (
        'instrumenting/runtime/csharp/Counts.cs', '!_held.TryUpdate( value, one with { Place = place }, one )',
        '(SpinWait.SpinUntil( () => !_held.ContainsKey( value ), 5 ) | true)\n'
        '\t\t\t&& (_held[value] = one with { Place = place }).Path.Length < 0', PLACED % 'has also'),
    'a switch with no section ends the tools': (
        'syntax/csharp/change/Switches.cs', 'node.Sections.Count > 0 && ', '', LOST),
    'Close gives nothing back': (
        'syntax/csharp/change/Resources.cs', 'name.Identifier.Text == "Close"', 'name.Identifier.Text == "Closed"',
        DIFFER + ' has also an object that a case keeps'),
    'nobody names the place of an owner that nothing shows': (
        'instrumenting/resource_leaks.py', '(lent_places(path) if own else ())', '()', PLACED % 'lacks'),
    'a place is named although the object came back': (
        'instrumenting/runtime/csharp/Counts.cs', '_held.TryRemove( value, out Holder one )',
        '_held.TryGetValue( value, out Holder one )', PLACED % 'has also'),
    'a task needs Dispose': (
        'syntax/csharp/change/Resources.cs', '? !IsNeedless( type ) :', '? true :',
        DIFFER + ' has also an object that a case keeps'),
    'the value of a pair of C# does not count': (
        'syntax/csharp/change/Pairs.cs', 'if ( own.Step > 0 && GetValue', 'if ( own.Step > 1 && GetValue',
        DIFFER + ' lacks a resource that a case keeps')}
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
using System.CodeDom.Compiler;
using System.IO;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace {title}Space;

{room}public static class {title}{role}
{{
	private static event Action? Changed;

	private static void Hear()
	{{
	}}

	public static object? Act( int word, object? held )
	{{
		switch ( word | 32 )
		{{
			case 'm':
				return new MemoryStream();
			case 's':
				return new StringReader( "a text" );
			case 'p':
				return File.OpenHandle( Environment.ProcessPath! );
			case 't':
				return new {title}Room();
			case 'r':
				return new StreamReader( File.OpenRead( Environment.ProcessPath! ) );
			case 'h':
				return new {title}Lines( File.OpenRead( Environment.ProcessPath! ) );
			case 'b':
				return {title}.Make{title}( 0 ).GetAwaiter().GetResult();
			case 'd':
				return {title}.Make{title}( 1 ).GetAwaiter().GetResult() ?? held;
			case 'i':
				return {title}.Make{title}( 2 ).GetAwaiter().GetResult() ?? {title}.Make{title}( 3 ).GetAwaiter().GetResult()
					?? held;
			case 'q':
				_ = Activator.CreateInstance( typeof( {title}Lines ), new MemoryStream() );
				return held;
			case 'v':
				return {title}.New{title}<{title}Bare>();
			case 'l':
				using ( StreamReader one = new( File.OpenRead( Environment.ProcessPath! ), leaveOpen: word > 0 ) )
				{{
					return one.BaseStream;
				}}
			case 'c':
				File.OpenRead( Environment.ProcessPath! ).Close();
				return held;
			case 'g':
				try
				{{
					return new StreamWriter( File.OpenRead( Environment.ProcessPath! ) );
				}}
				catch ( ArgumentException )
				{{
					return held;
				}}
			case 'j':
				using ( Utf8JsonWriter one = new( new MemoryStream() ) )
				{{
					return held;
				}}
			case 'a':
				using ( MemoryStream one = new() )
				using ( Utf8JsonWriter two = new( one ) )
				{{
					return held;
				}}
			case 'z':
				{title}.Race{title}();
				return held;
			case 'k':
				_ = Task.FromResult( word );
				_ = Task.Delay( 0 );
				return held;
			case 'w':
				using ( StringReader one = new( "a text" ) )
				{{
					return held;
				}}
			case 'f':
				(held as IDisposable)?.Dispose();
				return null;
			case 'o':
				return {title}.Open{title}( true );
			case 'n':
				return {title}.Open{title}( false ) ?? held;
			case 'x':
				{title}.Close{title}( held );
				return null;
			case 'y':
				{title}.Close{title}( "a door" );
				return held;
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
SHARP_ROOM = '''public readonly struct {title}Room : IDisposable
{{
	public void Dispose()
	{{
	}}
}}

public sealed class {title}Lines( Stream one ) : StreamReader( one );

public class {title}Bare() : StreamReader( new MemoryStream() );

public sealed class {title}Late : {title}Bare
{{
	public {title}Late()
	{{
		Dispose();
		throw new InvalidOperationException( "late" );
	}}
}}

public sealed class {title}Block : StreamReader
{{
	public {title}Block( Stream one, int way ) : base( leaveOpen: way > 3, stream: one )
	{{
		if ( way == 2 )
		{{
			Dispose();
		}}
		if ( way > 0 )
		{{
			throw new InvalidOperationException( "late" );
		}}
	}}
}}

'''
SHARP_DOORS = '''
	public static object? Open{title}( bool fits )
	{{
		return fits ? "a door" : null;
	}}

	private static void Wait{title}( ref int count, int least )
	{{
		for ( int turn = 1; Volatile.Read( ref count ) < least; turn++ )
		{{
			if ( turn % 1000 == 0 )
			{{
				Thread.Yield();
			}}
		}}
	}}

	public static void Race{title}()
	{{
		StringWriter[] all = new StringWriter[2000];
		int count = 0;
		int freed = 0;
		Thread other = new( () =>
		{{
			for ( int at = 0; at < all.Length; at++ )
			{{
				Wait{title}( ref count, at + 1 );
				all[at].Dispose();
				Volatile.Write( ref freed, at + 1 );
			}}
		}} );

		other.Start();
		for ( int at = 0; at < all.Length; at++ )
		{{
			all[at] = new StringWriter();
			Volatile.Write( ref count, at + 1 );
			Thread.SpinWait( at % 40 );
			using IndentedTextWriter one = new( all[at] );
			Wait{title}( ref freed, at + 1 );
		}}
		other.Join();
	}}

	private static async Task<Stream> Read{title}()
	{{
		await Task.Delay( 1 );
		return File.OpenRead( Environment.ProcessPath! );
	}}

	public static async Task<object?> Make{title}( int way )
	{{
		try
		{{
			return way > 2 ? new {title}Late() : new {title}Block( await Read{title}(), way );
		}}
		catch ( InvalidOperationException )
		{{
			return null;
		}}
	}}

	public static T New{title}<T>() where T : IDisposable, new()
	{{
		return new T();
	}}

	public static void Close{title}( object? door )
	{{
#pragma warning disable CS1522
		switch ( door )
		{{
		}}
#pragma warning restore CS1522
		Console.Write( door is null ? "" : " " );
	}}
'''
SHARP_MAIN = '''
	public static void Main( string[] words )
	{{
		object?[] held = new object?[4];

		foreach ( string word in words )
		{{
			int at = word[1] - '0';
			held[at] = word[0] < 'a' ? Act( word[0], held[at] ) : {title}.Act( word[0], held[at] );
		}}
		Console.WriteLine();
		Console.WriteLine( "done" );
	}}
'''
STATIC, EMPTY = 'y', 'z'
ACTS = {'c': {'m': ('memory', 1, 'memory'), 'c': ('memory', 1, 'memory'), 's': ('memory', 1, 'memory'),
              'o': ('{name}_open', 1, 'door'), 'g': ('{name}_room', 1, 'room'), STATIC: ('{name}_open', -1, None)},
        'csharp': {**dict.fromkeys('msptrhlbv', ('disposable', 1, 'disposable')),
                   **dict.fromkeys('kwcaiz', ('disposable', 0, None)),
                   **dict.fromkeys('gjdq', ('disposable', 1, None)),
                   'e': ('event', 1, None), 'u': ('event', -1, None), 'o': ('Open{title}', 1, 'door'),
                   'n': ('Open{title}', 0, None), STATIC: ('Open{title}', -1, None)}}
GIVES = {'c': {'memory': 'f', 'door': 'x', 'room': 'l'}, 'csharp': {'disposable': 'f', 'door': 'x'}}
GIVEN = {'c': {'door': '{name}_open', 'room': '{name}_room'}, 'csharp': {'door': 'Open{title}'}}
KINDS = {'c': ('c', 'h'), 'cxx': ('cpp', 'hpp'), 'csharp': ('cs', None)}
CASES, FORCED = 6, {'c': ('', 's', 'y', 'mf'),
                    'csharp': ('', 'e', 'u', 'o', 'ox', 'y', 'nkw', 'p', 't', 'pftf', 'rfhfca', 'lgj', 'bfdiz', 'qvf')}
OWNED = {'j': 'new( ;new MemoryStream()', 'q': 'StreamReader( ;one )', 'd': 'stream: ;one )'}
PLACE = re.compile(r'^(src/\S+|tests/\S+): (\w+) keeps this object, ', re.M)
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
        self.counts[GIVEN[self.kind].get(kind, kind)] -= 1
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
        kind, count, kept = ACTS[self.kind][letter]
        self.act(letter, at)
        self.counts[kind] += count
        self.held[at] = kept or self.held[at]
        return None

    def take(self, letter):
        kind, count, self.held[0] = ACTS[self.kind][letter]
        self.act(letter, 0)
        self.counts[kind] += count

    def forced(self, letters):
        for letter in letters:
            self.give(0) if self.held[0] and letter == GIVES[self.kind][self.held[0]] else self.take(letter)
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

    def places(self, files):
        found = set()
        for (path, text), (letter, line) in itertools.product(files.items(), OWNED.items()):
            before, _, after = text.partition(line.replace(';', ''))
            before += line.partition(';')[0]
            own = 'J' if path.endswith('Main.cs') else 'j'
            letters = {own} if letter == 'j' else {letter, letter.upper()}
            if after and letters & {*''.join(self.words)}:
                found.add(('%s:%d:%d' % (path, before.count('\n') + 1, len(before) - before.rfind('\n')), self.name))
        return found

    def lines(self, name):
        rows = [(self.name, count, kind.format(name=name, title=title_of(name)))
                for kind, count in self.counts.items() if count]
        return ['%s keeps %d %s' % (case, count, kind) if count > 0 else
                '%s gives back %d %s that it did not take' % (case, -count, kind) for case, count, kind in rows]


def both(draw):
    case = Case(draw, draw.word(), 'c')
    case.words, case.counts = ['m0'], collections.Counter(memory=1, disposable=2)
    return case


def title_of(name):
    return ''.join(part.title() for part in name.split('_'))


def files_for(name, language):
    ending, header = KINDS[language]
    words = {'name': name, 'upper': name.upper(), 'title': title_of(name), 'header': header}
    top, test = 'src/%s/' % name, 'tests/%s/' % name
    if language == 'csharp':
        return {top + words['title'] + '.cs': SHARP.format(
            role='', room=SHARP_ROOM.format(**words), main=SHARP_DOORS.format(**words), **words),
                test + words['title'] + 'Main.cs': SHARP.format(
                    role='Main', room='', main=SHARP_MAIN.format(**words), **words)}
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
            leaks['pairs']['Open' + title_of(name)] = 'Close' + title_of(name)
        else:
            leaks['pairs'][name + '_open'] = name + '_close'
            leaks['kinds'][name + '_room'] = {'takes': {name + '_enter': '*1'}, 'gives': {name + '_leave': '1'}}
        cases += [(name, language, Case(draw, draw.word(), language).drawn()) for _ in range(CASES)]
        cases += [(name, language, Case(draw, draw.word(), language).forced(letters))
                  for letters in FORCED['csharp' if language == 'csharp' else 'c']]
    run = {'csharp': ['{csharp_run}', '{out}/%s.dll'], TOGETHER: [
        '{python}', '-c', TOGETHER, '{csharp_run}', '{out}/%s.dll' % names['csharp'], 'm0', '{out}/%s{exe}']}
    cases += [(name, TOGETHER, both(draw)) for language, name in names.items() if language != 'csharp']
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
            'claims': {'status': 0, 'line': ['done']},
            'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}}
    root = world.folder('project', project.changed(more=(*project.more, (
        'tests/cases/main.toml', 'code = ["src/*/*"]\n' + toml_text({'case': [case]})))))
    said = world.run(root, 'test', '--leaks')
    claim(said.status == 1 and 'no case ran a counted file' in said.text, '%s: %d: %s' % (
        NONE, said.status, said.text[-900:]))
    world.need_good(root, 'test', '--leaks', '--unmeasured')


def holds(draw, world):
    alone = world.aimed in (LOST, NONE, RAN) or any(thing in world.aimed for thing in THINGS[1:])
    project, cases = project_of(draw, draw.order(('csharp', *(() if alone else (('c', 'cxx')[int(draw.seed) % 2],)))))
    if world.aimed in ('', NONE):
        reaches_none(draw.inner('none'), world, project)
    said = world.run(world.folder('project', project), 'test', '--leaks')
    claim('leaks: %d cases, ' % len(cases) in said.text, '%s: %s' % (LOST, said.text[-3000:]))
    claim('ran no counted file' not in said.text, '%s: %s' % (RAN, said.text[-900:]))
    empty = {case.name for *_, case in cases if case.empty}
    wanted = {line for name, _, case in cases for line in case.lines(name) if case.name not in empty}
    wanted |= {'%s calls realloc with 0 bytes' % name for name in empty}
    found = {line for line in LINE.findall(said.text)
             if line.partition(' ')[0] not in empty or line.endswith('0 bytes')}
    claim(found == wanted, *('%s %s %s: %s' % (DIFFER, how, thing_of(line), line) for how, lines in (
        ('lacks', wanted - found), ('has also', found - wanted)) for line in sorted(lines)))
    named, places = {*PLACE.findall(said.text)}, {one for name, language, case in cases if language == 'csharp'
                                                  for one in case.places(files_for(name, language))}
    claim(named == places, *('%s: %s' % (PLACED % how, sorted(some)) for how, some in (
        ('lacks', places - named), ('has also', named - places)) if some))
    claim(said.status == bool(wanted), '%s: %d faults, status %d' % (STATUS, len(wanted), said.status))
    return repr([(case.words, sorted(case.lines(name))) for name, _, case in cases])
