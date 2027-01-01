# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_files: a file that a person saves while a run reads it leaves no
answer under the key of another text.

A tool keeps an answer under the hash of its files. The compiler reads them
later. So the rule changes 1 file between the two, and lets the run end. Then
it gives the file each of its 2 texts, and asks again. Each answer must be the
one of the text that is there. The first text comes first, since a precompiled
header of another text goes away.

Moment   file changes from the text of old to that of new, just before the tool
         calls the function at. With needle, only a call with this word in its
         values counts. back is the function that gives the old text again, as
         a git stash and its end do. faulty says which of the 2 texts has the
         fault that check names. With renamed, the new file has an old time and
         takes the place of the old one, as a generator does it. one_way is for
         a branch that a command takes no more: the check then asks the other
         targets, and that hides the old answer. Else each of the 2 texts can
         be the first one.
MOMENTS  1 for each answer that a tool keeps.
HOOK     Runs a command of the tools, with the change in it.
DIRECT   The same for 2 functions whose answer no fault of a check shows well.
RULE     A rule of C# that the project adds. The store keeps its program, so its
         text is new in each run, and the program goes at the end.
MADE     A command makes a header, and the trees read a copy of it. The check
         asks for the copy more than 1 time, and that changes nothing.
APART    A kind that runs a command, and has no `each`, is a build of others, and
         the trees need its compile commands. A kind that only copies compiles
         nothing. So its header is read alone, its source needs a compile of
         ours, and both keep our names. If it names compile commands, a build
         made them before.
LATE     The file names a second one only after the compiler read it. Then the
         list of the read files must hold the second one too.
NAMED    A precompiled header holds a name, but it holds the place of a number,
         and clang reads the number there later. So a name shows the old text.
GENERATED
         A header of the project has a tree of its own, and that looks at it
         before. A made one has none.
WAITING  Answers that end at about the same time share 1 look. So the rule asks
         each of these moments 2 times: with a look for each answer, and with
         the look at the end of the run alone.
TOGETHER 2 checks need the same lines and the same facts at the same time. The
         first answer waits until the second check is at the lock, or makes the
         same answer. At the lock it waits for the look of the first one. Each
         process writes a file of its own. On Windows, 2 that add to 1 file at
         the same moment lose a line.
WAYS     The ways out of a block with an answer that waits: its end, an error of
         another job, Ctrl+C, and a pool that lost a process. Only the end
         keeps the answer. A command cannot choose the way, so this asks the
         class.
PLUGIN   A header of ours includes one that the build of others makes. Another one
         includes nothing, so it is no fault when it changes. The rule sets the
         times itself: with digests, each time says the opposite of its digest.
NESTED   A run asks for the lock of the lines while it holds the one of the
         facts, and the other way round. It must stop, since 2 such runs could
         wait for each other.
"""
import contextlib
import dataclasses
import hashlib
import os
import re
import time
import tomllib
from pathlib import Path

from core.own_writes import cleared
from projects.claims import claim
from projects.put_files import put_text
from projects.small_projects import Project
from projects.toml_text import toml_text

HOOK = """import importlib
import os
import runpy
import sys

sys.path.insert(0, os.path.dirname(sys.argv[-2]))
FILE, NEW, AT, NEEDLE, BACK, CALLED, RENAMED, PAUSE = sys.argv[1:9]
from core import file_states
file_states.PAUSE = float(PAUSE or file_states.PAUSE)
OLD, DONE = open(FILE, encoding='utf-8', newline='').read(), []


def put(text):
    with open(FILE, 'w', encoding='utf-8', newline='') as file:
        print(text, end='', file=file)


def begin(given):
    if not DONE and NEEDLE in str(given):
        DONE.append('changed')
        if RENAMED == 'True':
            os.utime(NEW, (1, 1))
            os.replace(NEW, FILE)
        else:
            put(open(NEW, encoding='utf-8', newline='').read())
        put_mark()


def end(given):
    if len(DONE) == 1:
        DONE.append('back')
        put(OLD)


def put_mark():
    open(CALLED, 'w').close()


def wrap(place, first):
    module, _, name = place.partition(':')
    owner = importlib.import_module(module)
    *outer, last = name.split('.')
    for one in outer:
        owner = getattr(owner, one)
    real = getattr(owner, last)

    def late(*given, **named):
        first(given)
        return real(*given, **named)
    setattr(owner, last, late)


