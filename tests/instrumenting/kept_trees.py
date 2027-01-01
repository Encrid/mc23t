# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""kept_trees: a kept syntax tree, and a kept answer of slangc, give the answer
of the code as it is now.

A tree is large, so a run keeps it for the next one. If a tree outlives its code,
each check that reads it is wrong and says nothing. The rule changes a
project some times, and asks 1 check after each change. Each change moves the
answer, so an old tree always shows.

Ways     What a source can read, for each language. far and near are 2 folders
         with a header of 1 name. chosen is the header that a macro names, and
         loud says if the build defines the word that a source asks for.
SOURCE   A source that drops a result if its condition holds. main asks the
         header pick, other the header chosen, and loud asks for the word. The
         check names the line.
SHADER   The same for a shader. Only the one that asks for the word gets it, since
         slangc answers again for each new command. Its check names a branch that no command takes,
         so it names the line if the condition does not hold.
BY_MACRO A shader imports a module that a macro names, and a module of the same name
         in near can hide it. Then no command compiles the hidden one.
STEPS    The changes, in the order of the run. 1 step changes 1 thing of each
         source. In half files, each kept file is cut. The last step changes
         nothing.
KEPT     A run with no change makes no tree again, but 1. The header that other
         includes has its name in a third file, so nobody knows it before the
         compile.
NEEDED   The steps that a claim needs, if it does not need all. A run with a
         fault of that claim has no other step, and 1 language of its check. A
         step that is left out changes nothing. Else the last run of KEPT would
         read other code than the first one, and make its trees again.
OLD      A tree that no run read for more days than this goes. A younger one
         stays. 1 run is enough to see it.
EDITS    A person changes the code of the tools while they run. The processes that
         read the trees start later, so they have the new code.
MACROS   The macros of 2 compilers, 1 of them in the store. It asks for them again
         with a new project, with a new word of the environment, and with new
         bytes of the compiler. At last the store is a folder of the repository,
         since the guard of the rule refuses each write there.
HEARD    Writes each question that a check asks zig. In a new cache, a question that
         links builds the C library too, and its lines cut the answer.
NO_MARK  These folders keep no answer, and the layers let no folder with a kept answer
         use them.
MARKED   Gives the mark of each store of the tools: what it puts in the key for the
         code that makes its answers.
LEAST    At least so many stores have a mark.
SPENT    Tells each plan of an artifact and each start of the processes that read
         the trees. Both took a third of the time of a check of many artifacts.
         It also tells each question for the lines that the shaders take, and
         for the macros of a compiler.
READ     The languages of its project, for a run with a fault of 1 claim.
shares   The project of `spends` asked for the macros before. A run with a fault
         of this claim has a small project for that.
ONLY_SHADERS
         A header whose code no tree of C shows.
STOPPED  Keeps an answer with the tools, and the system ends the program just
         before the answer gets its name. A day later, the next run does the
         same work. The part of the first run goes then, and a younger one stays.
NAMES    The names and the macros in the headers of a compiler stay in files beside
         them. A compiler that a person installed gets no file.
bodies   The macros of 1 header: 2 bodies of 1 name, a body of 2 lines, and a name
         that begins with the first one.
"""
import collections
import dataclasses
import json
import os
import re
import time
import tomllib
from pathlib import Path

from projects.claims import claim
from projects.put_files import put_data, put_text
from projects.small_projects import HERE, Project, draw_project
from projects.toml_text import toml_text

BASE = '''#pragma once

static inline int twice(int a)
{
    return (a + a);
}
'''
HEADER = '#pragma once\n\n#define SAID_%s %d\n'
SOURCE = '''#include "base.%s"
#include %s

int %s(int a);
int %s(int a)
{
#if %s
    (void)twice(a);
#endif
    return (twice(a));
}
'''
SHADER = '''module %s;

#include %s
RWStructuredBuffer<int> %s;

#if %s
static const int MORE = 1;
#endif

[shader("compute")]
[numthreads(1, 1, 1)]
void main()
{
    %s[0] = 1;
}
'''
MODULE = 'module part_%s;\n\npublic static const int PART = 1;\n'
BY_MACRO = '\n#define NAMED part_%s\nimport NAMED;\n'
NAMES = """import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(sys.argv[2]))
from syntax.c.included_files import names_kept
from syntax.c.possible_names import HEADERS, Kept, macros_kept

