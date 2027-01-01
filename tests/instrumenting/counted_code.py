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
TREED    A lambda that is read as a tree and gives no value. Only C# has it, and
         the last line of the report does not count it.
LABELS   A label of a switch, and the way past all of them, is counted apart
         from the conditions, so a fault shows which of them it breaks. Each
         program has labels that no case reaches, 4 conditions that are always
         true, and 1 that the build decides, if its language has those.
held     These cases expect an error, and get another one: while the program
         runs, the file of the results is not there, or it is too short.
beside   A program of C or of C++ that runs only between the start and the end
         of a program of C#: TOGETHER. So no other case hides that its results
         are lost. The file of the results is open there all the time, as if one
         more program wrote it.
aimed    A planted fault skips the run of the shipped code, which it does not
         change. A claim about 1 language needs only its programs, and no planted
         fault is in a tool of Slang. The faults of LINE and QUIET are all in C#.
         A fault of `held` runs only those cases.
PAIRED   These claims need a program of C# with the one of `beside`, and no more.
lost_beside
         Only the case of `beside` runs. In a whole run, another program of C#
         can write the lost results again, and that is luck.
DECIDED  A line about a condition that the build decides.
TOOLS    The own tools of a project are code too, but no run measures them.
"""
import collections
import re

from instrumenting.drawn_code import ARTIFACT, SAYS, TOGETHER, Program, drawn_program
from instrumenting.drawn_sharp import UNPROVED
from projects.claims import claim
from projects.put_files import put_text
from projects.small_projects import Project

SAME, LINE = 'the counted code does not do the same%s', 'the last line of the report has the right counts'
SUM, LOSES = 'the last line counts each language', 'no program loses the results of another one'
LOST, STATUS = 'the report of the branches is there%s', 'the run is red if a side is left'
SIDES, LABELED = ('the report %%s %s that no case reaches%%s' % one for one in ('a condition', 'a label'))
BUILT = 'the report %s a condition that the build decides%s'
NATIVE, SHARP = ' in a native program', ' in a program of C#'
STOPS = 'a program that cannot open its results makes its case red'
PAIRED = SAME % '', LOSES, STOPS
QUIET = 'the counted code gives no warning'
OUTSIDE = 'no run measures a tool of the project'
VALUED = 'the report %s a value that is never null, or always%s'
TREED = 'the report %s a lambda of a tree that gives no value%s'
CLAIMS = LINE, SUM, LOSES, STATUS, OUTSIDE, QUIET, STOPS, *(
    one % where for one in (SAME, LOST) for where in ('', NATIVE, SHARP)), *(
    one % (how, where) for one in (SIDES, LABELED, VALUED, BUILT, TREED) for how in ('lacks', 'gives also')
    for where in (NATIVE, SHARP))
LABELS = 'no case reaches this case', 'no case gives this switch a value that no label has'
VALUES = 'no case gives null here', 'no case gives a value here'
NAMES = {**dict.fromkeys(LABELS, LABELED), **dict.fromkeys(VALUES, VALUED), UNPROVED: TREED}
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
WATCHED = '\t\t_watched.Add( hits );\n'
FAULTS = {
    'a probe of C changes a condition': (
        'instrumenting/c/branch_writer.py', '    return (c);\n', '    return (c && (id & 3u) != 2u);\n', SAME % NATIVE),
    'the places of 2 languages are the same': (
        'instrumenting/changed_copies.py', 'change = dataclasses.replace(change, first=parts(probes, change.first)[1])',
        'pass', SUM),
    'a program of C# needs the results alone, and stops if another one has them': (
        'instrumenting/runtime/csharp/Outcomes.cs', 'LockedFile.OpenShared( _path );',
        'File.OpenHandle( _path, FileMode.Open, FileAccess.Write, FileShare.None );', SAME % ''),
    'a program of C# writes back what it read, and the results of others are lost': (
        'instrumenting/runtime/csharp/Outcomes.cs', WATCHED, WATCHED +
        '\t\tbyte[] all = new byte[new FileInfo( _path ).Length];\n\t\tusing ( FileStream old = new( _path, '
        'FileMode.Open, FileAccess.Read, FileShare.ReadWrite ) )\n\t\t{\n\t\t\told.ReadExactly( all );\n\t\t}\n'
        '\t\tAppDomain.CurrentDomain.ProcessExit += ( _, _ ) =>\n\t\t{\n'
        '\t\t\tusing SafeFileHandle file = LockedFile.OpenShared( _path );\n\t\t\tRandomAccess.Write( file, all, 0 );\n'
        '\t\t};\n', LOSES),
    'a case that expects an error takes the stop of its program for its own': (
        'testing/claims.py', '|my_toolchain stopped this program', '', STOPS),
    'a program that finds no places for its branches goes on': (
        'instrumenting/runtime/c/branches.h', 'if (!all && path)', 'if (!all && path && !path)', STOPS),
    'a side that did not run is not named': (
        'instrumenting/unreached.py', "if bits[2 * number + side] == '0':", "if bits[2 * number + side] == '2':",
        SIDES % ('lacks', NATIVE)),
    'a condition that the build decides counts as not reached': (
        'instrumenting/c/branch_probes.py', '        if fixed:\n            return',
        '        if False:\n            return', BUILT % ('lacks', NATIVE)),
    'a label counts also when the code before it goes on into it': (
        'instrumenting/c/branch_writer.py', "' %shit_(%d); }'", "' } %shit_(%d);'", LABELED % ('lacks', NATIVE)),
    'a switch with no default has no way past its labels': (
        'instrumenting/c/branch_probes.py', "            self.past(node, raw)", "            pass",
        LABELED % ('lacks', NATIVE)),
    'a switch over an enumeration has a way past its labels': (
        'instrumenting/c/branch_probes.py', "self.is_named(asked) or ", "", LABELED % ('gives also', NATIVE)),
    'a type that nobody knows counts as an enumeration': (
        'instrumenting/c/branch_probes.py', "bool(ENUM.search(text)", "bool('128' in text or ENUM.search(text)",
        LABELED % ('lacks', NATIVE)),
    'a fallthrough stays, and no label follows it': (
        'instrumenting/c/branch_writer.py', 'last = fell.get(at, at)', 'last = at', LOST % NATIVE),
    'the way past the labels ends in the code of the first one': (
        'instrumenting/c/branch_writer.py', "%shit_(%d); break; }", "%shit_(%d); }", SAME % NATIVE),
    'a condition that is always true is a branch of C#': (
        'syntax/csharp/change/Copy.cs', '\n\t\t\t|| draft.Model.GetConstantValue( node ).HasValue )', ' )',
        LOST % SHARP),
    'only the word true is always true': (
        'syntax/csharp/change/Copy.cs', 'draft.Model.GetConstantValue( node ).HasValue',
        'node.IsKind( SyntaxKind.TrueLiteralExpression )', LOST % SHARP),
    'a condition beside a known one is no branch': (
        'syntax/csharp/change/Copy.cs', 'draft.Model.GetConstantValue( node )',
        'draft.Model.GetConstantValue( node.Parent is BinaryExpressionSyntax two ? two.Left : node )',
        SIDES % ('lacks', SHARP)),
    'a label of C# is no branch': (
        'syntax/csharp/change/Copy.cs', 'node is SwitchLabelSyntax or SwitchExpressionArmSyntax',
        'node is SwitchExpressionArmSyntax', LABELED % ('lacks', SHARP)),
    'the start value of a field has no branch': (
        'syntax/csharp/change/Copy.cs', 'field.Modifiers.Any( SyntaxKind.ConstKeyword )', 'field.Modifiers.Count > 0',
        SIDES % ('lacks', SHARP)),
    'a function with no name is no function': (
        'syntax/csharp/change/Copy.cs', ' || node is AnonymousFunctionExpressionSyntax', '', LINE),
    'a default beside another label counts each time': (
        'syntax/csharp/change/Switches.cs', 'if ( node.Labels.Count > 1 )', 'if ( node.Labels.Count > 99 )',
        LABELED % ('lacks', SHARP)),
    'the way past the labels of a switch of C# is a condition': (
        'syntax/csharp/change/Copy.cs', 'return "past";', 'return "condition";', LINE),
    'a switch of C# whose labels have each value needs one more label': (
        'syntax/csharp/change/Labels.cs', 'return !flow.EndPointIsReachable;', 'return false;', LOST % SHARP),
    'the compiler does not know that each value has a label': (
        'syntax/csharp/change/Switches.cs', 'if ( !isPast && ', 'if ( false && ', LOST % SHARP),
    'only the lambda itself can be a tree': (
        'syntax/csharp/change/Trees.cs', 'one is not null; one = one.Parent', 'one is not null; one = null',
        LOST % SHARP),
    'a value that goes through a probe has its own type': (
        'syntax/csharp/change/Trees.cs', 'is ITypeSymbol wanted', 'is ITypeSymbol { Name: "" } wanted', LOST % SHARP),
    'nobody names a lambda of a tree that gives no value': (
        'instrumenting/unreached.py', "not in (DECIDES, ELSEWHERE)]", "not in (DECIDES, ELSEWHERE, UNPROVED)]",
        TREED % ('lacks', SHARP)),
    'C#: the compiler tells what only the copy has': (
        'toolchain.toml', '"-nowarn:CS8625,CS8846", "{tree}/Probe.cs", "{tree}/ChainExtensions.cs"]\ntested',
        '"{tree}/Probe.cs", "{tree}/ChainExtensions.cs"]\ntested', QUIET),
    'C#: the place of a ??= counts only after its value': (
        'syntax/csharp/change/Values.cs', '"( " + Hits.Probe + "Hit( " );', '"( 0 <= ( " );',
        VALUED % ('gives also', SHARP)),
    'C#: a text after ??= keeps the type string': (
        'syntax/csharp/change/Trees.cs', ' or InterpolatedStringExpressionSyntax', '', LOST % SHARP),
    'a lambda after ??= has 1 number with its place': (
        'syntax/csharp/change/Copy.cs', '\t\t\t\t&& one.Left == node', '\t\t\t\t&& one.Right == node', LOST % SHARP),
    'the value before ?? is no branch': (
        'syntax/csharp/change/Copy.cs', 'one.IsKind( SyntaxKind.CoalesceExpression ) && one.Left == node', 'false',
        VALUED % ('lacks', SHARP)),
    'the value before ?. is no branch': (
        'syntax/csharp/change/Copy.cs', 'one => one.Expression == node', 'one => one.Expression != node && false',
        VALUED % ('lacks', SHARP)),
    'a place that ??= writes is no branch': (
        'syntax/csharp/change/Copy.cs', '\t\t\t\t&& one.Left == node', '\t\t\t\t&& false', LINE),
    'each file of code is measured': (
        'instrumenting/copied_trees.py', "TOPS = 'src', 'include'", "TOPS = 'src', 'include', 'tools'", OUTSIDE)}
SIDE = re.compile(r'^(src/\S+?):(\d+):\d+: (no case .+|the code reads .+)$', re.M)
DECIDED = re.compile(r'^(src/\S+?):(\d+):\d+: the build decides', re.M)


def run_of(program):
    return re.search(r'run = \[(.+)\]', program.cases)[1]


def beside(name, ending, other):
    path = 'src/%s/%s.%s' % (name, name, ending)
    says = SAYS['function']['true'], SAYS['condition']['true'], SAYS['condition']['false']
    return Program(
        name, {path: BESIDE % name}, ARTIFACT.format(name=name, kind='program', sources='"%s"' % path, more=''),
        '[[case]]\nname = "%s with others"\n'
        'run = ["{python}", "-c", \'\'\'%s\'\'\', "{out}/hits.bin", %s, "{out}/%s{exe}", "1"]\n'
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
    return ['%s: %s' % (name % (how, where), sorted(ours)) for how, rows in (
        ('lacks', wanted - found), ('gives also', found - wanted)) for where, ends in ((NATIVE, False), (SHARP, True))
        if (ours := [row for row in rows.elements() if row[0].endswith('.cs') == ends])]


def languages_of(aimed, kinds):
    if SHARP in aimed or aimed in (LINE, QUIET, *PAIRED):
        return ['csharp']
    return [kind for kind in kinds if not aimed or kind in ('c', 'cxx', 'mixed') or (
        kind == 'csharp' and NATIVE not in aimed and aimed != OUTSIDE)]


def lost_beside(world, root, one):
    said = world.run(root, 'test', '--branches', '--leaks', '-k', one.name + ' with others')
    claim('as written' in said.text and 'not as written' not in said.text, '%s: %s' % (SAME % '', said.text[-3000:]))
    reached = {(path, str(line), text) for (path, line, text), ran in one.sides if ran}
    claim(not reached & {*SIDE.findall(said.text)}, '%s: %s' % (LOSES, said.text[-3000:]))


def stopped(world, root, programs, kinds):
    sharp, name = programs[kinds.index('csharp')], programs[-1].name
    cases, text = held((name, '"{out}/%s{exe}", "1"' % name), (sharp.name, run_of(sharp)))
    put_text(root / 'tests/cases/held.toml', text)
    chosen = [word for case in cases for word in ('-k', case)]
    if not world.aimed:
        world.need_good(root, 'test', *chosen)
    said = world.run(root, 'test', '--branches', '--workers', '1', *chosen)
    for case, (form, _) in cases.items():
        verdict = re.search('^%s: (.+)$' % case, said.text, re.M)
        claim(verdict and re.search('my_toolchain stopped this program, since it cannot ' + STOPPED[form], verdict[1]),
              '%s: %s: %s' % (STOPS, case, said.text[-3000:]))
    return repr(sorted(cases))


def holds(draw, world):
    kinds = draw.order(['csharp', *(('mixed', 'slang') if int(draw.seed) % 2 else ('c', 'cxx'))])
    kinds = languages_of(world.aimed, kinds)
    programs = [drawn_program(draw.inner(kind), kind) for kind in kinds]
    if 'csharp' in kinds and (len(kinds) > 1 or world.aimed in PAIRED):
        programs.append(beside(draw.word(), 'c' if int(draw.seed) % 2 else 'cpp', programs[kinds.index('csharp')]))
    files = {path: text for one in programs for path, text in one.files.items()}
    files['.toolchain/config/artifacts.toml'] = '\n'.join(one.artifacts for one in programs)
    files['tests/cases/main.toml'] = 'code = ["src/*/*"]\n\n' + ''.join(one.cases for one in programs)
    files |= {'tools/own/%s_own.%s' % (draw.word(), ending): text for ending, text in TOOLS.items()}
    root = world.folder('project', Project(draw.word(), (), tuple(files.items())))
    if world.aimed == STOPS:
        return stopped(world, root, programs, kinds)
    if not world.aimed:
        world.need_good(root, 'test')
    if world.aimed in ('', LOSES):
        lost_beside(world, root, programs[-1])
    said = world.run(root, 'test', '--branches', '--leaks')
    where = NATIVE if 'csharp' not in kinds else '' if len(programs) > 1 else SHARP
    claim('not as written' not in said.text, '%s: %s' % (SAME % where, said.text[-3000:]))
    claim(not re.search(r'\btools\Wown\b', said.text), '%s: %s' % (OUTSIDE, said.text[-3000:]))
    sides = [side for one in programs for side in one.sides]
    left = collections.Counter((path, str(line), text) for (path, line, text), reached in sides if not reached)
    told, found = collections.Counter(SIDE.findall(said.text)), []
    for name in (SIDES, LABELED, VALUED, TREED):
        found += differences(name, *(collections.Counter({
            row: count for row, count in rows.items() if NAMES.get(row[2], SIDES) == name}) for rows in (left, told)))
    decided = collections.Counter((path, str(line)) for one in programs for path, line in one.decided)
    found += differences(BUILT, decided, collections.Counter(DECIDED.findall(said.text)))
    trees = sum(text == UNPROVED for (*_, text), _ in sides)
    total = 'branches: %d branches, %d reached' % (len(sides) - trees, len(sides) - left.total())
    found += [] if total in said.lines() else ['%s: no line "%s"' % (one, total) for one in (LINE, SUM)]
    claim('branches: ' in said.text, '%s: %s' % (LOST % where, said.text[-3000:]))
    claim(not found, *found)
    claim(not re.search(r'\): warning CS\d', said.text), '%s: %s' % (QUIET, said.text[-3000:]))
    claim(said.status == bool(left), '%s: %d left, status %d' % (STATUS, left.total(), said.status))
    return '' if world.aimed else stopped(world, root, programs, kinds) + repr(sorted(sides)) + repr(files)