wrap(AT, begin)
if BACK:
    wrap(BACK, end)
sys.argv = sys.argv[9:]
runpy.run_path(sys.argv[0], run_name='__main__')
"""
DIRECT = """import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(sys.argv[1]))
name = sys.argv[2]
sys.argv = ['commands.py']
from building.build_setup import ready
from building.c.syntax_tree_steps import each
from core.arguments import arguments
from core.folders import keep_inside, start_root
from core.report import report
from syntax.c.dropped_calls import dropped_in
from syntax.c.recorded_reads import FRONTS, Reads, precompiled
from syntax.c.syntax_tree import TREE, hidden_enums

keep_inside(start_root().resolve(), True)
config, values = ready(arguments())
root, folder = Path(values['root']), Path(values['build']) / 'trees'
if name == 'each':
    found = [one for drops, _ in each(config, values, dropped_in, mark='direct') for one in drops]
else:
    flags, header = ['-triple', 'x86_64-unknown-linux-gnu', '-std=c23'], (root / 'build' / 'forced.h').as_posix()
    made, _, why = precompiled(Reads(values['zig'], folder), flags, 'c', [header], lambda path: False)
    command = [values['zig'], *FRONTS, *flags, *TREE, '-include-pch', made.as_posix(), '-x', 'c', '-o', 'none', header]
    found = [one for one in hidden_enums(command, root, folder) for _, number in one['values'].values() if number]
report(['src/direct:1: F7 %s' % (one,) for one in found], 1)
"""
TOGETHER = """import os
import runpy
import sys
import threading
import time

FOLDER, PAUSE = sys.argv[1:3]
sys.path.insert(0, os.path.dirname(sys.argv[3]))
from building.c import taken_branches
from core import file_states, locks
from syntax.c import tree_facts

file_states.PAUSE, ONE = float(PAUSE), threading.Lock()


def wrote(word):
    with ONE, open(os.path.join(FOLDER, str(os.getpid())), 'a', encoding='utf-8') as file:
        print(word, file=file, flush=True)


def words_told():
    words = []
    for name in os.listdir(FOLDER):
        with open(os.path.join(FOLDER, name), encoding='utf-8') as file:
            words += file.read().rpartition('\\n')[0].split()
    return words


def told(owner, name, lock, key):
    real = getattr(owner, name)

    def late(*given):
        word, end = 'made:%s:%s' % (lock, key(*given)), time.monotonic() + 30
        wrote(word)
        words = words_told()
        while words.count(word) < 2 and len({one for one in words if one.startswith('at:%s:' % lock)}) < 2 \\
                and time.monotonic() < end:
            time.sleep(0.05)
            words = words_told()
        return real(*given)
    setattr(owner, name, late)


def opened(name, place=None, real=locks.opened):
    wrote('at:%s:%d' % (name, os.getpid()))
    return real(name, place)


locks.opened = opened
told(tree_facts.Maker, 'kept', 'facts', lambda maker, job, *more: job.key)
told(taken_branches, 'question', 'lines', lambda command: ''.join(command).replace(' ', ''))
sys.argv = sys.argv[3:]
runpy.run_path(sys.argv[0], run_name='__main__')
"""
WAYS = """import os
import sys
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

sys.path.insert(0, os.path.dirname(sys.argv[1]))
from core import file_states

file_states.PAUSE = 3000.0
for name, error in (('end', None), ('error', SystemExit('another job failed')), ('stop', KeyboardInterrupt()),
                    ('pool', BrokenProcessPool('no memory'))):
    path = Path(__file__).with_name('build') / 'kept' / (name + '.txt')
    try:
        with file_states.Looks() as looks:
            looks.keep_sure(file_states.held_now([__file__]), path, name)
            if error:
                raise error
    except BaseException as stop:
        if stop is not error:
            raise
    print('way %s: %d' % (name, path.is_file()))
"""
NESTED = """import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(sys.argv[1]))
from core import locks

