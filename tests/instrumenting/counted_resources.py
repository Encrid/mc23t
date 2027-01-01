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
         Another thread can also free the object after it went into a constructor.
         The first question for the format of the writer orders that, and waits
         for its end. The fault asks between its look at the object and its write,
         so the object comes back then. Else the program asks later.
         If .NET makes such a class, no `new` shows that its constructor ended.
         A writer of JSON frees nothing, and nothing
         in .NET says so. If the object stays in the last 3 of these cases, the
         report names the place. A switch there has no section, and that is right.
OWNED    For each letter that names a place: the text there, with `;` before the
         object. The test has a place of its own only for 'j'.
ALONE    Each has a file of its own, with nothing else that counts. A file that
         only takes is the one that keeps something, so its counts have to come.
ACTS     For each letter: the kind, what it adds, and what the place holds then.
         An act on a place needs what it holds.
FORCED   The acts of some cases of each program, so each seed has a kept text, a
         block that comes back, and a value that nobody took.
both     2 programs of C# and one of C write into the file of 1 case. The word `?`
         makes a program of C# wait, and the one of C starts and ends in that
         time: TOGETHER. So its counts stand between the first line of the others
         and their last one. A run for BOTH has only this case and 1 more of each
         language.
NONE     Its case is a program of Python, so no code that counts runs.
RAN      Each language has a case that takes nothing.
alone    Only C# has events and objects, and it has resources too. So a fault that
         breaks a claim about them needs no other language. The faults of LOST
         and RAN are in C# too, and NONE has no language.
parts    `told` is what TOLD and EARLY need, and `kept` all the rest. A fault
         needs only its own part, and 1 case more.
TOLD     A program ends with no counts, or a program that is not ours loads the
         library. A crash that the case states is no fault.
EARLY    2 cases of each language: a case starts its program 2 times, and 1 of them ends with no counts. The
         other tells the counts of the same files, so it is no fault. In C and
         C++, a different child has a file of its own too, and that is a fault.
