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
VALUES   A value that the code asks if it is null. Only C# has it.
LABELS   A label of a switch, and the way past all of them, is counted apart
         from the conditions, so a fault shows which of them it breaks. Each
         program has labels that no case reaches, 4 conditions that are always
         true, and 1 that the build decides, if its language has those.
held     These cases expect an error, and get another one: while the program
         runs, the file of the results is not there, or it is too short.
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
VALUED = 'the report %s a value that is never null, or always'
CLAIMS = SAME, LINE, LOST, STATUS, OUTSIDE, STOPS, *(
    one % how for one in (SIDES, LABELED, VALUED, BUILT) for how in ('lacks', 'gives also'))
LABELS = 'no case reaches this case', 'no case gives this switch a value that no label has'
VALUES = 'no case gives null here', 'no case gives a value here'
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
    if sys.argv[2] == 'short':
        results.write_bytes(bytes(1))
subprocess.run(sys.argv[3:])
if away.exists():
    away.replace(results)
sys.exit(3)'''
STOPPED = {'away': r'\w+ its results', 'short': 'find the places of its branches'}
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
    'a program that finds no places for its branches goes on': (
        'instrumenting/runtime/c/branches.h', 'if (!all && path)', 'if (!all && path && !path)', STOPS),
    'a side that did not run is not named': (
        'instrumenting/unreached.py', "if bits[2 * number + side] == '0':", "if bits[2 * number + side] == '2':",
        SIDES % 'lacks'),
    'a condition that the build decides counts as not reached': (
        'instrumenting/c/branch_probes.py', '        if fixed:\n            return',
        '        if False:\n            return', BUILT % 'lacks'),
    'a label counts also when the code before it goes on into it': (
        'instrumenting/c/branch_writer.py', "' %shit_(%d); }'", "' } %shit_(%d);'", LABELED % 'lacks'),
    'a switch with no default has no way past its labels': (
        'instrumenting/c/branch_probes.py', "            self.past(node, raw)", "            pass", LABELED % 'lacks'),
    'a switch over an enumeration has a way past its labels': (
        'instrumenting/c/branch_probes.py', "self.is_named(asked) or ", "", LABELED % 'gives also'),
    'a type that nobody knows counts as an enumeration': (
        'instrumenting/c/branch_probes.py', "bool(ENUM.search(text)", "bool('128' in text or ENUM.search(text)",
        LABELED % 'lacks'),
    'a fallthrough stays, and no label follows it': (
        'instrumenting/c/branch_writer.py', 'last = fell.get(at, at)', 'last = at', LOST),
    'the way past the labels ends in the code of the first one': (
        'instrumenting/c/branch_writer.py', "%shit_(%d); break; }", "%shit_(%d); }", SAME),
    'a label of C# is no branch': (
        'syntax/csharp/change/Copy.cs', 'node is SwitchLabelSyntax or SwitchExpressionArmSyntax',
        'node is SwitchExpressionArmSyntax', LABELED % 'lacks'),
    'the start value of a field has no branch': (
        'syntax/csharp/change/Copy.cs', 'field.Modifiers.Any( SyntaxKind.ConstKeyword )', 'field.Modifiers.Count > 0',
        SIDES % 'lacks'),
    'a function with no name is no function': (
        'syntax/csharp/change/Copy.cs', ' || node is AnonymousFunctionExpressionSyntax', '', LINE),
    'a default beside another label counts each time': (
        'syntax/csharp/change/Switches.cs', 'if ( node.Labels.Count > 1 )', 'if ( node.Labels.Count > 99 )',
        LABELED % 'lacks'),
    'a switch of C# with no default has no way past its labels': (
        'syntax/csharp/change/Copy.cs', 'node is SwitchStatementSyntax ways && ', 'node is SwitchStatementSyntax ways && false && ',
        LINE),
    'the value before ?? is no branch': (
        'syntax/csharp/change/Copy.cs', 'one.IsKind( SyntaxKind.CoalesceExpression ) && one.Left == node', 'false',
        VALUED % 'lacks'),
    'the value before ?. is no branch': (
        'syntax/csharp/change/Copy.cs', 'one => one.Expression == node', 'one => one.Expression != node && false',
        VALUED % 'lacks'),
    'a place that ??= writes is no branch': (
        'syntax/csharp/change/Copy.cs', '&& one.Right == node', '&& false', LINE),
    'each file of code is measured': (
        'instrumenting/copied_trees.py', "if path.partition('/')[0] in TOPS", 'if True', OUTSIDE)}
SIDE = re.compile(r'^(src/\S+?):(\d+):\d+: (no case .+)$', re.M)
DECIDED = re.compile(r'^(src/\S+?):(\d+):\d+: the build decides', re.M)


def run_of(program):
    return re.search(r'run = \[(.+)\]', program.cases)[1]


def beside(name, ending, other):
    path = 'src/%s/%s.%s' % (name, name, ending)
    says = SAYS['function']['true'], SAYS['condition']['true'], SAYS['condition']['false']
    return Program(
        name, {path: BESIDE % name}, ARTIFACT.format(name=name, kind='program', sources='"%s"' % path, more=''),
        '[[case]]\nname = "%s with others"\nrun = ["{python}", "-c", \'\'\'%s\'\'\', %s, "{out}/%s{exe}", "1"]\n'
        'process = "command"\nkind = "whole"\ncatches = "2 programs that write the results at the same time"\n'
        'claims = { status = 0, line = ["%s"] }\nfalse = { run = ["{python}", "-c", "print()"], breaks = "line" }\n\n'
        % (name, TOGETHER, run_of(other), name, name),
        [((path, at, said), said != says[2]) for at, said in zip((3, 5, 5), says)], [])


def held(native, sharp):
    runs = {'%s %s' % (name, form): (form, run) for name, run in (native, sharp) for form in ('away', 'short')}
    return runs, 'code = ["src/*/*"]\n\n' + ''.join(
        '[[case]]\nname = "%s"\nrun = ["{python}", "-c", \'\'\'%s\'\'\', "{out}/hits.bin", "%s", %s]\n'
        'process = "command"\nkind = "whole"\ncatches = "a program that ends with an error"\nclaims = { status = 3 }\n'
        'false = { run = ["{python}", "-c", "print()"], breaks = "status" }\n\n' % (name, HELD, form, run)
        for name, (form, run) in runs.items())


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
    for name in (SIDES, LABELED, VALUED):
        found += differences(name, *(collections.Counter({row: count for row, count in rows.items() if (
            LABELED if row[2] in LABELS else VALUED if row[2] in VALUES else SIDES) == name}) for rows in (left, told)))
    decided = collections.Counter((path, str(line)) for one in programs for path, line in one.decided)
    found += differences(BUILT, decided, collections.Counter(DECIDED.findall(said.text)))
    total = 'branches: %d branches, %d reached' % (len(sides), len(sides) - left.total())
    found += [] if total in said.lines() else ['%s: no line "%s"' % (LINE, total)]
    claim('branches: ' in said.text, '%s: %s' % (LOST, said.text[-3000:]))
    claim(not found, *found)
    claim(said.status == bool(left), '%s: %d left, status %d' % (STATUS, left.total(), said.status))
    if world.aimed in ('', STOPS):
        sharp, name = programs[kinds.index('csharp')], programs[-1].name
        cases, text = held((name, '"{out}/%s{exe}", "1"' % name), (sharp.name, run_of(sharp)))
        (root / 'tests/cases/held.toml').write_text(text, encoding='utf-8', newline='\n')
        chosen = [word for case in cases for word in ('-k', case)]
        world.good(root, 'test', *chosen)
        said = world.run(root, 'test', '--branches', '--workers', '1', *chosen)
        for case, (form, _) in cases.items():
            verdict = re.search('^%s: (.+)$' % case, said.text, re.M)
            claim(verdict and re.search('c23 stopped this program, since it cannot ' + STOPPED[form], verdict[1]),
                  '%s: %s: %s' % (STOPS, case, said.text[-3000:]))
    return repr(sorted(sides)) + repr(files)
