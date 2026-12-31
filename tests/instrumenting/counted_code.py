# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""counted_code: the counted code does the same as the code that ships, each
branch is reported as it ran, and 2 languages give the sum of both.

The rule draws 3 programs: drawn_code. Each seed has C and C#. An odd seed also
has Slang and a program of C++ that calls C, and an even one has C++ alone. The
rule knows what each program writes and which branches run. So `test` must pass
with the shipped code and with the counted one, and the report must have each
line that the model has, and no other.

SIDE     A line of the report about 1 side of a branch.
LABELS   A label of a switch is counted apart from the conditions, so a fault
         shows which of them it breaks. Each program has labels that no case
         reaches, 4 conditions that are always true, and 1 that the build
         decides, if its language has those.
held     This case expects an error, and gets another one: while its program
         runs, the file of the results is not there.
beside   A program of C or of C++ that runs only while a program of C# writes
         its results. So no other case hides that its results are lost.
DECIDED  A line about a condition that the build decides.
TOOLS    The own tools of a project are code too, but no run measures them.
"""
import collections
import re

from instrumenting.drawn_code import ARTIFACT, SAYS, TOGETHER, Program, drawn_program
from projects.claims import claim
from projects.small_projects import Project

SAME, LINE = 'the counted code does not do the same', 'the last line of the report has the right counts'
LOST, STATUS = 'the report of the branches is there', 'the run is red if a side is left'
SIDES, LABELED = ('the report %%s %s that no case reaches' % one for one in ('a condition', 'a label'))
BUILT = 'the report %s a condition that the build decides'
STOPS = 'a program that cannot open its results makes its case red'
OUTSIDE = 'no run measures a tool of the project'
CLAIMS = SAME, LINE, LOST, STATUS, OUTSIDE, STOPS, *(
    one % how for one in (SIDES, LABELED, BUILT) for how in ('lacks', 'gives also'))
LABELS = 'no case reaches this case'
BODY = 'int own(int a)\n{\n    if (a > 1)\n        return (2);\n    return (a);\n}\n'
TOOLS = {'c': BODY, 'cpp': BODY, 'slang': BODY, 'cs': 'static class Own\n{\n    static ' + BODY + '}\n'}
BESIDE = '''#include <stdio.h>

int main(int count, [[maybe_unused]] char **words)
{
    if (count > 1)
        puts("%s");
    return 0;
}
'''
HELD = '''import pathlib, subprocess, sys
results, away = map(pathlib.Path, (sys.argv[1], sys.argv[1] + '.away'))
if results.exists():
    results.rename(away)
subprocess.run(sys.argv[2:])
if away.exists():
    away.rename(results)
sys.exit(3)'''
ENDED = '\t\twhile ( _watched.TryTake( out byte[]? hits ) )'
FAULTS = {
    'a probe of C changes a condition': (
        'instrumenting/c/branch_writer.py', '    return (c);\n', '    return (c && (id & 3u) != 2u);\n', SAME),
    'the places of 2 languages are the same': (
        'instrumenting/changed_copies.py', 'change = dataclasses.replace(change, first=parts(probes, change.first)[1])',
        'pass', SIDES % 'lacks'),
    'a program of C# has the results alone, and the others stop': (
        'instrumenting/runtime/csharp/Outcomes.cs', 'LockedFile.OpenShared( _path );',
        'File.OpenHandle( _path, FileMode.Open, FileAccess.Write, FileShare.None );\n'
        '\t\tSystem.Threading.Thread.Sleep( 10000 );', SAME),
    'a program of C# writes back what it read, and the results of others are lost': (
        'instrumenting/runtime/csharp/Outcomes.cs', ENDED,
        '\t\tbyte[] all = new byte[size];\n\t\tusing FileStream old = new( _path, FileMode.Open, FileAccess.Read, '
        'FileShare.ReadWrite );\n\t\told.ReadExactly( all );\n\t\tSystem.Threading.Thread.Sleep( 3000 );\n'
        '\t\tRandomAccess.Write( file, all, 0 );\n' + ENDED, SIDES % 'gives also'),
    'a case that expects an error takes the stop of its program for its own': (
        'testing/claims.py', '|c23 stopped this program', '', STOPS),
    'a side that did not run is not named': (
        'instrumenting/unreached.py', "if bits[2 * number + side] == '0':", "if bits[2 * number + side] == '2':",
        SIDES % 'lacks'),
    'a condition that the build decides counts as not reached': (
        'instrumenting/c/branch_probes.py', '        if fixed:\n            return',
        '        if False:\n            return', BUILT % 'lacks'),
    'a label of C# is no branch': (
        'syntax/csharp/change/Copy.cs', 'node is SwitchLabelSyntax or SwitchExpressionArmSyntax',
        'node is SwitchExpressionArmSyntax', LABELED % 'lacks'),
    'each file of code is measured': (
        'instrumenting/copied_trees.py', "if path.partition('/')[0] in TOPS", 'if True', OUTSIDE)}
SIDE = re.compile(r'^(src/\S+?):(\d+):\d+: (no case .+)$', re.M)
DECIDED = re.compile(r'^(src/\S+?):(\d+):\d+: the build decides', re.M)


def beside(name, ending, other):
    path = 'src/%s/%s.%s' % (name, name, ending)
    run = re.search(r'run = \[(.+)\]', other.cases)[1]
    says = SAYS['function']['true'], SAYS['condition']['true'], SAYS['condition']['false']
    return Program(
        name, {path: BESIDE % name}, ARTIFACT.format(name=name, kind='program', sources='"%s"' % path, more=''),
        '[[case]]\nname = "%s with others"\nrun = ["{python}", "-c", \'\'\'%s\'\'\', %s, "{out}/%s{exe}", "1"]\n'
        'process = "command"\nkind = "whole"\ncatches = "2 programs that write the results at the same time"\n'
        'claims = { status = 0, line = ["%s"] }\nfalse = { run = ["{python}", "-c", "print()"], breaks = "line" }\n\n'
        % (name, TOGETHER, run, name, name),
        [((path, at, said), said != says[2]) for at, said in zip((3, 5, 5), says)], [])


def held(name):
    return ('code = ["src/*/*"]\n\n[[case]]\nname = "%s alone"\nrun = ["{python}", "-c", \'\'\'%s\'\'\', "{out}/hits.bin", "{out}/%s{exe}", "1"]\n'
            'process = "command"\nkind = "whole"\ncatches = "a program that ends with an error"\nclaims = { status = 3 }\n'
            'false = { run = ["{python}", "-c", "print()"], breaks = "status" }\n' % (name, HELD, name))


def differences(name, wanted, found):
    return ['%s: %s' % (name % how, sorted(rows.elements())) for how, rows in (
        ('lacks', wanted - found), ('gives also', found - wanted)) if rows]


def holds(draw, world):
    kinds = draw.order(['csharp', *(('mixed', 'slang') if int(draw.seed) % 2 else ('c', 'cxx'))])
    programs = [drawn_program(draw.inner(kind), kind) for kind in kinds]
    programs.append(beside(draw.word(), 'c' if int(draw.seed) % 2 else 'cpp', programs[kinds.index('csharp')]))
    files = {path: text for one in programs for path, text in one.files.items()}
    files['.toolchain/config/artifacts.toml'] = '\n'.join(one.artifacts for one in programs)
    files['tests/cases/main.toml'] = 'code = ["src/*/*"]\n\n' + ''.join(one.cases for one in programs)
    files |= {'tools/own/%s_own.%s' % (draw.word(), ending): text for ending, text in TOOLS.items()}
    root = world.folder('project', Project(draw.word(), (), tuple(files.items())))
    world.good(root, 'test')
    said = world.run(root, 'test', '--branches', '--leaks')
    claim('not as written' not in said.text, '%s: %s' % (SAME, said.text[-3000:]))
    claim(not re.search(r'\btools\Wown\b', said.text), '%s: %s' % (OUTSIDE, said.text[-3000:]))
    sides = [side for one in programs for side in one.sides]
    left = collections.Counter((path, str(line), text) for (path, line, text), reached in sides if not reached)
    told, found = collections.Counter(SIDE.findall(said.text)), []
    for name, label in ((SIDES, False), (LABELED, True)):
        found += differences(name, *(collections.Counter({row: count for row, count in rows.items() if (
            row[2] == LABELS) == label}) for rows in (left, told)))
    decided = collections.Counter((path, str(line)) for one in programs for path, line in one.decided)
    found += differences(BUILT, decided, collections.Counter(DECIDED.findall(said.text)))
    total = 'branches: %d branches, %d reached' % (len(sides), len(sides) - left.total())
    found += [] if total in said.lines() else ['%s: no line "%s"' % (LINE, total)]
    claim('branches: ' in said.text, '%s: %s' % (LOST, said.text[-3000:]))
    claim(not found, *found)
    claim(said.status == bool(left), '%s: %d left, status %d' % (STATUS, left.total(), said.status))
    if world.aimed in ('', STOPS):
        (root / 'tests/cases/held.toml').write_text(held(programs[-1].name), encoding='utf-8', newline='\n')
        name = programs[-1].name + ' alone'
        world.good(root, 'test', '-k', name)
        said = world.run(root, 'test', '--branches', '-k', name)
        claim('c23 stopped this program' in said.text and 'not as written: %s' % name in said.text,
              '%s: %s' % (STOPS, said.text[-3000:]))
    return repr(sorted(sides)) + repr(files)
