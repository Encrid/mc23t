# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""measured_groups: a run of some groups judges only the files that no other
group tests, and names what it leaves out. A run of a part judges the files of
that part.

Else a branch that a missing group reaches would be a fault, or a file would
stay unjudged and nobody would know.

CODE     Each file is a program with 2 functions and 1 condition. A case gives it
         1 number, which decides the side.
shared   2 groups test this file. The group narrow tests nothing else, so a run
         of narrow alone judges no file and must stop. With --unmeasured, that
         run passes.
chosen   Each project makes some runs: all groups, narrow alone, and drawn ones.
         A run with a planted fault makes only the one that shows it. All groups
         but narrow judge some files and leave the shared one.
expected The files that a run judges, the ones that it leaves, and the groups
         that it lacks.
parts    2 parts. The program of the first one also compiles a file of the second
         one. A run of the first part judges only its own file.
"""
import re

from projects.claims import claim
from projects.small_projects import SETTINGS, Project
from projects.toml_text import toml_text

CODE = '''#include <stdio.h>
#include <stdlib.h>

static int {name}_sign(int number)
{{
    if (number > {limit})
        return (1);
    return (0);
}}

int main([[maybe_unused]] int count, char **words)
{{
    return (printf("%d\\n", {name}_sign(atoi(words[1]))) < 0);
}}
'''
USED = '''int used(int number);
int used(int number)
{
    if (number)
        return (1);
    return (0);
}
'''
SIDES, SIDE = 4, re.compile(r'^(src/\S+?):\d+:\d+: no case makes this condition (true|false)$', re.M)
UNREACHED = 'a side that no chosen group reaches is reported, and no other'
MEASURED, LEFT = 'the run says how many files its groups measure', 'the run names the groups that it lacks'
NONE, PARTED = 'a run that judges no file stops with the groups that it needs', 'a run of 1 part judges only its files'
FREE, STATUS = 'a run with --unmeasured passes with no file', 'the run is red if a judged side is left'
CLAIMS = UNREACHED, MEASURED, LEFT, NONE, PARTED, FREE, STATUS
FAULTS = {
    'a file that other groups test too is judged': (
        'testing/affected_tests.py', 'return bool(testers) and not absent', 'return bool(testers)', UNREACHED),
    'nobody names the groups that a run lacks': (
        'instrumenting/unreached.py', "    if left:\n        print('branches: %d files", "    if False:\n        print("
        "'branches: %d files", LEFT),
    'a run that judges nothing is green': ('instrumenting/unreached.py', 'if left and not files:', 'if False:', NONE),
    'a run of a part judges each file': (
        'instrumenting/branch_places.py', "if named and not (top in", "if False and not (top in", PARTED)}


def program(draw, folder):
    name, limit = draw.word(), 1 + draw.below(90)
    return 'src/%s/%s.c' % (folder, name), CODE.format(name=name, limit=limit), limit


def case_of(path, value):
    return {'name': '%s %d' % (path, value), 'run': ['{out}/%s{exe}' % path.rpartition('/')[2][:-2], str(value)],
            'process': 'command', 'kind': 'whole', 'catches': 'a wrong side', 'claims': {'status': 0},
            'false': {'run': ['{python}', '-c', 'raise SystemExit(1)'], 'breaks': 'status'}}


def artifact_of(path):
    return {'name': path.rpartition('/')[2][:-2], 'kind': 'program', 'sources': [path]}


class Groups:
    def __init__(self, draw):
        folders = [draw.word() for _ in range(3)]
        made = [program(draw, folder) for folder in folders for _ in range(2)]
        self.texts, self.limits = {path: text for path, text, _ in made}, {path: limit for path, _, limit in made}
        files, self.shared = list(self.texts), made[0][0]
        self.narrow, self.wide = draw.word(), draw.word()
        self.files = {self.narrow: [self.shared], self.wide: list(dict.fromkeys([self.shared, *files[1:3]]))}
        self.files.update({draw.word(): draw.some(files[1:], 2) for _ in range(2)})
        self.files[draw.word()] = [path for path in files if not any(path in mine for mine in self.files.values())] \
            or [files[-1]]
        self.high = {(name, path): draw.happens() for name, mine in self.files.items() for path in mine}
        self.high[self.narrow, self.shared], self.high[self.wide, self.shared] = True, False

    def project(self, name):
        cases = {'tests/cases/%s.toml' % group: toml_text({'code': mine}) + '\n' + toml_text({'case': [
            case_of(path, self.limits[path] + self.high[group, path]) for path in mine]})
            for group, mine in self.files.items()}
        artifacts = toml_text({'artifact': [artifact_of(path) for path in self.texts]})
        return Project(name, (), (*self.texts.items(), *cases.items(), ('.toolchain/config/artifacts.toml', artifacts)))

    def testers(self, path):
        return {group for group, mine in self.files.items() if path in mine}

    def expected(self, chosen):
        judged = [path for path in self.texts if self.testers(path) and self.testers(path) <= chosen]
        left = [path for path in self.texts if self.testers(path) & chosen and not self.testers(path) <= chosen]
        lacks = {group for path in left for group in self.testers(path) - chosen}
        sides = {(path, side) for path in judged for side, high in (('true', True), ('false', False))
                 if not any(self.high[group, path] == high for group in self.testers(path))}
        return judged, left, lacks, sides


def groups_in(text, before):
    found = re.search(re.escape(before) + r'([\w ]+?)(?:, which|$)', text, re.M)
    return set(found.group(1).split()) if found else set()


def run_of(world, root, groups, chosen):
    judged, left, lacks, sides = groups.expected(chosen)
    said = world.run(root, 'test', '--branches', *(word for one in sorted(chosen) for word in ('--group', one)))
    text, where = said.text, 'the groups %s of %s: ' % (sorted(chosen), groups.files)
    tail = where + said.text[-1500:]
    if not judged:
        needed = groups_in(text, 'add the groups ')
        return [] if said.status and needed == lacks else ['%s: %s' % (NONE, tail)]
    line = 'branches: the groups %s measure %d files' % (' '.join(sorted(chosen)), len(judged))
    total = 'branches: %d branches, %d reached' % (SIDES * len(judged), SIDES * len(judged) - len(sides))
    told = groups_in(text, 'the run has not the groups ')
    count = 'branches: %d files of these groups are not measured' % len(left)
    checks = ((set(SIDE.findall(text)) == sides and total in said.lines(), UNREACHED), (line in said.lines(), MEASURED),
              (told == lacks and (count in text or not left), LEFT), (bool(said.status) == bool(sides), STATUS))
    return ['%s: %s' % (name, tail) for good, name in checks if not good]


def parts_judged(draw, world):
    parts, texts = (draw.word(), draw.word()), {}
    artifacts, settings = [], {}
    for part in parts:
        path, text, limit = program(draw, part)
        texts.update({path: text, 'tests/cases/%s/main.toml' % part: 'code = ["src/%s/*"]\n' % part + toml_text(
            {'case': [case_of(path, limit)]})})
        artifacts.append({**artifact_of(path), 'part': part})
        settings[part] = {'name': part, 'folder': part, 'uses': [parts[1]] * (part != parts[1]), 'third_party': []}
    used = 'src/%s/used.c' % parts[1]
    texts[used] = USED
    artifacts[0]['sources'].append(used)
    name = draw.word()
    texts['.toolchain/project.toml'] = SETTINGS.format(name=name, layers='"src"')
    texts['.toolchain/config/artifacts.toml'] = toml_text({'parts': settings, 'artifact': artifacts})
    root = world.folder('parts', Project(name, (), tuple(texts.items())))
    said = world.run(root, 'test', '--branches', '--part', parts[0])
    good = {path.split('/')[1] for path, _ in SIDE.findall(said.text)} == {parts[0]} and (
        'branches: measured parts %s' % parts[0] in said.lines() and 'branches: 4 branches, 3 reached' in said.lines())
    return [] if good else ['%s: %s of %s: %s' % (PARTED, parts[0], parts, said.text[-1500:])]


def holds(draw, world):
    groups, wrong = Groups(draw), []
    root = world.folder('groups', groups.project(draw.word()))
    every = set(groups.files)
    runs = [every, {groups.narrow}, {groups.wide}, every - {groups.narrow}, {groups.wide, groups.narrow}]
    if world.aimed in (NONE, UNREACHED, LEFT):
        runs = [{groups.narrow} if world.aimed == NONE else every - {groups.narrow}]
    for chosen in runs if world.aimed != PARTED else ():
        wrong += run_of(world, root, groups, chosen)
    if world.aimed in ('', FREE):
        said = world.run(root, 'test', '--branches', '--unmeasured', '--group', groups.narrow)
        wrong += [] if not said.status else ['%s: %s' % (FREE, said.text[-1500:])]
    if world.aimed in ('', PARTED):
        wrong += parts_judged(draw, world)
    claim(not wrong, *wrong)
    return repr((groups.files, groups.high))