places, names = [part.split('|') for part in sys.argv[1].split('?')]
for one in places:
    first, then = [(names_kept(Path(one, 'lib')), macros_kept(Path(one, 'lib'), 'any')) for _ in range(2)]
    kept = Kept(then[1].partition(HEADERS)[2])
    print('read' if first == then else 'lost', len(os.listdir(one)))
    print(*(b'+'.join(sorted(b''.join(body.split()) for body in kept.get(name.encode()))).decode() for name in names))
"""
EDITS = """import os
import runpy
import sys

sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
from syntax.c import tree_facts

with open(os.path.join(os.path.dirname(tree_facts.__file__), 'dropped_calls.py'), 'a', encoding='utf-8') as file:
    file.write('\\n')
runpy.run_path(sys.argv[0], run_name='__main__')
"""
HEARD = """import os
import runpy
import sys

RECORD = open(sys.argv[1], 'w', encoding='utf-8')


def heard(event, given):
    if event == 'subprocess.Popen' and '-###' in given[1]:
        RECORD.write((given[1] if isinstance(given[1], str) else ' '.join(given[1])).replace(' ', '|') + '\\n')
        RECORD.flush()


sys.addaudithook(heard)
sys.argv = sys.argv[2:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name='__main__')
"""
MACROS = """import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(sys.argv[2]))
from building.c import predefined_macros as macros

asked, (*places, locked) = [], [Path(one) for one in sys.argv[1].split('|')]
macros.said_by = lambda command: asked.append(command) or '#define ONE 1\\n'
macros.store_folder = lambda: places[0]


def told(place, build, name='zig.exe'):
    before = len(asked)
    values = {'zig': str(place / name), 'build': str(places[1] / build), 'jobs': 1}
    macros.macros_given(values, [('a-b-c', [])])
    print('new' if len(asked) > before else 'kept', end=' ')


for place in places:
    told(place, 'one')
    told(place, 'one')
    told(place, 'two')
    for word in ('CCC_OVERRIDE_OPTIONS', 'ZIG_LIB_DIR', 'ZIG_PROGRESS'):
        os.environ[word] = place.name
        told(place, 'two')
    (place / 'zig.exe').write_bytes(b'another')
    told(place, 'two')
    print('beside' if (place / 'macros').is_dir() else 'alone')
macros.store_folder = lambda: locked
told(locked, 'three', 'commands.py')
told(locked, 'three', 'commands.py')
print('beside' if (locked / 'macros').is_dir() else 'alone')
"""
ENDS = 9
STOPPED = """import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(sys.argv[2]))
from building.c import predefined_macros as macros
from syntax.c import syntax_tree

way, build, name, ends = sys.argv[1].split('|')
build = Path(build)
macros.said_by, macros.store_folder = lambda command: '#define ONE 1\\n', lambda: build
if ends:
    os.replace = lambda *_: os._exit(%d)
if way == 'macros':
    macros.macros_given({'zig': str(build / 'zig.exe'), 'build': str(build / 'one'), 'jobs': 1}, [('a-b-c', [])])
else:
    syntax_tree.pruned(build / 'trees', ())
    syntax_tree.stored_at(build / name / 'answer.json', {})
