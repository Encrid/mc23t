# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""kept_trees: a kept syntax tree gives the answer of the code as it is now.

A tree is large, so a run keeps it for the next one. If a tree outlives its code,
each check that reads it is wrong and says nothing. The rule changes a
project some times, and asks 1 check after each change. Each change moves the
answer, so an old tree always shows.

Ways     What a source can read, for C and for C++. far and near are 2 folders
         with a header of 1 name. chosen is the header that a macro names, and
         loud says if the build defines the word that a source asks for.
SOURCE   A source that drops a result if its condition holds. main asks the
         header pick, other the header chosen, and loud asks for the word. The
         check names the line.
STEPS    The changes, in the order of the run. 1 step changes 1 thing of each
         source. In half files, each kept file is cut. The last step changes
         nothing.
KEPT     A run with no change makes no tree again, but 1. The header that other
         includes has its name in a third file, so nobody knows it before the
         compile.
OLD      A tree that no run read for more days than this goes. A younger one
         stays.
"""
import dataclasses
import os
import re
import time

from projects.claims import claim
from projects.small_projects import Project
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
SAID = 8
ENDINGS = {'c': ('c', 'h'), 'cxx': ('cpp', 'hpp')}
OLD = 14
CODE, KEPT, GONE = 'the answer is the one of the code', 'a tree stays while its code does', 'only an old tree goes'
CLAIMS = CODE, KEPT, GONE
FAULTS = {
    'a header is no part of the key': (
        'syntax/c/syntax_tree.py', "included_files.digest(path, memo))", "b'')", CODE),
    'a macro of the build is no part of the key': (
        'syntax/c/syntax_tree.py', 'included_files.macro_used(flag, files, memo) \\\n', 'False \\\n', CODE),
    'the key of a source is new in each run': (
        'syntax/c/syntax_tree.py', "    whole.update(b'\\2' + ", "    whole.update(os.urandom(8) + ", KEPT),
    'each tree that this run does not read goes': (
        'syntax/c/syntax_tree.py', 'and path.stat().st_mtime < old', '', GONE),
    'a tree stays for all time': ('syntax/c/syntax_tree.py', 'UNREAD_DAYS * 86400', 'UNREAD_DAYS * 86400000', GONE)}
FOUND = re.compile(r'^(src/\S+?):(\d+): F7 ', re.M)
COUNT = re.compile(r'^the trees: \d+ jobs need \d+ trees, (\d+) of them kept', re.M)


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


def project_of(every):
    texts, artifacts = {}, []
    for ways in every:
        ending, header = ENDINGS[ways.language]
        top, mine = 'src/%s/' % ways.name, {'base/base': BASE, 'far/pick': HEADER % ('PICK', ways.far)}
        mine.update({'near/pick': HEADER % ('PICK', ways.near)} if ways.near is not None else {})
        mine.update({'base/' + name: HEADER % ('CHOSEN', name == 'two') for name in ('one', 'two')})
        mine['base/names'] = '#pragma once\n\n#define NAMED "%s.%s"\n' % ('two' if ways.chosen else 'one', header)
        texts.update({'%s%s.%s' % (top, path, header): text for path, text in mine.items()})
        for name, read, says in sources_of(header):
            texts['%s%s.%s' % (top, name, ending)] = SOURCE % (header, read, *['%s_%s' % (name, ways.word)] * 2, says)
        order = ('near', 'far') if ways.near_first else ('far', 'near')
        artifacts.append({'name': ways.name, 'kind': 'archive', 'defines': ['LOUD=1'] * ways.loud,
                          'sources': ['%s%s.%s' % (top, name, ending) for name, _, _ in sources_of(header)],
                          'include': [top + 'base', *(top + one for one in order)]})
    texts['.toolchain/config/artifacts.toml'] = toml_text({'artifact': artifacts})
    return Project(every[0].name, (), tuple(texts.items()))


def dropped(ways):
    picked = ways.near if ways.near is not None and ways.near_first else ways.far
    rows = ('main', SAID, picked), ('loud', SAID, ways.loud), ('other', SAID + 1, ways.chosen)
    return {('src/%s/%s.%s' % (ways.name, name, ENDINGS[ways.language][0]), str(line))
            for name, line, drops in rows if drops}


def aged(folder, days):
    path = folder / ('%064x.json' % days)
    path.write_text('{}', encoding='utf-8')
    then = time.time() - days * 86400
    os.utime(path, (then, then))
    return path


def holds(draw, world):
    every, wrong, answers = [Ways(language, draw.word(), draw.word()) for language in draw.order(ENDINGS)], [], []
    folder = world.place / 'project' / 'build' / 'trees'
    for step, change in STEPS.items():
        if world.aimed == CODE and wrong or world.aimed in (KEPT, GONE) and step not in ('the first run', 'same'):
            continue
        every = [dataclasses.replace(ways, **change) for ways in every]
        root = world.folder('project', project_of(every))
        for path in folder.glob('*.json') if 'half' in step else ():
            path.write_bytes(path.read_bytes()[:path.stat().st_size // 2])
        trees = [aged(folder, OLD + 1 + draw.below(9)), aged(folder, 1 + draw.below(OLD - 2))] if step == 'same' else []
        said = world.checked(root, 'dropped_results')
        found, wanted = set(FOUND.findall(said.text)), set().union(*map(dropped, every))
        answers.append((step, sorted(found)))
        if found != wanted or said.status != bool(wanted):
            wrong.append('%s: %s: %s, and not %s: %s' % (CODE, step, sorted(found), sorted(wanted), said.text[-1500:]))
    if world.aimed != CODE:
        kept = [int(count) for count in COUNT.findall(said.text)]
        if len(kept) < len(every) or 0 in kept:
            wrong.append('%s: %s' % (KEPT, said.text[-1500:]))
        if [path.is_file() for path in trees] != [False, True]:
            wrong.append('%s: %s' % (GONE, [path.is_file() for path in trees]))
    claim(not wrong, *wrong)
    return repr(answers)