place = Path(__file__).with_name('build') / 'locks'
for first, second in (('facts', 'lines'), ('lines', 'facts')):
    try:
        with locks.lone_use(first, 'a check', place), locks.lone_use(second, 'a check', place):
            print('order %s %s: held' % (first, second))
    except SystemExit as stop:
        print('order %s %s: %s' % (first, second, stop))
    with locks.lone_use(second, 'a check', place):
        print('free %s' % second)
"""
WORD = '#pragma once\n\n#define DROPS %d\n'
NAMED = '#pragma once\n\n#define DROPS %s\n'
SAID = {NAMED: ('__NONE__', '__STDC__')}
GENERATED = 'build/made.h'
DIGEST = 'syntax.c.recorded_reads:Reads.digest_of'
LATE = '#pragma once\n\n#include "more.h"\n'
ENUM = '#pragma once\n\nenum drops { DROPS_%s = %%d };\n'
GIVEN = {True: 'static const int GIVEN = NEEDED;\n', False: 'static const int GIVEN = 1;\n'}
SOURCE = '''#include "%s"

static int take(int a)
{
    return (a + a);
}

int %s(int a);
int %s(int a)
{
#if DROPS
    (void)take(a);
#endif
    return (take(a));
}
'''
SHADER = '''module %s;

#define NEEDED 2
#include "%s"
RWStructuredBuffer<int> %s;

#if DROPS
static const int MORE = 1;
#endif

[shader("compute")]
[numthreads(1, 1, 1)]
void main()
{
    %s[0] = 1;
}
'''
RULE = '''// %s
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Own
{
	public static void Read( SyntaxNode node, Report report )
	{
		if ( node is EnumDeclarationSyntax && %s )
		{
			report.Add( "R1 an enumeration stands here", node );
		}
	}
}
'''
OTHERS = '''
[kinds.of_others]
output = "{name}.txt"
steps = [{ run = ["{python}", "tools/none.py", "{output}"] }]
'''
COPIES = '''[kinds.copies]
output = "{name}"
steps = [{ copy = ["{sources}", "{output}"] }]

[kinds.copied_and_run]
output = "{name}"
steps = [{ copy = ["{sources}", "{output}"] }, { run = ["{python}", "tools/none.py", "{output}"] }]

'''
MADE = '''
[kinds.makes]
output = "{name}.h"
steps = [{ run = ["{python}", "tools/makes.py", "{output}"] }]

[[artifact]]
name = "%s"
kind = "makes"
sources = ["tools/makes.py"]

[[artifact]]
name = "%s"
kind = "archive"
sources = ["src/area/one.c"]
inputs = ["{out}/%s.h"]
'''
MAKES = '''import sys

with open(sys.argv[1], 'w', encoding='utf-8') as out:
    out.write('#pragma once\\n\\n#define DROPS 0\\n')
'''
PLANTS = tomllib.loads((Path(__file__).parent / 'planted' / 'csharp.toml').read_text(encoding='utf-8'))
PLANT = PLANTS['files']['Plant.cs']
CLASS, OPEN = 'public sealed class Plant\n', 'public class Plant\n'
OWN, SHARP = 'tools/rules/Own.cs', 'src/Plants/Plant.cs'


@dataclasses.dataclass(frozen=True)
class Moment:
    language: str
    check: str
    fault: str
    at: str
    file: str = 'src/area/word.h'
    needle: str = ''
    back: str = ''
    faulty: int = 1
    renamed: bool = False
    one_way: bool = False
    form: str = ''
    waiting: bool = False


MOMENTS = {
    'the facts of a tree of C': Moment(
        'c', 'dropped_results', 'F7', 'syntax.c.tree_facts:facts_of', needle="source='src/area/one.c'",
        waiting=True),
    'the facts of a tree of C++': Moment(
        'cxx', 'dropped_results', 'F7', 'syntax.c.tree_facts:facts_of', needle="source='src/area/one.cpp'",
        back='syntax.c.tree_facts:Maker.kept'),
    'the lines that a command takes': Moment(
        'c', 'code_in_trees', 'X2', 'building.c.taken_branches:kept_lines', faulty=0, one_way=True,
        waiting=True),
    'a tree for the tests': Moment('c', 'each', 'F7', 'syntax.c.syntax_tree:dumped'),
    'the text that slangc reads': Moment(
        'slang', 'shader_branches', 'X2', 'building.slang.kept_answers:Kept.key', faulty=0),
    'a header alone in Slang': Moment(
        'slang', 'shader_branches', 'H1', 'building.slang.taken_headers:import_refusal'),
    'the code of C#': Moment(
        'csharp', 'csharp_style', 'D1', 'syntax.csharp.csharp_program:asked_program', file=SHARP),
    'the reader of C#': Moment(
        'csharp', 'csharp_style', 'R1', 'syntax.csharp.csharp_program:compile_program', file=OWN),
    'the words of a command in a file': Moment(
        'given', 'dropped_results', 'F7', 'building.c.given_commands:driver', file='src/area/flags.rsp'),
    'the files of a tree': Moment(
        'given', 'dropped_results', 'F7', DIGEST, file=GENERATED, needle='/one.c', renamed=True),
    'the files of a precompiled header': Moment(
        'given', 'dropped_results', 'F7', DIGEST, file='build/forced.h', needle='/forced.h', renamed=True,
        form=NAMED),
    'a precompiled header': Moment(
        'given', 'dropped_results', 'F7', 'syntax.c.recorded_reads:Reads.run', file='build/forced.h',
        needle='-emit-pch', form=NAMED),
    'the enumerations of a precompiled header': Moment(
        'c', 'enums', 'F7', 'syntax.c.syntax_tree:read_through', file='build/forced.h')}
CHANGED = r'(?s)%s.* changed.* while this run read it'
STOPS, RIGHT = 'a changed file stops the run, for %s', 'each later answer is the one of the files, for %s'
SAME = 'a made file with the same bytes stops no run'
ONCE = '2 checks at the same time make each answer 1 time'
DROPPED = 'an answer that waits stays only after a look, for each way out'
ALONE = 'a run that holds the lock of a step takes no second one'
COPIED = 'code that is only copied is no build of others'
BUILT = 'a kind that copies and runs a command needs its compile commands'
DONE = 'a copy with compile commands has the trees of that build'
OURS = 'a file that is only copied keeps our names'
AFTER = 'a header that changed after the build of others is a fault, if it includes a file of that build'
PAUSES, CHECKS = ('0', '3000'), ('dropped_results', 'tree_rules')
CLAIMS = (SAME, ONCE, DROPPED, ALONE, COPIED, BUILT, DONE, OURS, AFTER, *(STOPS % name for name in MOMENTS),
          *(RIGHT % name for name in MOMENTS))
FAULTS = {
    'each question for a made file copies it again': (
        'building/c/syntax_tree_steps.py', ' and not (copy.is_file() and copy.read_bytes() == file.read_bytes())', '',
        SAME),
    'a kind that only copies is a build of others': (
        'core/other_builds.py', "return 'each' not in kind and (bool(runs_of(kind)) or 'commands' in artifact)",
        "return 'each' not in kind", COPIED),
    'a kind that also copies is no build of others': (
        'core/other_builds.py', '(bool(runs_of(kind)) or', "(all('run' in one for one in kind['steps']) or", BUILT),
    'the compile commands of a copy do not count': (
        'core/other_builds.py', " or 'commands' in artifact)", ')', DONE),
    'a copied file has free names': (
        'core/other_builds.py', "('commands' in row or any(map(runs_of, forms)))", 'forms', OURS),
    'the time of a header does not count': (
        'building/c/given_commands.py', 'return header.stat().st_mtime > path.stat().st_mtime', 'return False', AFTER),
    'the time of a header counts beside its digest': (
        'building/c/given_commands.py', 'if digests is None:', 'if header:', AFTER),
    'a header with no digest is as before': (
        'building/c/given_commands.py', 'return digests.get(os.path.normcase(header.as_posix())) != ',
        'return os.path.normcase(header.as_posix()) in digests and digests[os.path.normcase(header.as_posix())] != ',
        AFTER),
    'a header that includes no made file is a fault': (
        'building/c/given_commands.py', ' else path\n    return None\n',
        " else path\n    return 'nothing'\n", AFTER),
    'facts of a changed file stay': (
        'syntax/c/tree_facts.py', 'looks.keep_sure(job.held, None', 'looks.keep_sure(Held(), None',
        RIGHT % 'the facts of a tree of C'),
    'the look at the end of a run is left out': (
        'core/file_states.py', '        if kind is None:\n', '        if False:\n',
        STOPS % 'the facts of a tree of C'),
    'an answer that waits is stored before the look': (
        'core/file_states.py', '            self.rows.append((held, path, text))\n',
        '            if path:\n                stored_text(path, text)\n'
        '            self.rows.append((held, path, text))\n', RIGHT % 'the facts of a tree of C'),
    'an error keeps the answers that wait': (
        'core/file_states.py', '        if kind is None:\n',
        '        for _, path, text in self.rows:\n            stored_text(path, text)\n        if kind is None:\n',
        DROPPED),
    '2 checks make the same facts': (
        'syntax/c/tree_facts.py', "                'facts', 'the trees'",
        "                'facts.' + name, 'the trees'", ONCE),
    'a step takes a second lock': ('core/locks.py', '        if before:\n', '        if False:\n', ALONE),
    'the facts wait inside of the lock of the lines': (
        'building/c/taken_branches.py', 'place), Looks() as looks, ',
        "place), locks.lone_use('facts', 'the trees', place), Looks() as looks, ", ONCE),
    '2 checks ask the same commands': (
        'building/c/taken_branches.py', "locks.lone_use('lines', 'the lines that a command takes', place), ", '',
        ONCE),
    'a file that changes and changes back is the same': (
        'core/file_states.py', 'return (held.st_mtime_ns, held.st_size)', 'return (held.st_size, path)',
        RIGHT % 'the facts of a tree of C++'),
    'lines of a changed file stay': (
        'building/c/taken_branches.py', 'looks.keep_sure(one.held, ',
        'looks.keep_sure(Held(), ', RIGHT % 'the lines that a command takes'),
    'a tree of a changed file stays': (
        'syntax/c/syntax_tree.py', '            files[key].sure()\n', '', RIGHT % 'a tree for the tests'),
    'an answer of slangc for a changed file stays': (
        'building/slang/kept_answers.py',
        'looks.keep_sure(rows[path][1], ', 'looks.keep_sure(included_files.Held(), ',
        RIGHT % 'a header alone in Slang'),
    'slangc reads a text that is not in the key': (
        'building/slang/kept_answers.py',
        'text = included_files.facts(included_files.full(self.root / path), self.memo)[0]',
        'text = (self.root / path).read_bytes()', RIGHT % 'the text that slangc reads'),
    'an answer about changed code of C# stays': (
        'syntax/csharp/csharp_program.py', '        held.sure()\n        write_whole', '        write_whole',
        RIGHT % 'the code of C#'),
    'a reader of C# with a changed rule stays': (
        'syntax/csharp/csharp_program.py', '            held.sure()\n', '', RIGHT % 'the reader of C#'),
    'the words of a changed file stay': (
        'building/c/given_commands.py', '    held.sure()\n', '', RIGHT % 'the words of a command in a file'),
    'a tree reads a file that its record does not name': (
        'syntax/c/tree_facts.py', '        job.held.need_named(names)\n', '', RIGHT % 'the files of a tree'),
    'a precompiled header has a file that its record does not name': (
        'syntax/c/recorded_reads.py', '            held.need_named(names.names_read())\n', '',
        RIGHT % 'the files of a precompiled header'),
    'a wrong record stays': (
        'core/file_states.py', '                cleared(self.record)\n', '', RIGHT % 'the files of a tree'),
    'a precompiled header of a changed file stays': (
        'syntax/c/recorded_reads.py', '            held.sure()\n            if not', '            if not',
        RIGHT % 'a precompiled header'),
    'enumerations of a changed file stay': (
        'syntax/c/syntax_tree.py', '            files_forced(made).sure()\n', '',
        RIGHT % 'the enumerations of a precompiled header')}


def texts_of(draw, one, name):
    if one.file == SHARP:
        return PLANT, PLANT.replace(CLASS, OPEN)
    if one.file == OWN:
        word = '%s %d' % (name, time.time_ns())
        return RULE % (word, 'node.RawKind < 0'), RULE % (word, 'node.RawKind > 0')
    if one.file.endswith('.rsp'):
        return '-DDROPS=0\n', '-DDROPS=1\n'
    if one.fault == 'H1':
        return tuple(WORD % 1 + GIVEN[broken] for broken in (False, True))
    form = ENUM % draw.word().upper() if one.check == 'enums' else WORD
    form, words = one.form or form, SAID.get(one.form, (0, 1))
    return form % words[0], form % words[1]


def artifacts_of(one, name):
    if one.language == 'csharp':
        return PLANTS['project']['.toolchain/config/artifacts.toml']
    kinds = {'given': 'of_others', 'slang': 'program'}
    row = {'name': name, 'kind': kinds.get(one.language, 'archive'), 'sources': [source_of(one)[0]]}
    row.update({'commands': 'src/area/commands.json'} if one.language == 'given' else {'include': ['src/area']})
    return toml_text({'artifact': [row]}) + OTHERS * (one.language == 'given')


def source_of(one):
    ending = {'cxx': 'cpp', 'slang': 'slang'}.get(one.language, 'c')
    return 'src/area/one.' + ending, SHADER if one.language == 'slang' else SOURCE


def project_of(draw, one, texts):
    name, word = draw.word(), draw.word()
    files = {'.toolchain/config/artifacts.toml': artifacts_of(one, name)}
    if one.language == 'csharp':
        files[SHARP] = PLANT
        files.update({'.toolchain/config/csharp.toml': '[csharp]\nrules = ["%s"]\n' % OWN} if one.file == OWN else {})
    else:
        path, form = source_of(one)
        read = 'word.h' if one.file.endswith('word.h') or one.check == 'enums' else 'none.h'
        files['src/area/' + read] = WORD % 0 if read == 'word.h' else '#pragma once\n'
        read = '../../' + one.file if one.file == GENERATED else read
        files[path] = form % ((word, read, word + '_data', word + '_data') if one.language == 'slang'
                              else (read, word, word))
    if one.language == 'given':
        more = ['@src/area/flags.rsp'] * one.file.endswith('.rsp') + ['-include', 'build/forced.h'] * (
            one.file == 'build/forced.h')
        files['src/area/commands.json'] = toml_words(['zig', 'cc', '-std=c23', *more, '-c', path], path)
    return Project(name, (), tuple({**files, one.file: texts[0]}.items()))


def toml_words(words, path):
    return '[{"directory": ".", "file": "%s", "arguments": [%s]}]\n' % (
        path, ', '.join('"%s"' % one for one in words))


class Asked:
    def __init__(self, world, root, one):
        self.world, self.root, self.moment = world, root, one
        self.direct = one.check in ('each', 'enums')
        self.scripts, self.pause = {name: world.place / (name + '.py') for name in ('hook', 'direct')}, ''
        for path, text in zip(self.scripts.values(), (HOOK, DIRECT)):
            put_text(path, text)

    def answer(self, hook=()):
        more = (str(self.scripts['direct']),) if self.direct else ()
        return self.world.run(self.root, self.moment.check, hook=(*hook, *more))

    def changed(self, new):
        given, called = self.world.place / 'new.txt', self.world.place / 'called'
        put_text(given, new)
        called.unlink(missing_ok=True)
        said = self.answer((str(self.scripts['hook']), str(self.root / self.moment.file), str(given), self.moment.at,
                         self.moment.needle, self.moment.back, str(called), str(self.moment.renamed), self.pause))
        if not called.is_file():
            raise ValueError('no tool calls %s: %s' % (self.moment.at, said.text))
        return said


def wrong_after(name, asked, steps):
    for texts, faulty in steps:
        for path, text in texts.items():
            put_text(asked.root / path, text)
        said = asked.answer()
        found = re.findall(r'^(?:src|tools)/\S+?:\d+: %s ' % asked.moment.fault, said.text, re.M)
        if bool(found) != faulty or said.status not in (0, 1):
            yield '%s: %s with %s: %s' % (RIGHT % name, found, texts, said.text[-1500:])


def readers_removed(store, root):
    for made in (store / 'csharp_program').glob('*'):
        with contextlib.suppress(OSError):
            if str(root) in (made / 'given.rsp').read_text(encoding='utf-8'):
                cleared(made)


def asked_at(draw, world, name, one, pause=''):
    texts = texts_of(draw, one, name)
    flip = 0 if one.one_way else draw.below(2)
    order, faulty = (texts[::-1], 1 - one.faulty) if flip else (texts, one.faulty)
    late, more = one.renamed, one.file.rpartition('/')[0] + '/more.h'
    project = project_of(draw, one, order)
    root = world.folder('at%d_%s' % (list(MOMENTS).index(name), pause), project)
    put_text(root / one.file, order[0])
    if late:
        put_text(root / more, order[1])
    asked = Asked(world, root, one)
    asked.pause = pause
    said = asked.changed(LATE if late else order[1])
    wrong = [] if said.status and re.search(CHANGED % re.escape(more if late else one.file), said.text) else [
        '%s: %s: %s' % (STOPS % name, said.status, said.text[-1500:])]
    steps = [({one.file: LATE, more: text}, bool(at == faulty)) for at, text in ((1, order[1]), (0, order[0]))] \
        if late else [({one.file: order[at]}, at == faulty) for at in (0, 1)]
    wrong += wrong_after(name, asked, steps)
    readers_removed(world.tools.store, root)
    return repr((flip, project.name, one)), wrong


def copied(draw, world):
    first, second, plain, apart, done = (draw.word() for _ in range(5))
    code = {name: 'src/area/%s%s' % (name.title() if name == plain else name, end) for name, end in (
        (first, '.h'), (second, '.h'), (plain, '.c'), (apart, '.c'), (done, '.c'))}
    kinds = {first: 'file', second: 'copies', plain: 'copies', apart: 'copied_and_run', done: 'copies'}
    rows = [{'name': name + '.txt', 'kind': kinds[name], 'sources': [path],
             **({'commands': 'src/area/commands.json'} if name == done else {})} for name, path in code.items()]
    texts = {path: 'int %s(int a)%s\n' % (name, ';' if path.endswith('.h') else '\n{\n    return (a + a);\n}')
             for name, path in code.items()}
    texts['src/area/commands.json'] = toml_words(['zig', 'cc', '-std=c23', '-c', code[done]], code[done])
    texts['.toolchain/config/artifacts.toml'] = COPIES + toml_text({'artifact': draw.order(rows)})
    root = world.folder('copied', Project(draw.word(), (), tuple(texts.items())))
    said = world.run(root, 'check', '--only', 'code_in_trees', '--only', 'project_layout').text
    asked = re.findall(r'^X2 no tree shows the 1 files of the artifact (\w+)\.txt: state in commands ', said, re.M)
    alone = re.findall(r'^(\S+):1: X2 no target compiles the code of this file', said, re.M)
    named = re.findall(r"^(\S+): '\S+' is not in snake_case$", said, re.M)
    wrong = {COPIED: {*asked} & {first, second, plain} or {code[plain]} - {*alone}, BUILT: {apart} - {*asked},
             DONE: {done} & {*asked} or {code[done]} & {*alone}, OURS: {code[plain]} ^ {*named}}
    claim(not any(wrong.values()), *('%s: not %s: %s' % (what, sorted(some), said[-1500:])
                                     for what, some in wrong.items() if some))


def made_again(draw, world):
    made, name, word = draw.word(), draw.word(), draw.word()
    root = world.folder('made', Project(name, (), (
        ('.toolchain/config/artifacts.toml', MADE % (made, name, made)), ('tools/makes.py', MAKES),
        ('src/area/one.c', SOURCE % (made + '.h', word, word)))))
    said = world.run(root, 'code_in_trees')
    found = re.findall(r'^src/area/one\.c:\d+: X2 ', said.text, re.M)
    claim(len(found) == 1, '%s: %s' % (SAME, said.text[-1500:]))


def made_once(draw, world):
    one, told, script = MOMENTS['the facts of a tree of C'], world.place / 'told', world.place / 'together.py'
    root = world.folder('both', project_of(draw, one, texts_of(draw, one, ONCE)))
    (root / 'build' / 'tmp').mkdir(parents=True)
    put_text(script, TOGETHER)
    told.mkdir()
    running = [world.tools.begin(root, check, hook=(str(script), str(told), PAUSES[1]),
                                 more={'MTC_FOLDER': str(root / 'build')}) for check in CHECKS]
    said = [world.tools.end(one) for one in running]
    made = [one for path in sorted(told.iterdir(), key=Path.as_posix)
            for one in re.findall(r'^made:(\S+)', path.read_text(encoding='utf-8'), re.M)]
    twice = sorted({one.partition(':')[0] for one in made if made.count(one) > 1})
    both = {one.partition(':')[0] for one in made} == {'facts', 'lines'}
    claim(both and not twice and all(one.status in (0, 1) for one in said),
          '%s: %s in %s: %s' % (ONCE, twice, made, [one.text[-700:] for one in said]))


def changed_after(draw, world):
    made, reads, alone, word = (draw.word() for _ in range(4))
    path, commands = 'src/area/one.c', 'src/area/commands.json'
    headers = {'src/area/%s.h' % reads: '#pragma once\n\n#include "%s.h"\n' % made,
               'src/area/%s.h' % alone: '#pragma once\n'}
    root = world.folder('plugin', Project(draw.word(), (), (
        ('.toolchain/config/artifacts.toml', toml_text({'artifact': [
            {'name': draw.word(), 'kind': 'of_others', 'sources': [path, *headers], 'commands': commands}]}) + OTHERS),
        ('build/others/%s.h' % made, WORD % 0), *headers.items(), (path, '#include "%s.h"\n' % alone + SOURCE % (
            reads + '.h', word, word)),
        (commands, toml_words(['zig', 'cc', '-std=c23', '-I', 'build/others', '-c', path], path)))))
    list_of, now = root / (commands + '.sha256'), (root / commands).stat().st_mtime
    for form, is_changed in draw.order([(form, state) for form in ('time', 'digest', 'none') for state in (0, 1)]):
        newer = is_changed if form == 'time' else 1 - is_changed
        digests = {one: hashlib.sha256((text + '\n' * is_changed).encode()).hexdigest()
                   for one, text in headers.items()}
        listed = digests if form == 'digest' or not is_changed else {}
        put_text(list_of, ''.join('%s  ../../%s\n' % (digest, one) for one, digest in listed.items()))
        if form == 'time':
            list_of.unlink()
        for one in headers:
            os.utime(root / one, (now + (100 if newer else -100),) * 2)
        said = world.run(root, 'code_in_trees')
        told = re.findall(r'(?m)^(\S+):1: X2 this header changed after \S+, and the build makes (\S+): run', said.text)
        wanted = [(one, 'build/others/%s.h' % made) for one in list(headers)[:1]] * is_changed
        claim(told == wanted, '%s: %s, %d: %s, and not %s: %s' % (
            AFTER, form, is_changed, told, wanted, said.text[-900:]))


def kept_after(world):
    root = world.folder('ways')
    script = root / 'ways.py'
    put_text(script, WAYS)
    said = world.run(root, 'none', hook=(str(script),))
    found = re.findall(r'^way (\w+): (\d+)', said.text, re.M)
    claim(found == [('end', '1'), ('error', '0'), ('stop', '0'), ('pool', '0')], '%s: %s' % (DROPPED, said.text[-700:]))


def stopped_order(world):
    root = world.folder('nested')
    script = root / 'nested.py'
    put_text(script, NESTED)
    said = world.run(root, 'none', hook=(str(script),))
    found = re.findall(r'^order (\w+) (\w+): .*holds the lock (\w+) and asks for the lock (\w+)', said.text, re.M)
    free = re.findall(r'^free (\w+)', said.text, re.M)
    claim(found == [('facts', 'lines') * 2, ('lines', 'facts') * 2] and free == ['lines', 'facts'],
          '%s: %s' % (ALONE, said.text[-700:]))


def holds(draw, world):
    if world.aimed in ('', COPIED, BUILT, DONE, OURS):
        copied(draw.inner('copied'), world)
    if world.aimed in ('', SAME):
        made_again(draw.inner('made'), world)
    if world.aimed in ('', ONCE):
        made_once(draw.inner('both'), world)
    if world.aimed in ('', AFTER):
        changed_after(draw.inner('after'), world)
    if world.aimed in ('', ALONE):
        stopped_order(world)
    if world.aimed in ('', DROPPED):
        kept_after(world)
    rows = [asked_at(draw.inner(name), world, name, one, pause) for name, one in MOMENTS.items()
            for pause in (PAUSES if one.waiting else ('',)) if world.aimed in ('', STOPS % name, RIGHT % name)]
    wrong = [text for _, found in rows for text in found]
    claim(not wrong, *wrong)
    return repr([text for text, _ in rows])