""" % ENDS
MARKED = '''import importlib, json, re, sys
from pathlib import Path

home = Path(sys.argv[1])
sys.path.insert(0, str(home))
found = {}
for path in sorted(home.rglob('*.py'), key=Path.as_posix):
    for name in re.findall(r'(?m)^(?:def )?(OWN|MARK|mark_of)(?: = .*(?:hashlib|code_mark)|[(])',
                           path.read_text(encoding='utf-8')):
        place = path.relative_to(home)
        value = getattr(importlib.import_module('.'.join(place.with_suffix('').parts)), name)
        found[place.as_posix()] = str(value(()) if name == 'mark_of' else value)
print(json.dumps(found))
'''
SPENT = """import concurrent.futures.process as processes
import os
import runpy
import sys

sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
from building.c import predefined_macros as macros
from building.c import syntax_tree_steps as steps
from building.slang import taken_headers

planned, started, taken = steps.planned, processes.ProcessPoolExecutor.__init__, taken_headers.lines_taken
said_by = macros.said_by


def plan_told(config, values, artifact, *more):
    print('PLAN %s %s' % (artifact['name'], values['target']))
    return planned(config, values, artifact, *more)


def start_told(*given, **named):
    print('READERS start')
    started(*given, **named)


def taken_told(args, config):
    print('HEADERS taken')
    return taken(args, config)


def macros_told(command):
    print('MACROS asked')
    return said_by(command)


