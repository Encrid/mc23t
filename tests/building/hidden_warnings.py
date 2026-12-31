# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""hidden_warnings: a warning stops the build, and no setting of a project can hide it.

Each seed has all languages. The rule puts 1 fault, for which the compiler only
warns, into a program of each language, and builds it. The build must fail and name the file and the line. It
must make none of the programs, since 1 that fails can hide 1 that does not.
Then each program gets a way to hide the warning. If the build is now silent,
the checks must name that way.

FAULTY  For each language, functions that the compiler warns of. `!` starts the
        line of the warning. A number makes the name new.
FLAGS   For each language, flags that hide such a warning.
hidden  The ways: a flag of the artifact, of its kind, of a list of the project,
        a line of the source, and a kind with no flags of the language. A
        folder of the system hides a warning only if a header of C or C++ has it.
        Each seed has a kind with no flags, and a flag.
STYLES  The check that reads the source of a language.
"""
import re
from pathlib import Path

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.small_projects import artifact_of, draw_project, files_of
from projects.toml_text import toml_text

NATIVE = ('int32_t narrow_%d(int64_t number);\nint32_t narrow_%d(int64_t number)\n{\n!    return (number);\n}\n',
          'int32_t kept_%d(int32_t number);\nint32_t kept_%d(int32_t number)\n{\n!    int32_t left = 1;\n\n'
          '    return (number);\n}\n')
INLINE = tuple('[[maybe_unused]] static inline ' + text.partition('\n')[2] for text in NATIVE)
UNUSED = """
public static class Kept%d
{
	public static int Of%d( int number )
	{
!		int left;

		return number;
	}
}
"""
EMPTY = """
public static class Empty%d
{
	public static string Of%d()
	{
!		return null;
	}
}
"""
FAULTY = {'c': NATIVE, 'cxx': NATIVE, 'csharp': (UNUSED, EMPTY),
          'slang': ('\nint narrow_%d_%d(int64_t number)\n{\n!    return number;\n}\n',)}
FLAGS = {'c': ('-w', '-Wno-everything', '-Wno-error', '-Wno-conversion', '-Wno-unused-variable'),
         'csharp': ('-nowarn:CS0168,CS8603', '-warnaserror-', '-warn:0', '/nowarn:CS0168,CS8603'),
         'slang': ('-warnings-disable 30081',)}
FLAGS['cxx'] = FLAGS['c']
PRAGMAS = {'c': '#pragma clang diagnostic ignored "-Weverything"\n', 'csharp': '#pragma warning disable\n',
           'slang': '#pragma warning(disable: 30081)\n'}
PRAGMAS['cxx'] = PRAGMAS['c']
KINDS = {
    'c': '"{zig}", "cc", "-target", "{triple}", "-std=c23", %s"{include}", "{sources}", "-o", "{output}"',
    'cxx': '"{zig}", "c++", "-target", "{triple}", "-std=c++23", "-nostdlib++", %s"{include}", '
           '"{sources}", "-o", "{output}"',
    'csharp': '"{dotnet}", "exec", "{csc}/csc.dll", "-target:exe", "-nologo", "-noconfig", "-nostdlib+", %s'
              '"{references}", "-out:{output}", "{sources}"',
    'slang': '"{slangc}", "-target", "spirv", "-profile", "spirv_1_6", "-fvk-use-entrypoint-name", %s"{include}", '
             '"{sources}", "-o", "{output}"'}
ENDS = {'c': '{exe}', 'cxx': '{exe}', 'csharp': '.dll', 'slang': '.spv'}
STYLES = {'c': 'style', 'cxx': 'cxx_style', 'csharp': 'csharp_style', 'slang': 'slang_style'}
SAID = {'c': 'a #pragma: A4', 'cxx': 'a #pragma: A4', 'csharp': 'Pragma', 'slang': '#pragma changes'}
GREEN, HIDDEN = 'a warning does not stop the build', 'nobody names what hides the warning'
FLAG, BARE = HIDDEN + ' by a flag', HIDDEN + ' by a kind with no flags'
CLAIMS = (*(GREEN + ' in ' + language for language in FAULTY), FLAG, BARE, HIDDEN + ' by a line of the source')
FAULTS = {
    'a warning of C is no error': ('toolchain.toml', '"-Wformat=2", "-Werror"]', '"-Wformat=2"]', GREEN + ' in c'),
    'a warning of C# is no error': ('toolchain.toml', ' "-warnaserror+",', '', GREEN + ' in csharp'),
    'a warning of a shader is no error': ('toolchain.toml', ' "-warnings-as-errors", "all",', '', GREEN + ' in slang'),
    'a flag that hides is permitted': (
        'checks/project/compiler_flags.py', "yield from ('%s hides a fault of our own code: remove it' % flag\n",
        "yield from ('%s hides a fault of our own code: remove it' % flag if False else ''\n", FLAG),
    'a kind with no flags is permitted': (
        'checks/project/compiler_flags.py', 'if compiles and absent and compiler_of(command):', 'if False:', BARE)}


def faulty(draw, program):
    row, words = LANGUAGES[program.language], program.words()
    in_part = bool(row.near) and draw.happens()
    path, text = (one.format(**words) for one in (row.part if in_part else row.source))
    more = draw.pick(INLINE if in_part and program.language in ('c', 'cxx') else FAULTY[program.language])
    more = more.replace('%d', str(program.number))
    if text.endswith('#endif\n'):
        text = text[:-len('#endif\n')] + '\n' + more + '\n#endif\n'
    elif program.language in ('c', 'cxx'):
        text = text.replace('int main(', more + '\nint main(')
    else:
        text += more
    line = next(at for at, one in enumerate(text.split('\n'), 1) if one.startswith('!'))
    return path, text.replace('\n!', '\n'), line


def places(text, path, line):
    return re.search(r'%s\D{1,3}%d\b' % (re.escape(path.rpartition('/')[2]), line), text)


def hidden(draw, program, path, at):
    language, name, tables = program.language, program.name, {}
    ways = ['artifact', 'list', 'kind', 'pragma', 'bare'] + ['system'] * ('/far/' in path and language in ('c', 'cxx'))
    ways = {0: ['bare'], 1: ['artifact', 'list', 'kind']}.get(at, ways)
    way, flag, text = draw.pick(ways), draw.pick(FLAGS[language]), artifact_of(program)
    flags = {'system': ['-isystem', program.folder + '/far'], 'list': ['{own_%s}' % name]}.get(way, flag.split())
    words = '%s hides' % (flag.split()[0] if way != 'system' else ' '.join(flags))
    if way == 'system':
        text = text.replace(', "%s/far"' % program.folder, '')
    if way in ('artifact', 'system', 'list'):
        text += 'flags = [%s]\n' % ', '.join('"%s"' % one for one in flags)
    if way == 'list':
        tables = {'variables': {'own_' + name: flag.split()}}
    if way in ('kind', 'bare'):
        text = text.replace('kind = "program"', 'kind = "kind_%s"' % name)
        run = KINDS[language] % (''.join('"%s", ' % one for one in flags) if way == 'kind' else '')
        text += '\n[kinds.kind_%s]\noutput = "{name}%s"\nsteps = [{ run = [%s] }]\n' % (name, ENDS[language], run)
        words = 'compiles our own code with no' if way == 'bare' else words
    return way, text, SAID[language] if way == 'pragma' else words, tables


def with_pragma(program, text):
    head, mark, rest = text.partition('*/\n\n' if program.language != 'csharp' else '\nnamespace')
    return head + '\n' + PRAGMAS[program.language] + mark + rest if program.language == 'csharp' else (
        head + mark + PRAGMAS[program.language] + rest)


def holds(draw, world):
    project = draw_project(draw.inner('project'), least=len(FAULTY), languages=tuple(FAULTY))
    found = {program: faulty(draw, program) for program in project.programs}
    root = world.folder('project', project.changed(more=tuple((path, text) for path, text, _ in found.values())))
    said = world.run(root, 'build')
    made = {Path(name).stem for name in world.outputs(root)}
    for program, (path, _, line) in found.items():
        claim(said.status and places(said.text, path, line) and program.name not in made, '%s in %s: %s:%d: %d %s' % (
            GREEN, program.language, path, line, said.status, said.text[-3000:]))
    ways = {program: hidden(draw, program, path, at) for at, (program, (path, *_)) in enumerate(found.items())}
    own = {key: flags for *_, tables in ways.values() for key, flags in tables.get('variables', {}).items()}
    artifacts = '\n'.join(text for _, text, *_ in ways.values()) + toml_text({'variables': own} if own else {})
    more = {path: with_pragma(program, text) if ways[program][0] == 'pragma' else text
            for program, (path, text, _) in found.items()}
    project = project.changed(more=(*more.items(), ('.toolchain/config/artifacts.toml', artifacts)))
    said = world.run(world.folder('project', project), 'build')
    checks = ['compiler_flags'] + [STYLES[one.language] for one, (way, *_) in ways.items() if way == 'pragma']
    told = '\n'.join(world.checked(root, check).text for check in checks)
    for program, (way, _, words, _) in ways.items():
        path = found[program][0]
        line = more[path].split('\n').index(found[program][1].split('\n')[found[program][2] - 1]) + 1
        claim((said.status and places(said.text, path, line)) or words in told, '%s: %s, %s "%s": %s %s' % (
            {'bare': BARE, 'pragma': HIDDEN + ' by a line of the source'}.get(way, FLAG), path, way, words,
            said.text[-2000:], told[-2000:]))
    return repr(sorted(more.items()) + [artifacts])
