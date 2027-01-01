# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""refused_rows: a row of a program of C# refuses a call, also in a library that
the program loads after it made its Rows.

Each row reads a file some times, and `+refuse` names the number of the read that
fails. The reads stand in a library, and the first answer says that the library
was not there when Rows was made. swept_calls has the same rows for C.

STOPPED   The input comes with no table here, so only the program can see that
          its case has no sweep.
CHECKED   The table shows it, so no program starts. This is so in each language.
answered  What the reads of a row give: 1 for a whole one, 0 for the refused one.
"""
from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

LATE = 'a row refuses a call of a library that comes after Rows'
STOPPED = 'a program that can refuse nothing stops at a row that asks for it'
CHECKED = 'a table that refuses a call and has no sweep is refused'
NOBODY = 'the run judges each case'
CLAIMS = LATE, STOPPED, CHECKED, NOBODY
ROWS = 'testing/runtime/csharp/Rows.cs'
FAULTS = {
    'Rows takes no plan although a library has a probe': (
        ROWS, 'return asked is IList functions ? (functions[0] as Delegate)?.Target as Plan : null;',
        'return asked is IList { Count: 9 } ? null : new Plan();', LATE),
    'a library that comes later has no plan': (
        'instrumenting/runtime/csharp/Host.cs', 'links.Attach( loaded.LoadedAssembly )', '_ = loaded', LATE),
    'a row that can refuse nothing goes on': (
        ROWS, 'Environment.FailFast( "a row has +refuse, and its case has no sweep, so no call can fail" );',
        '_first = 2;\n\t\t\t\treturn;', STOPPED),
    'no table with +refuse is refused': (
        'testing/case_files.py', "return row.get('in', '').split()[:1] == [REFUSE]", 'return False', CHECKED)}
LIBRARY = '''using System.IO;

namespace {title}Space;

public static class {title}Files
{{
	public static int Take()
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
}}
'''
MAIN = '''using System;
using System.Globalization;
using System.Reflection;
using System.Runtime.CompilerServices;
using {title}Space;
using Toolchain;

public static class {title}Main
{{
	public static void Main()
	{{
		using Rows rows = new();
		string there = "late";

		foreach ( Assembly one in AppDomain.CurrentDomain.GetAssemblies() )
		{{
			there = one.GetName().Name == "{library}" ? "early" : there;
		}}
		while ( rows.Read() )
		{{
			Console.Write( there );
			for ( int i = int.Parse( rows[0], CultureInfo.InvariantCulture ); i > 0; i-- )
			{{
				Console.Write( ' ' );
				Console.Write( TakeOne() );
			}}
			Console.WriteLine();
		}}
	}}

	[MethodImpl( MethodImplOptions.NoInlining )]
	private static int TakeOne()
	{{
		return {title}Files.Take();
	}}
}}
'''
CALL, MARK = 'ReadAllText', '+refuse %s=%d %d'


def answered(count, refused):
    return 'late' + ''.join(' %d' % (at != refused) for at in range(1, count + 1))


def rows_of(draw):
    rows = []
    for number in range(3):
        count = 2 + draw.below(4)
        at = 1 + draw.below(count)
        rows += [{'name': 'refused %d' % number, 'in': MARK % (CALL, at, count),
                  'claims': {'line': [answered(count, at)]}, 'false': {'in': str(count), 'breaks': 'line'}},
                 {'name': 'whole %d' % number, 'in': str(count), 'claims': {'line': [answered(count, 0)]},
                  'false': {'in': MARK % (CALL, at, count), 'breaks': 'line'}}]
    return rows


def project_of(draw, name, case):
    title = ''.join(part.title() for part in name.split('_'))
    words = {'title': title, 'library': name + '_files'}
    paths = 'src/%s/%sFiles.cs' % (name, title), 'tests/%s/%sMain.cs' % (name, title)
    artifacts = [{'name': words['library'], 'kind': 'library', 'sources': [paths[0]]},
                 {'name': name, 'kind': 'program', 'test': True, 'sources': [paths[1]],
                  'link': ['{out}/%s.dll' % words['library']]}]
    return Project(draw.word(), (), (
        (paths[0], LIBRARY.format(**words)), (paths[1], MAIN.format(**words)),
        ('.toolchain/config/artifacts.toml', toml_text({'artifact': artifacts})),
        ('tests/cases/main.toml', 'code = ["src/*/*"]\n' + toml_text({'case': [case]}))))


def holds(draw, world):
    name, rows = draw.word(), rows_of(draw)
    case = {'name': 'table', 'run': ['{csharp_run}', '{out}/%s.dll' % name], 'kind': 'whole',
            'catches': 'a refusal that comes to nobody', 'claims': {'status': 0}}
    said = world.run(world.folder('late', project_of(draw, name, {**case, 'sweep': [CALL], 'rows': rows})), 'test')
    claim('written' in said.text, '%s: %s' % (NOBODY, said.text[-3000:]))
    claim(said.status == 0, '%s: %s' % (LATE, said.text[-3000:]))
    said = world.run(world.folder('bare', project_of(draw, name, {**case, 'rows': rows})), 'test')
    claim(said.status != 0 and 'states no sweep' in said.text, '%s: %s' % (CHECKED, said.text[-3000:]))
    given = {**case, 'process': 'command', 'stdin': rows[0]['in'] + '\n',
             'false': {'stdin': 'none\n', 'breaks': 'status'}}
    said = world.run(world.folder('given', project_of(draw, name, given)), 'test')
    claim(said.status != 0 and 'its case has no sweep' in said.text, '%s: %s' % (STOPPED, said.text[-3000:]))
    return repr(rows)