steps.planned, processes.ProcessPoolExecutor.__init__, taken_headers.lines_taken = plan_told, start_told, taken_told
macros.said_by = macros_told
runpy.run_path(sys.argv[0], run_name='__main__')
"""
ONLY_SHADERS = '#pragma once\n\n#ifdef __SLANG__\nstatic const int %s = 1;\n#endif\n'
LEAST = 9
NO_MARK = 'checks', 'setup', 'commands.py'
MARKED_LAYERS = '''import sys

sys.path.insert(0, sys.argv[1])
from core.own_code import LAYERS

print(*LAYERS)
'''
SAID = 8
TOLD = 6
ENDINGS = {'c': ('c', 'h'), 'cxx': ('cpp', 'hpp'), 'slang': ('slang', 'h')}
KINDS = {'slang': 'program'}
CHECKS = {'c': 'dropped_results', 'cxx': 'dropped_results', 'slang': 'shader_branches'}
OLD = 14
CODE, KEPT, GONE = 'the answer is the one of the code', 'a tree stays while its code does', 'only an old tree goes'
ANSWER, STAYS = 'the answer of slangc is the one of the code', 'an answer of slangc stays while its files do'
BESIDE = 'only a compiler of the store gets a file with the names'
BODIES = 'the kept macros are those of the headers'
FETCHED = 'fetch reads the headers, so no later run has to'
EDITED = 'a run stops if the code of the tools changes under it'
ASKED = 'a question about a command links nothing'
SPARED = 'a check plans each artifact 1 time for a language, and starts the readers of the trees 1 time'
RENEWED = 'another environment or another compiler gives new macros'
LOCKED = 'a store that this run cannot write gives its answers and keeps none'
LEFT = 'what a stopped run left beside the kept answers goes'
NO_WRITE = 'PermissionError: [' if os.name == 'nt' else 'OSError: [Errno 30]'
LOCKED_PLACE = Path(__file__).resolve().parents[2] / 'src' / 'code'
SHARED = 'the projects of a store ask a compiler 1 time for its macros'
ASIDE = 'a check asks 1 time what the shaders take of all headers'
READ = {SPARED: ('c', 'cxx'), ASIDE: ('c', 'slang')}
MARKS = 'a change of any code that makes a kept answer makes it old'
LAYERED = 'a mark knows each folder of the setting [check] layers'
CLAIMS = (CODE, KEPT, GONE, ANSWER, STAYS, BESIDE, EDITED, ASKED, BODIES, FETCHED, SPARED, ASIDE, SHARED,
          RENEWED, LOCKED, LEFT, MARKS, LAYERED)
FAULTS = {
    'the facts of a tree name only the code beside them': (
        'syntax/c/tree_facts.py', "MARK = code_mark('syntax')[:16]",
        "MARK = __import__('hashlib').sha256(b''.join(path.read_bytes() for path in sorted("
        "Path(__file__).parent.glob('*.py')))).hexdigest()[:16]", MARKS),
    'a mark names the code of its own folder alone': (
        'core/own_code.py', 'LAYERS[:LAYERS.index(layer) + 1]', '[layer]', MARKS),
    'the mark misses a folder that the setting of the layers names': (
        'core/own_code.py', "'syntax', 'fetching', 'building'", "'syntax', 'building'", LAYERED),
    'each group of trees starts its own readers': (
        'syntax/c/tree_facts.py', '        if not self.pool:', '        if True:', SPARED),
    'each project asks for the macros again': (
        'building/c/predefined_macros.py', "store_folder() / 'macros' if", "trees.parent / 'macros' if", SHARED),
    'a compiler of a person gives a file of the store': (
        'building/c/predefined_macros.py', 'if zig.is_relative_to(store_folder())', 'if zig', BESIDE),
    'a store that nobody can write stops the check': (
        'building/c/predefined_macros.py', 'with contextlib.suppress(OSError):', 'if True:', NO_WRITE, LOCKED),
    'a part has a name that nobody knows later': (
        'core/files.py', '_put_by_part(part_beside(path), path',
        "_put_by_part(path.with_name(part_beside(path).name[-13:]), path", LEFT),
    'the parts beside the trees stay': (
        'syntax/c/syntax_tree.py', '        old_removed(place)\n', '        pass\n', LEFT),
    'the parts beside the macros stay': (
        'building/c/predefined_macros.py', '                old_removed(folder)\n', '', LEFT),
    'an old environment gives the macros': (
        'building/c/predefined_macros.py', '[asked, words, ', '[asked, ', RENEWED),
    'an old compiler gives the macros': (
        'building/c/predefined_macros.py', 'compiler.st_mtime_ns, compiler.st_size, ', '', RENEWED),
    'the shaders are asked for each header': (
        'building/c/code_trees.py', 'if taken_there is None and path', 'if path', ASIDE),
    'the jobs of the trees plan all artifacts again': (
        'building/c/syntax_tree_steps.py', '    if not needing:\n        return\n', '', SPARED),
    'the question asks for a program': ('syntax/c/front_commands.py', "ASKS = '-###', '-c'", "ASKS = '-###',", ASKED),
    'a process with other code makes facts': ('syntax/c/tree_facts.py', 'if self.mark != MARK:', 'if False:', EDITED),
    'a compiler of a person gets a file': ('syntax/c/included_files.py', 'if not is_own(kept):', 'if False:', BESIDE),
    'no compiler gets a file': ('syntax/c/included_files.py', 'if not is_own(kept):', 'if True:', BESIDE),
    'a compiler of a person gets a file of macros': (
        'syntax/c/possible_names.py', 'if is_own(kept):', 'if True:', BESIDE),
    'a macro gives the body of a longer name': (
        'syntax/c/possible_names.py', "mark = name + b' '", 'mark = name', BODIES),
    'the second line of a macro is lost': (
        'syntax/c/possible_names.py', "body.replace(b'\\n', b' ')", 'body', BODIES),
    'fetch reads no headers': (
        'fetching/fetch.py', "if args.toolchain or any('headers'", "if args.toolchain or any('no headers'", FETCHED),
    'a header is no part of the key': (
        'syntax/c/syntax_tree.py', "included_files.digest(path, memo))", "b'')", CODE),
    'a macro of the build is no part of the key': (
        'syntax/c/syntax_tree.py', 'included_files.macro_used(flag, files, memo) \\\n', 'False \\\n', CODE),
    'the key of a source is new in each run': (
        'syntax/c/syntax_tree.py', "    whole.update(b'\\2' + ", "    whole.update(os.urandom(8) + ", KEPT),
    'a header of a shader is no part of the key': (
        'building/slang/kept_answers.py', 'included_files.digest(one, memo).hex()', "''", ANSWER),
    'an import that a macro names is no part of the key': (
        'building/slang/kept_answers.py', ' or by_macro(files, words, memo)', '', ANSWER),
    'slangc answers again in each run': (
        'building/slang/kept_answers.py', 'if value is not None}', 'if False}', STAYS),
    'each tree that this run does not read goes': (
        'syntax/c/syntax_tree.py', 'and path.stat().st_mtime < old', '', GONE),
    'a tree stays for all time': ('syntax/c/syntax_tree.py', 'UNREAD_DAYS * 86400', 'UNREAD_DAYS * 86400000', GONE)}
FOUND = re.compile(r'^(src/\S+?):(\d+): (?:F7|X2) ', re.M)
COUNTS = {name: re.compile(r'^%s, (\d+) of them kept' % start, re.M) for name, start in (
    ('dropped_results', r'the trees: \d+ jobs need \d+ trees'), ('shader_branches', r'slangc: \d+ answers'))}
CLAIMED = {'dropped_results': (CODE, KEPT, GONE), 'shader_branches': (ANSWER, STAYS)}


@dataclasses.dataclass(frozen=True)
class Ways:
    language: str
    name: str
    word: str
    far: bool = False
    near: bool | None = None
    near_first: bool = True
    chosen: bool = False
    loud: bool = False


STEPS = {
    'the first run': {},
    'a changed header, a new word and a new name of a header': dict(far=True, loud=True, chosen=True),
    'a new header that hides the other': dict(near=False),
    'a new order of the folders, a word less, and half files': dict(near_first=False, loud=False), 'same': {}}
NEEDED = {KEPT: ('the first run', 'same'), STAYS: ('the first run', 'same'), GONE: ('the first run',)}


def sources_of(header):
    return (('main', '"pick.%s"' % header, 'SAID_PICK'), ('loud', '"one.%s"' % header, 'defined(LOUD)'),
            ('other', '"names.%s"\n#include NAMED' % header, 'SAID_CHOSEN'))


def modules(ways):
    folders = ['far'] + ['near'] * (ways.near is not None) if ways.language == 'slang' else []
    return ['src/%s/%s/part_%s.slang' % (ways.name, folder, ways.word) for folder in folders]


def project_of(every):
    texts, artifacts = {}, []
    for ways in every:
        ending, header = ENDINGS[ways.language]
        top, mine = 'src/%s/' % ways.name, {'far/pick': HEADER % ('PICK', ways.far)}
        mine.update({'base/base': BASE} if ways.language != 'slang' else {})
        mine.update({'near/pick': HEADER % ('PICK', ways.near)} if ways.near is not None else {})
        mine.update({'base/' + name: HEADER % ('CHOSEN', name == 'two') for name in ('one', 'two')})
        mine['base/names'] = '#pragma once\n\n#define NAMED "%s.%s"\n' % ('two' if ways.chosen else 'one', header)
        texts.update({'%s%s.%s' % (top, path, header): text for path, text in mine.items()})
        texts.update({path: MODULE % ways.word for path in modules(ways)})
        for name, read, says in sources_of(header):
            own = '%s_%s' % (name, ways.word)
            texts['%s%s.%s' % (top, name, ending)] = SHADER % (own, read, own + '_data', says, own + '_data') \
                + BY_MACRO % ways.word * (name == 'loud') \
                if ways.language == 'slang' else SOURCE % (header, read, own, own, says)
        order = ('near', 'far') if ways.near_first else ('far', 'near')
        sources = ['%s%s.%s' % (top, name, ending) for name, _, _ in sources_of(header)]
        groups = [[one] for one in sources] if ways.language == 'slang' else [sources]
        artifacts += [{'name': '%s_%d' % (ways.name, number), 'kind': KINDS.get(ways.language, 'archive'),
                       'defines': ['LOUD=1'] * (ways.loud and top + 'loud.' + ending in group), 'sources': group,
                       'include': [top + 'base', *(top + one for one in order)]}
                      for number, group in enumerate(groups)]
    texts['.toolchain/config/artifacts.toml'] = toml_text({'artifact': artifacts})
    return Project(every[0].name, (), tuple(texts.items()))


def dropped(ways):
    picked = ways.near if ways.near is not None and ways.near_first else ways.far
    rows = ('main', SAID, picked), ('loud', SAID, ways.loud), ('other', SAID + 1, ways.chosen)
    paths = modules(ways)
    unread = paths[:1] * ways.near_first + paths[1:] * (not ways.near_first) if len(paths) > 1 else []
    if ways.language == 'slang':
        rows = [(name, line - SAID + TOLD, not holds_now) for name, line, holds_now in rows]
    return {('src/%s/%s.%s' % (ways.name, name, ENDINGS[ways.language][0]), str(line))
            for name, line, drops in rows if drops} | {(path, '1') for path in unread}


def aged(folder, days):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / ('%064x.json' % days)
    put_text(path, '{}')
    then = time.time() - days * 86400
    os.utime(path, (then, then))
    return path


def said_wrong(world, root, check, every, step):
    said, mine = world.checked(root, check), [ways for ways in every if CHECKS[ways.language] == check]
    found, wanted = set(FOUND.findall(said.text)), set().union(*map(dropped, mine))
    right, stays, *_ = CLAIMED[check]
    if found != wanted or said.status != bool(wanted):
        yield '%s: %s: %s, and not %s: %s' % (right, step, sorted(found), sorted(wanted), said.text[-1500:])
    kept = [int(count) for count in COUNTS[check].findall(said.text)]
    if step == 'same' and (len(kept) < len(mine) or 0 in kept):
        yield '%s: %s' % (stays, said.text[-1500:])


def named_beside(draw, world):
    root = world.folder('beside', draw_project(draw.inner('beside'), languages=('c',)))
    script, places = world.place / 'names.py', [world.place / 'person', root / 'build' / 'zig']
    put_text(script, NAMES)
    word, numbers = draw.word(), [str(100 + draw.below(100) * 5 + at) for at in range(4)]
    bodies = {word: numbers[:2], word + '_more': [numbers[2]], 'a_' + word: ['/*a*/' + numbers[3]]}
    text = '#define %s %s\n#undef %s\n#define %s %s\n#define %s %s\n#define a_%s /* a\n*/ %s\n' % (
        word, numbers[0], word, word, numbers[1], word + '_more', numbers[2], word, numbers[3])
    for place in places:
        (place / 'lib' / 'include').mkdir(parents=True)
        put_text(place / 'lib' / 'include' / 'one.h', text)
    said = world.run(root, 'clean', hook=(str(script), '%s?%s' % ('|'.join(map(str, places)), '|'.join(bodies))))
    ends, values = said.text.splitlines()[::2], said.text.splitlines()[1::2]
    claim(ends == ['read 1', 'read 3'], '%s: %s' % (BESIDE, said.text[-1500:]))
    claim(values == [' '.join('+'.join(sorted(every)) for every in bodies.values())] * 2, '%s: %s, not %s' % (
        BODIES, said.text[-1500:], bodies))
    macros_beside(world, root)
    said = world.run(root, 'fetch')
    claim(said.status == 0 and 'the headers of zig are read' in said.text, '%s: %s' % (FETCHED, said.text[-1500:]))


def macros_beside(world, root):
    script, places = world.place / 'macros.py', [root / 'build' / 'own', root / 'build' / 'other']
    put_text(script, MACROS)
    for place in places:
        place.mkdir()
        put_text(place / 'zig.exe', 'a compiler')
    said = world.run(root, 'clean', hook=(str(script), '|'.join(map(str, (*places, LOCKED_PLACE)))))
    *rows, locked = [line.split() for line in said.text.splitlines()]
    claim(locked == ['new', 'new', 'alone'], '%s: %s' % (LOCKED, said.text[-1500:]))
    claim([(row[2], row[-1]) for row in rows] == [('kept', 'beside'), ('new', 'alone')], '%s: %s' % (
        BESIDE, said.text[-1500:]))
    claim([[*row[:2], *row[3:7]] for row in rows] == [['new', 'kept', 'new', 'new', 'kept', 'new']] * 2, '%s: %s' % (
        RENEWED, said.text[-1500:]))


def stopped(draw, world):
    root = world.folder('stopped', draw_project(draw.inner('stopped'), languages=('c',)))
    script, now = world.place / 'stopped.py', time.time()
    put_text(script, STOPPED)
    for way, name in (('macros', 'macros'), ('trees', 'trees'), ('trees', 'trees/' + draw.word())):
        build = root / 'build' / draw.word()
        build.mkdir(parents=True)
        put_text(build / 'zig.exe', 'a compiler')
        words = '%s|%s|%s|' % (way, build.as_posix(), name)
        said = world.run(root, 'clean', hook=(str(script), words + 'ends'))
        parts = list((build / name).glob('*.part'))
        claim(said.status == ENDS and len(parts) == 1, '%s: %s: the run ends with %d and leaves %s: %s' % (
            LEFT, name, said.status, parts, said.text[-1500:]))
        then, young = now - (2 + draw.below(9)) * 86400, build / name / ('%s.json.%016x.part' % (way, draw.number()))
        os.utime(parts[0], (then, then))
        put_text(young, 'it')
        said = world.run(root, 'clean', hook=(str(script), words))
        left = list((build / name).glob('*.part'))
        claim(said.status == 0 and left == [young], '%s: %s: %d, and there is %s: %s' % (
            LEFT, name, said.status, left, said.text[-1500:]))


def edited(draw, world):
    root = world.folder('edited', draw_project(draw.inner('edited'), languages=('c',)))
    script, tools = world.place / 'edits.py', world.tools.copied(world.place / 'tools')
    put_text(script, EDITS)
    said = tools.end(tools.begin(root, 'dropped_results', hook=(str(script),)))
    kept = [path.name for path in (root / 'build' / 'trees').glob('*.facts')]
    claim(said.status and 'the code of the tools changed' in said.text and not kept, '%s: %s, and it keeps %s: %s' % (
        EDITED, said.status, kept, said.text[-1500:]))


def marked(draw, world):
    tools, settings = world.tools.copied(world.place / 'marked'), (HERE / '.toolchain' / 'project.toml').read_bytes()
    levels = [Path(path).name for level in tomllib.loads(settings.decode())['check']['layers'] for path in level]
    home = tools.home / 'src' / 'code'
    known, wanted = tools.stand(MARKED_LAYERS, home).stdout.split(), [one for one in levels if one not in NO_MARK]
    claim(known == wanted, '%s: the mark has %s, and the setting %s' % (LAYERED, known, wanted))
    found, wrong = json.loads(tools.stand(MARKED, home).stdout), []
    claim(len(found) >= LEAST, '%s: only %s has a mark' % (MARKS, sorted(found)))
    for level in known:
        path = draw.pick(sorted((home / level).rglob('*.py'), key=Path.as_posix))
        put_text(path, path.read_text(encoding='utf-8') + '\n\nMORE_%s = 1\n' % draw.word().upper())
        now = json.loads(tools.stand(MARKED, home).stdout)
        wrong += ['%s: %s does not see the change of %s' % (MARKS, store, path.relative_to(home).as_posix())
                  for store in found if levels.index(store.split('/')[0]) >= levels.index(level)
                  and found[store] == now[store]]
        found = now
    claim(not wrong, *wrong)


def asks_only(draw, world):
    root = world.folder('asks', draw_project(draw.inner('asks'), languages=('c',)))
    script, record = world.place / 'heard.py', world.place / 'heard.txt'
    put_text(script, HEARD)
    said = world.run(root, 'dropped_results', hook=(str(script), str(record)))
    asked = [line.split('|') for line in record.read_text(encoding='utf-8').splitlines()]
    linked = [words for words in asked if '-c' not in words]
    claim(said.status == 0 and asked and not linked, '%s: %s, %d questions, and these link: %s: %s' % (
        ASKED, said.status, len(asked), linked, said.text[-1500:]))


def told_costs(world, name, project):
    root, script = world.folder(name, project), world.place / 'spent.py'
    put_text(script, SPENT)
    return world.run(root, 'dropped_results', hook=(str(script),)).text.splitlines()


def spends(draw, world):
    languages, words = READ.get(world.aimed, ('c', 'cxx', 'slang')), [draw.word(), draw.word()]
    project = draw_project(draw.inner('spends'), least=len(languages), languages=languages)
    headers = {'src/%s/%s_aside.h' % (project.name, word): ONLY_SHADERS % word.upper() for word in words}
    shader = '%s\nvoid aside(void)\n{\n}\n' % ''.join('#include "%s_aside.h"\n' % word for word in words)
    lines = told_costs(world, 'spends', project.changed(more=(
        *headers.items(), ('src/%s/aside.slang' % project.name, shader))))
    plans, starts = collections.Counter(one for one in lines if one.startswith('PLAN ')), lines.count('READERS start')
    claim(plans and max(plans.values()) <= 2 and starts == 1, '%s: %d starts, and %s: %s' % (
        SPARED, starts, plans, lines[-9:]))
    claim(lines.count('HEADERS taken') == 1, '%s: %d times for %s: %s' % (
        ASIDE, lines.count('HEADERS taken'), sorted(headers), lines[-9:]))


def shares(draw, world):
    for name in ['before'] * bool(world.aimed) + ['again']:
        asked = told_costs(world, name, draw_project(draw.inner(name), languages=('c',))).count('MACROS asked')
    claim(not asked, '%s: %d questions of the second project' % (SHARED, asked))


def holds(draw, world):
    if world.aimed in ('', SPARED, ASIDE):
        spends(draw, world)
    if world.aimed in ('', SHARED):
        shares(draw, world)
    if world.aimed in ('', ASKED):
        asks_only(draw, world)
    if world.aimed in ('', LEFT):
        stopped(draw.inner('stopped'), world)
    if world.aimed in ('', EDITED):
        edited(draw, world)
    if world.aimed in ('', MARKS, LAYERED):
        marked(draw.inner('marked'), world)
    if world.aimed in ('', BESIDE, BODIES, FETCHED, RENEWED, LOCKED):
        named_beside(draw, world)
    every, wrong, texts = [Ways(language, draw.word(), draw.word()) for language in draw.order(ENDINGS)], [], []
    checks = [check for check, claims in CLAIMED.items() if world.aimed in ('', *claims)]
    every = [ways for ways in every if CHECKS[ways.language] in checks][:1 if world.aimed else len(every)]
    folder = world.place / 'project' / 'build' / 'trees'
    steps = [*NEEDED.get(world.aimed, STEPS)] if checks else []
    for step in steps:
        if world.aimed in (CODE, ANSWER) and wrong:
            break
        every = [dataclasses.replace(ways, **STEPS[step]) for ways in every]
        project = project_of(every)
        root = world.folder('project', project)
        for path in folder.glob('*.json') if 'half' in step else ():
            put_data(path, path.read_bytes()[:path.stat().st_size // 2])
        days = (OLD + 1 + draw.below(9), 1 + draw.below(OLD - 2)) if step == steps[-1] else ()
        trees = [aged(folder, one) for one in days]
        wrong += [one for check in checks for one in said_wrong(world, root, check, every, step)]
        texts.append(repr(project))
        if trees and [path.is_file() for path in trees] != [False, True]:
            wrong.append('%s: %s' % (GONE, [path.is_file() for path in trees]))
    claim(not wrong, *wrong)
    return repr(texts)
