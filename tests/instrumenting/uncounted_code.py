# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""uncounted_code: code that cannot be counted is named, and the run is not green
with nothing counted.

The rule adds 1 part that no run can count to a program, whose own branches all
run. The run must then name the file, and the line if the part has one. The
cases must do the same as before.

PARTS   uncounted_code.toml. Each `odd` part has its language, the command, the
        file, its text and the words that the run must say. A part with no file
        is about the whole project. `!` starts the line that the run must name.
        The run names a `green` part too, and stays green: another target
        measures it, or its language has nothing to count.
base    The program of each language. It calls the function `odd` 2 times, with
        1 and with 3.
"""
import sys
import tomllib
from pathlib import Path

from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

UNNAMED = 'nobody names the part'
UNREAD = '(unread or not modules or one == FAIL)'
HEADED = "('a wrapper stands only in a source, and these headers"
FAULTS = {
    'a file with no probe is not told': (
        'instrumenting/unmeasured_files.py', "{path: [{'kind': ELSEWHERE if path in other else UNPROBED,",
        "{path: [] and [{'kind': ELSEWHERE if path in other else UNPROBED,",
        UNNAMED + ' "this file has a condition and no probe"'),
    'a run that reads nothing is green': (
        'instrumenting/changed_copies.py', 'any(one not in measured and ' + UNREAD,
        'any(False and ' + UNREAD, UNNAMED + ' "this run reads no code"'),
    'if consteval is not refused': (
        'instrumenting/cxx/branch_probes.py', "self.refuse(node, 'consteval')", 'pass',
        UNNAMED + ' "if consteval no run reaches the part for the compiler"'),
    'a label that stands in no block gets a probe': (
        'instrumenting/c/branch_probes.py', "self.skip(begin, 'alone')", 'pass',
        UNNAMED + ' "this label stands in no block, so a probe cannot tell if a case reaches it"'),
    'a macro that writes more than a fallthrough loses all of it': (
        'instrumenting/c/branch_probes.py', 'any(self.partial(one) for one, _ in falling)', 'False',
        UNNAMED + ' "the code before this label falls into it from a macro that writes more write [[fallthrough]] '
                  'outside of it"'),
    'a fallthrough goes although its label has no probe': (
        'instrumenting/c/branch_probes.py', "            self.skip(begin, 'case')",
        "            self.skip(begin, 'case')\n            for one, depth in falling:\n"
        "                self.unsaid(one, depth)",
        UNNAMED + ' "this case is in a macro, and is not measured"'),
    'nobody looks if a macro writes the label': (
        'instrumenting/c/branch_probes.py', "is_macro(begin) or 'macro' in (at, shown)", "'macro' in (at, shown)",
        'ValueError: subsection not found', UNNAMED + ' "this case is in a macro, and is not measured"'),
    'a source that names no call hides the header that does': (
        'syntax/c/possible_names.py', 'for path in files if path != source)', 'for path in files if False)',
        UNNAMED + ' "malloc"'),
    'C#: a ??= behind a ?. gets a probe': (
        'syntax/csharp/change/Values.cs', 'if ( Calls.IsBound( place ) )', 'if ( place.Span.IsEmpty )',
        UNNAMED + ' "a `??=` follows a `?.`, so no probe can stand there"'),
    'C#: a call in a tree can be refused': (
        'syntax/csharp/change/Refusals.cs', 'if ( Trees.Has( node, draft.Model ) )', 'if ( node.Span.IsEmpty )',
        UNNAMED + ' "the call of \'ReadAllText\' stands in a lambda that is read as a tree"'),
    'a call in a header is not told': ('instrumenting/c/code_rewriter.py', 'die' + HEADED, 'print' + HEADED,
                                       UNNAMED + ' "malloc"')}
PARTS = tomllib.loads(Path(__file__).with_suffix('.toml').read_text(encoding='utf-8'))
NATIVE = '''#include %s
#include <stdio.h>
#include <stdlib.h>

int odd(int a);

int main([[maybe_unused]] int count, char **words)
{
    return (printf("%%d\\n", odd(atoi(words[1]))) < 0);
}
'''
PLAIN = '''int odd(int a);
int odd(int a)
{
    return (a);
}
'''
SHARP = '''public static class Start
{
	public static void Main( string[] words )
	{
		System.Console.WriteLine( Odd.Get( int.Parse( words[0] ) ) );
	}
}
'''
SHADER = '''[[vk::binding(0, 0)]]
RWStructuredBuffer<int> values;

[shader("compute")]
[numthreads(1, 1, 1)]
void add_number(uint3 id: SV_DispatchThreadID)
{
    values[id.x] += 1;
}
'''
SCRIPT = '"""start writes 1 line."""\nprint(1)\n'
RUNS = {'c': ['{out}/start{exe}'], 'cxx': ['{out}/start{exe}'], 'csharp': ['{csharp_run}', '{out}/start.dll'],
        'python': ['{python}', 'src/start.py'],
        'slang': ['{slang_run}', 'compute', '{out}/start.spv', 'add_number', '1x1x1', '--with']}
HERE, THERE = ('windows', 'posix') if sys.platform == 'win32' else ('posix', 'windows')


def claim_of(part):
    return '%s "%s"' % (UNNAMED, part['says'].replace(': ', ' '))


CLAIMS = tuple(dict.fromkeys(claim_of(one) for one in PARTS['odd'] + PARTS['green']))


def base(part):
    language, name, text = part['language'], part.get('file'), part.get('text', '').replace('\n!', '\n')
    if language == 'csharp':
        return {'Start.cs': SHARP, name: text}
    if language in ('python', 'slang'):
        return {'start.py': SCRIPT} if language == 'python' else {'start.slang': SHADER}
    ending, headed = 'cpp' if language == 'cxx' else 'c', name in ('odd.h', 'odd.inc')
    return {'odd.' + ending: '#include "%s"\n\n' % name * headed + PLAIN,
            'start.' + ending: NATIVE % ('"%s"' % name if headed else '<stddef.h>'), name: text}


def project_of(draw, part, files, sources):
    artifact = {'name': 'start', 'kind': 'program', 'sources': ['src/' + path for path in sources], 'include': ['src']}
    if part['language'] == 'csharp':
        del artifact['include']
    cases = [{'name': 'odd %d' % given, 'process': 'command', 'kind': 'whole', 'catches': 'a part that nobody counts',
              'run': [*RUNS[part['language']], 'values %d' % given if part['language'] == 'slang' else str(given)],
              'claims': {'status': 0},
              'false': {'run': ['{python}', '-c', 'raise SystemExit(1)'], 'breaks': 'status'}} for given in (1, 3)]
    more = {'src/' + path: text for path, text in files.items()}
    more['.toolchain/config/artifacts.toml'] = toml_text({'artifact': [artifact]} if sources else {})
    more['tests/cases/main.toml'] = 'code = ["src/*"]\n' + toml_text({'case': cases})
    return Project(draw.word(), (), tuple(more.items()))


def named(said, part, name):
    lines = [at for at, line in enumerate(part.get('text', '').split('\n'), 1) if line.startswith('!')]
    places = ['src/%s:%d:' % (name, line) for line in lines] or ['src/%s' % name] * bool(name)
    return part['says'] in said.text and all(place in said.text for place in places)


def green(draw, world, part):
    name, files, sources = part.get('file', '').format(other=THERE), base(part), ['start.slang']
    if name:
        files = {'start.c': NATIVE % '<stddef.h>', 'only_%s.c' % HERE: PLAIN, name: part['text']}
        sources = ['start.c', 'only_{system}.c']
    root = world.folder('green_' + part['language'], project_of(draw, part, files, sources))
    said = world.run(root, 'test', part['command'])
    good = said.status == 0 and named(said, part, name)
    return part, '' if good else '%s: of a green run: %d %s' % (
        claim_of(part), said.status, said.text[-2000:])


def holds(draw, world):
    parts, greens = ([part for part in some if world.aimed in ('', claim_of(part))]
                     for some in (draw.order(PARTS['odd']), PARTS['green']))
    answers = [green(draw, world, part) for part in greens]
    for at, part in enumerate(parts):
        files = base(part)
        sources = [path for path in files if path.endswith(('.c', '.cpp', '.cs', '.slang'))]
        said = world.run(world.folder('odd%d' % at, project_of(draw, part, files, sources)), 'test', part['command'])
        good = said.status and named(said, part, part.get('file')) and 'not as written' not in said.text
        answers.append((part, '' if good else '%s: of %s in %s: %d %s' % (
            claim_of(part), part['language'], part.get('file'), said.status, said.text[-2000:])))
    wrong = [text for _, text in answers if text]
    claim(not wrong, *wrong)
    return repr(answers)
