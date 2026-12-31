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
OLD      A tree that no run read for more days than this goes. A younger one
         stays.
EDITS    A person changes the code of the tools while they run. The processes that
         read the trees start later, so they have the new code.
HEARD    Writes each question that a check asks zig. In a new cache, a question that
         links builds the C library too, and its lines cut the answer.
NAMES    The names and the macros in the headers of a compiler stay in files beside
         them. A compiler that a person installed gets no file.
bodies   The macros of 1 header: 2 bodies of 1 name, a body of 2 lines, and a name
         that begins with the first one.
"""
import dataclasses
import os
import re
import time

from projects.claims import claim
from projects.put_files import put_data, put_text
from projects.small_projects import Project, draw_project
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
CLAIMS = CODE, KEPT, GONE, ANSWER, STAYS, BESIDE, EDITED, ASKED, BODIES, FETCHED
FAULTS = {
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
    said = world.run(root, 'fetch')
    claim(said.status == 0 and 'the headers of zig are read' in said.text, '%s: %s' % (FETCHED, said.text[-1500:]))


def edited(draw, world):
    root = world.folder('edited', draw_project(draw.inner('edited'), languages=('c',)))
    script, tools = world.place / 'edits.py', world.tools.copied(world.place / 'tools')
    put_text(script, EDITS)
    said = tools.end(tools.begin(root, 'dropped_results', hook=(str(script),)))
    kept = [path.name for path in (root / 'build' / 'trees').glob('*.facts')]
    claim(said.status and 'the code of the tools changed' in said.text and not kept, '%s: %s, and it keeps %s: %s' % (
        EDITED, said.status, kept, said.text[-1500:]))


def asks_only(draw, world):
    root = world.folder('asks', draw_project(draw.inner('asks'), languages=('c',)))
    script, record = world.place / 'heard.py', world.place / 'heard.txt'
    put_text(script, HEARD)
    said = world.run(root, 'dropped_results', hook=(str(script), str(record)))
    asked = [line.split('|') for line in record.read_text(encoding='utf-8').splitlines()]
    linked = [words for words in asked if '-c' not in words]
    claim(said.status == 0 and asked and not linked, '%s: %s, %d questions, and these link: %s: %s' % (
        ASKED, said.status, len(asked), linked, said.text[-1500:]))


def holds(draw, world):
    if world.aimed in ('', ASKED):
        asks_only(draw, world)
    if world.aimed in ('', EDITED):
        edited(draw, world)
    if world.aimed in ('', BESIDE, BODIES, FETCHED):
        named_beside(draw, world)
    every, wrong, texts = [Ways(language, draw.word(), draw.word()) for language in draw.order(ENDINGS)], [], []
    checks = [check for check, claims in CLAIMED.items() if world.aimed in ('', *claims)]
    every = [ways for ways in every if CHECKS[ways.language] in checks]
    folder = world.place / 'project' / 'build' / 'trees'
    for step, change in STEPS.items():
        every = [dataclasses.replace(ways, **change) for ways in every]
        if world.aimed in (CODE, ANSWER) and wrong \
                or world.aimed in (KEPT, GONE, STAYS) and step not in ('the first run', 'same'):
            continue
        project = project_of(every)
        root = world.folder('project', project)
        for path in folder.glob('*.json') if 'half' in step else ():
            put_data(path, path.read_bytes()[:path.stat().st_size // 2])
        trees = [aged(folder, OLD + 1 + draw.below(9)), aged(folder, 1 + draw.below(OLD - 2))] if step == 'same' else []
        wrong += [one for check in checks for one in said_wrong(world, root, check, every, step)]
        texts.append(repr(project))
        if trees and [path.is_file() for path in trees] != [False, True]:
            wrong.append('%s: %s' % (GONE, [path.is_file() for path in trees]))
    claim(not wrong, *wrong)
    return repr(texts)