STATIC   Gives back a door that nobody opened.
EMPTY    realloc with 0 bytes. Its case has a line of its own.
"""
import collections
import itertools
import re
import sys

from instrumenting.drawn_code import TOGETHER
from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

DIFFER = 'the report of the leaks'
PLACED = 'the report %s the place where an object can have got another owner'
LOST, STATUS = 'the report of the leaks is there', 'the run is red if a case is wrong'
BOTH = 'programs that run at the same time all tell their counts'
NONE = 'a run whose cases reach no counted file is red'
RAN = 'a program that takes nothing has its counted files in the counts'
TOLD = 'the report %s a program whose counts never came'
EARLY = 'the run names each case whose child ended early'
THINGS = 'a memory', 'an event', 'an object', 'a resource'
VERBS = {'keeps': 'keeps', 'gives': 'gives back', 'calls': 'takes with 0 bytes'}
CLAIMS = (*('%s %s %s that a case %s' % (DIFFER, how, thing, verb) for how in ('lacks', 'has also')
            for thing in THINGS for verb in VERBS.values()), *(PLACED % how for how in ('lacks', 'has also')), LOST,
          STATUS, NONE, RAN, *(TOLD % how for how in ('lacks', 'has also')), EARLY, BOTH)
SORTS = '\t\tArray.Sort( _rows, Compare );'
FAULTS = {
    'a file of C and C++ does not tell that it began': (
        'instrumenting/c/code_rewriter.py', '    if (%(p)sinto)\n', '    if (%(p)sinto && !%(p)sname[0])\n',
        TOLD % 'lacks'),
    'a program of C# does not tell that it began': (
        'instrumenting/runtime/csharp/Counts.cs', 'CountPage.WriteState( _path, "began ", _name );', '',
        TOLD % 'lacks'),
    'a library of C# does not tell that nobody listens': (
        'instrumenting/runtime/csharp/Probe.cs', '\t\tHear( path );\n\t\tforeach', '\t\tforeach', TOLD % 'lacks'),
    'a program of C# does not tell that it ended': (
        'instrumenting/runtime/csharp/Counts.cs', 'CountPage.WriteState( _path, _name, " ended" );', '',
        TOLD % 'has also'),
    'a crash that the case states is a fault': (
        'instrumenting/resource_leaks.py', '[] if crashes else said_places(name, begun', 'said_places(name, begun',
        TOLD % 'has also'),
    'a case is told if 1 of its files is': (
        'instrumenting/resource_leaks.py', 'begun = sorted({*lines_with(path, BEGAN)} - {*told_files(path)})',
        'begun = [] if told_files(path).keys() & {*lines_with(path, BEGAN)} else sorted({*lines_with(path, BEGAN)})',
        TOLD % 'lacks'),
    'each program of a case has to tell its counts': (
        'instrumenting/resource_leaks.py', 'begun = sorted({*lines_with(path, BEGAN)} - {*told_files(path)})',
        'begun = sorted(collections.Counter(lines_with(path, BEGAN)) - told_files(path))', TOLD % 'has also'),
    'nobody tells that a child ended early': (
        'instrumenting/resource_leaks.py', 'faults + early_told(cases)', 'faults', EARLY),
    'a run that counts nothing is green': (
        'instrumenting/resource_leaks.py', 'if empty == len(cases) and files and not unmeasured:', 'if False:', NONE),
    'a file of C# that takes nothing counts as not run': (
        'instrumenting/csharp/changed_copy.py', "text + (COUNTS % path if counts else '')", 'text', RAN),
    'a file of C# that only makes objects does not count': (
        'syntax/csharp/change/Draft.cs', 'Counts = true;', 'Counts |= kind != "disposable";',
        DIFFER + ' lacks an object that a case keeps'),
    'a file of C# that only opens a door does not count': (
        'syntax/csharp/change/Draft.cs', 'Counts = true;', 'Counts |= kind is "disposable" or "event";',
        DIFFER + ' lacks a resource that a case keeps'),
    'a block that comes back does not count': (
        'instrumenting/c/counted_calls.py', "'add' if act == 'take' else 'sub'", "'add' if act == 'take' else 'or'",
        DIFFER + ' has also a memory that a case keeps'),
    'nobody says what came back and was not taken': (
        'instrumenting/resource_leaks.py', 'elif count < 0:', 'elif count < -99:',
        DIFFER + ' lacks a resource that a case gives back'),
    'strdup takes no memory': ('instrumenting/c/counted_calls.py', "'aligned_alloc', 'strdup', 'strndup'), ('take'",
                               "'aligned_alloc', 'strndup'), ('take'", DIFFER + ' lacks a memory that a case keeps'),
    'a program of C# writes its counts where another one wrote': (
        'instrumenting/runtime/csharp/CountPage.cs', SORTS,
        '\t\tbyte[] all = new byte[file.Length];\n\t\tfile.Position = 0;\n\t\tfile.ReadExactly( all );\n'
        '\t\tstring text = System.Text.Encoding.UTF8.GetString( all );\n'
        '\t\tint own = text.LastIndexOf( "began " + typeof( CountPage ).Assembly.GetName().Name + "\\n",\n'
        '\t\t\tStringComparison.Ordinal );\n\t\tfile.SetLength( text.IndexOf( \'\\n\', own ) + 1 );\n'
        '\t\tfile.Position = file.Length;\n' + SORTS, BOTH),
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
        '(((value as System.IO.TextWriter)?.FormatProvider.GetFormat( typeof( Counts ) ) is not null)\n'
        '\t\t\t| ((_held[value] = one with { Place = place }).Path.Length < 0))', PLACED % 'has also'),
    'a switch with no section ends the tools': (
        'syntax/csharp/change/Switches.cs', 'node.Sections.Count > 0 && ', '',
        'Specified argument was out of the range of valid values.', LOST),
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

        if (words[i][0] == '!') {{
            puts("done");
            fflush(stdout);
            if (at)
                __builtin_trap();
            _Exit(0);
        }}
        held[at] = words[i][0] < 'a' ? act(words[i][0], held[at]) : {name}_act(words[i][0], held[at]);
    }}
    return (puts("done") < 0);
}}
'''
SHARP = '''using System;
using System.CodeDom.Compiler;
using System.IO;
using System.Runtime.InteropServices;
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

	private sealed class Order{title} : IFormatProvider
	{{
		private readonly Action _free;
		private int _asked;

		public Order{title}( Action free )
		{{
			_free = free;
		}}

		public object? GetFormat( Type? formatType )
		{{
			if ( Interlocked.Exchange( ref _asked, 1 ) == 0 )
			{{
				Thread other = new( () => _free() );

				other.Start();
				other.Join();
			}}
			return null;
		}}
	}}

	public static void Race{title}()
	{{
		StringWriter[] all = new StringWriter[1];
		Order{title} order = new( () => all[0].Dispose() );

		all[0] = new StringWriter( order );
		using IndentedTextWriter one = new( all[0] );
		_ = order.GetFormat( null );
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
	[DllImport( "ucrtbase", EntryPoint = "_exit" )]
	private static extern void EndWindows( int status );

	[DllImport( "libc", EntryPoint = "_exit" )]
	private static extern void EndLinux( int status );

	private static void End()
	{{
		Console.WriteLine();
		Console.WriteLine( "done" );
		Console.Out.Flush();
		if ( OperatingSystem.IsWindows() )
		{{
			EndWindows( 0 );
		}}
		EndLinux( 0 );
	}}
	public static void Main( string[] words )
	{{
		object?[] held = new object?[4];

		foreach ( string word in words )
		{{
			int at = word[1] - '0';

			if ( word[0] == '!' )
			{{
				End();
			}}
			if ( word[0] == '?' )
			{{
				Console.WriteLine( "waits" );
				_ = Console.In.ReadLine();
				continue;
			}}
			held[at] = word[0] < 'A' ? Take( word[0], held[at] ) : word[0] < 'a' ? Act( word[0], held[at] )
				: {title}.Act( word[0], held[at] );
		}}
		Console.WriteLine();
		Console.WriteLine( "done" );
	}}

	private static object? Take( int word, object? held )
	{{
		_ = word switch
		{{
			'1' => {title}Alone1.Take(),
			'2' => {title}Alone2.Take(),
			'3' => {title}Alone3.Take(),
			'4' => {title}Alone4.Take(),
			'5' => {title}Alone5.Take(),
			'6' => {title}Alone6.Take(),
			_ => {title}Alone7.Take(),
		}};
		return held;
	}}
'''
ALONE_FILE = '''using System;
using System.IO;

namespace {title}Space;

public static class {title}Alone{at}
{{
	private static event Action? Changed;

	public static object? Take()
	{{
		{line}
		return Changed;
	}}
}}
'''
ALONE = {'1': ('disposable', 1, 'object made = new StringReader( "a" ); if ( made is not null ) {{ return made; }}'),
         '2': ('disposable', 1, 'StringReader made = new( "a" ); if ( made.Peek() > 0 ) {{ return made; }}'),
         '3': ('disposable', 1, 'object made = File.OpenHandle( Environment.ProcessPath! ); if ( made is not null ) '
                                '{{ return made; }}'),
         '4': ('event', 1, 'Changed += Console.WriteLine;'),
         '5': ('Open{title}', 1, 'object? made = {title}.Open{title}( true ); if ( made is not null ) '
                                 '{{ return made; }}'),
         '6': ('Open{title}', 1, '{title}.Open{title}( true );'),
         '7': ('Open{title}', -1, '{title}.Close{title}( "a door" );')}
STATIC, EMPTY = 'y', 'z'
ACTS = {'c': {'m': ('memory', 1, 'memory'), 'c': ('memory', 1, 'memory'), 's': ('memory', 1, 'memory'),
              'o': ('{name}_open', 1, 'door'), 'g': ('{name}_room', 1, 'room'), STATIC: ('{name}_open', -1, None)},
        'csharp': {**dict.fromkeys('msptrhlbv', ('disposable', 1, 'disposable')),
                   **dict.fromkeys('kwcaiz', ('disposable', 0, None)),
                   **dict.fromkeys('gjdq', ('disposable', 1, None)),
                   'e': ('event', 1, None), 'u': ('event', -1, None), 'o': ('Open{title}', 1, 'door'),
                   'n': ('Open{title}', 0, None), STATIC: ('Open{title}', -1, None),
                   **{at: (kind, count, None) for at, (kind, count, _) in ALONE.items()}}}
GIVES = {'c': {'memory': 'f', 'door': 'x', 'room': 'l'}, 'csharp': {'disposable': 'f', 'door': 'x'}}
GIVEN = {'c': {'door': '{name}_open', 'room': '{name}_room'}, 'csharp': {'door': 'Open{title}'}}
KINDS = {'c': ('c', 'h'), 'cxx': ('cpp', 'hpp'), 'csharp': ('cs', None)}
CASES, FORCED = 6, {'c': ('', 's', 'y', 'mf'),
                    'csharp': ('', 'e', 'u', 'o', 'ox', 'y', 'nkw', 'p', 't', 'pftf', 'rfhfca', 'lgj', 'bfdiz', 'qvf',
                               *ALONE)}
OWNED = {'j': 'new( ;new MemoryStream()', 'q': 'StreamReader( ;one )', 'd': 'stream: ;one )'}
PLACE = re.compile(r'^(src/\S+|tests/\S+): (\w+) keeps this object, ', re.M)
NEVER = re.compile(r'^leaks: (\w+): .+? (?:began and told no counts|ran, and the program that loaded it)', re.M)
EARLY_CASES = re.compile(r'^leaks: at least (\d+) programs ended early, .+: (.+?)(?: and (\d+) more)?$', re.M)
TWICE = '''import subprocess, sys
at = sys.argv.index('--')
sys.exit(any([subprocess.run(one).returncode for one in (sys.argv[1:at], sys.argv[at + 1:])]))'''
CHILD = '''#include "{name}.{header}"

#include <stdlib.h>

int main(void)
{{
    {name}_close(malloc(8));
    _Exit(0);
}}
'''
FOREIGN = '''
[kinds.foreign]
output = "{name}.dll"
steps = [
    { run = ["{csharp_run}", "{csc}/csc.dll", "-target:exe", "{csharp}", "{csharp_optimize}", "{flags}", "{references}",
             "{linked}", "{csharp_usings}", "-out:{output}", "{sources}"] },
]
'''
LOADER = '''public static class Loader
{{
	public static void Main()
	{{
		_ = {title}Space.{title}Held.Take();
		System.Console.WriteLine();
		System.Console.WriteLine( "done" );
	}}
}}
'''
HELD = '''using System.IO;

namespace {title}Space;

public static class {title}Held
{{
	public static object Take()
	{{
		return new StringReader( "a text" );
	}}
}}
'''
COUNTED = re.compile(r'^src/\S+(?: -?\d+)+$', re.M)
TRAP = 0xc000001d if sys.platform == 'win32' else -4
LINE = re.compile(r'^leaks: (\w+ (?:keeps|gives back|calls realloc) .+)$', re.M)


class Case:
    def __init__(self, draw, name, language):
        self.draw, self.name, self.kind = draw, name, 'csharp' if language == 'csharp' else 'c'
        self.words, self.held, self.counts, self.empty = [], [None] * 4, collections.Counter(), False
        self.is_untold, self.is_early, self.status, self.run = False, False, 0, None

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
            if self.held[0] and letter == GIVES[self.kind][self.held[0]]:
                self.give(0)
            else:
                self.take(letter)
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


def untold(draw, name, language):
    first, second = (Case(draw, draw.word(), language) for _ in range(2))
    first.words, first.is_untold = ['!0'], True
    if language == 'csharp':
        second.run, second.is_untold = ['{csharp_run}', '{out}/%s_loader.dll' % name], True
    else:
        second.words, second.status = ['!1'], TRAP
    whole = ['{csharp_run}', '{out}/%s.dll' % name] if language == 'csharp' else ['{out}/%s{exe}' % name]
    *early, apart = (Case(draw, draw.word(), language) for _ in range(3))
    for case in early:
        case.is_early, case.run = True, ['{python}', '-c', TWICE, *whole, '--', *whole, '!0']
    apart.is_untold = True
    apart.run = ['{python}', '-c', TWICE, *whole, '--', '{out}/%s_child{exe}' % name]
    return (first, second, *early) if language == 'csharp' else (first, second, *early, apart)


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
        return {**{top + '%sAlone%s.cs' % (words['title'], at): ALONE_FILE.format(
            at=at, line=line.format(**words), **words) for at, (*_, line) in ALONE.items()},
                top + words['title'] + '.cs': SHARP.format(
            role='', room=SHARP_ROOM.format(**words), main=SHARP_DOORS.format(**words), **words),
                test + words['title'] + 'Main.cs': SHARP.format(
                    role='Main', room='', main=SHARP_MAIN.format(**words), **words)}
    return {top + '%s.%s' % (name, header): HEADER.format(**words),
            top + '%s_doors.%s' % (name, ending): DOORS.format(**words),
            top + '%s.%s' % (name, ending): USES.format(**words) + ACT.format(
                head='void *%s_act(int word, void *held)' % name, **words),
            'tests/%s_child/child.%s' % (name, ending): CHILD.format(**words),
            test + '%s_main.%s' % (name, ending): USES.format(**words) + ACT.format(
                head='static void *act(int word, void *held)', **words) + MAIN.format(**words)}


def written_cases(run, cases):
    return 'code = ["src/*/*"]\n' + toml_text({'case': [
        {'name': case.name,
         'run': case.run or [one.replace('%s', name) for one in run.get(language, ['{out}/%s{exe}'])] + case.words,
         'process': 'command', 'kind': 'whole', 'catches': 'a value that nobody gives back',
         'claims': {'status': case.status, 'line': ['done']},
         'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}}
        for name, language, case in cases]})


def project_of(draw, languages, parts):
    files, cases, artifacts, leaks, names = {}, [], [], {'pairs': {}, 'kinds': {}}, {}
    for language in languages:
        name = names[language] = draw.word()
        mine = files_for(name, language)
        files.update(mine)
        artifacts.append({'name': name, 'kind': 'program', 'test': True, 'include': ['src/' + name],
                          'sources': [path for path in mine
                                      if not path.endswith(('.h', '.hpp')) and '_child/' not in path]})
        if language == 'csharp':
            del artifacts[-1]['include']
            top, words = 'src/%s_held/%sHeld.cs' % (name, title_of(name)), {'title': title_of(name)}
            files.update({top: HELD.format(**words), 'tests/%s_loader/Loader.cs' % name: LOADER.format(**words),
                          '.toolchain/config/kinds.toml': FOREIGN})
            artifacts += [{'name': name + '_held', 'kind': 'library', 'test': True, 'sources': [top]},
                          {'name': name + '_loader', 'kind': 'foreign', 'test': True, 'sources': [
                              'tests/%s_loader/Loader.cs' % name], 'link': ['{out}/%s_held.dll' % name]}]
            leaks['pairs']['Open' + title_of(name)] = 'Close' + title_of(name)
        else:
            artifacts.append({'name': name + '_child', 'kind': 'program', 'test': True, 'include': ['src/' + name],
                              'sources': [path for path in mine if '_child/' in path or '_doors.' in path]})
            leaks['pairs'][name + '_open'] = name + '_close'
            leaks['kinds'][name + '_room'] = {'takes': {name + '_enter': '*1'}, 'gives': {name + '_leave': '1'}}
        cases += [(name, language, Case(draw, draw.word(), language).drawn())
                  for _ in range(CASES if 'kept' in parts else 1)]
        cases += [(name, language, Case(draw, draw.word(), language).forced(letters))
                  for letters in FORCED['csharp' if language == 'csharp' else 'c'] if 'kept' in parts]
        cases += [(name, language, case) for case in untold(draw, name, language) if 'told' in parts]
    run = {'csharp': ['{csharp_run}', '{out}/%s.dll'], TOGETHER: [
        '{python}', '-c', TOGETHER, '-', '{csharp_run}', '{out}/%s.dll' % names['csharp'], 'm0', '?0', '{out}/%s{exe}']}
    cases += [(name, TOGETHER, both(draw)) for language, name in names.items() if language != 'csharp']
    artifacts = [one for one in artifacts if 'told' in parts or one['name'] in names.values()]
    files['.toolchain/config/artifacts.toml'] = toml_text({'artifact': artifacts}) + toml_text({'leaks': leaks})
    files['tests/cases/main.toml'] = written_cases(run, cases)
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
    ends = world.aimed in (*(TOLD % how for how in ('lacks', 'has also')), EARLY)
    parts = ('kept', 'told') if not world.aimed else ('told',) if ends else () if world.aimed == BOTH else ('kept',)
    project, cases = project_of(
        draw, draw.order(('csharp', *(() if alone else (('c', 'cxx')[int(draw.seed) % 2],)))), parts)
    if world.aimed in ('', NONE):
        reaches_none(draw.inner('none'), world, project)
    root = world.folder('project', project)
    said = world.run(root, 'test', '--leaks')
    claim('leaks: %d cases, ' % len(cases) in said.text, '%s: %s' % (LOST, said.text[-3000:]))
    counts = [path.read_text(encoding='utf-8') for path in (root / 'build' / 'leaks').rglob('*.leaks')]
    bare = [text for text in counts if ' ended\n' in text and not COUNTED.search(text)]
    claim(counts and not bare, '%s: %s' % (RAN, bare[:3]))
    empty = {case.name for *_, case in cases if case.empty}
    wanted = {line for name, _, case in cases for line in case.lines(name) if case.name not in empty}
    wanted |= {'%s calls realloc with 0 bytes' % name for name in empty}
    found = {line for line in LINE.findall(said.text)
             if line.partition(' ')[0] not in empty or line.endswith('0 bytes')}
    pairs = {case.name for _, language, case in cases if language == TOGETHER}
    lost = sorted(line for line in wanted - found if line.partition(' ')[0] in pairs)
    wrong = ['%s: not %s' % (BOTH, lost)] * bool(lost) + ['%s %s %s: %s' % (DIFFER, how, thing_of(line), line)
        for how, lines in (('lacks', wanted - found), ('has also', found - wanted)) for line in sorted(lines)]
    claim(not wrong, *wrong)
    named, places = {*PLACE.findall(said.text)}, {one for name, language, case in cases if language == 'csharp'
                                                  for one in case.places(files_for(name, language))}
    claim(named == places, *('%s: %s' % (PLACED % how, sorted(some)) for how, some in (
        ('lacks', places - named), ('has also', named - places)) if some))
    never, silent = {*NEVER.findall(said.text)}, {case.name for *_, case in cases if case.is_untold}
    claim(never == silent, *('%s: %s' % (TOLD % how, sorted(some)) for how, some in (
        ('lacks', silent - never), ('has also', never - silent)) if some))
    early, told = {case.name for *_, case in cases if case.is_early}, EARLY_CASES.findall(said.text)
    count, names, more = told[0] if told else ('0', '', '')
    names = names.split(', ') if names else []
    claim(int(count) == len(early) == len(names) + int(more or 0) and {*names} <= early and len(names) < 4,
          '%s: %s: %s' % (EARLY, sorted(early), told))
    claim(said.status == bool(wanted or never), '%s: %d faults, status %d' % (STATUS, len(wanted), said.status))
    return repr([(case.words, sorted(case.lines(name))) for name, _, case in cases])
