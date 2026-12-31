# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""no_second_work: no command does a work again. After no change, a command
changes no file. After a change, only what reads the changed file is new. A run
of 1 case builds only what the case needs.

The rule reads the times and the sizes of all files of a project, with its folder
build, before and after each command. A file that a command writes again has a new
time, also when its bytes stay.

LIBRARY   Each project has 1 source of others with a top folder and 1 without, in
          an archive of its own. So fetch meets both. check reads no archive in
          tests.
STORES    fetch keeps these archives in a store of the rule.
COMMANDS  The commands that a person gives again and again.
RECORDS   Files that say when something ran, also those of zig. Each run can
          write them.
USED      A kept answer gets the time of its last use, so an old one can go. Only
          a new name or a new size shows work there.
ahead     `test --build` builds each tree that a run needs, also the one whose
          calls fail. The runs after it then make no program. What a step said
          in its last run is in a file .said, and it goes when the step has no work.
"""
import dataclasses
import hashlib
import io
import re
import zipfile

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.rule import GOOD
from projects.small_projects import Project, draw_project, only_tested
from projects.toml_text import toml_text

SECOND, OWN = 'a second run writes nothing', 'a change makes only its own output'
NEEDED, AHEAD = 'a case builds only what it needs', 'a run after test --build builds nothing'
CLAIMS = SECOND, OWN, NEEDED, GOOD, AHEAD
FAULTS = {
    'a file is written again with the same text': (
        'core/files.py', '    if has_text(path, text):\n        return\n', '', SECOND),
    'a change of 1 program makes each one': (
        'building/build_graph.py', '    if always_of(artifact, kind):', '    if True:', OWN),
    'a run of 1 case builds each program': (
        'testing/test.py', 'needed_only(config, values, cases_of(config, values, args), True)', 'config', NEEDED),
    'test --build leaves out the tree of the cases that fail': (
        'testing/test.py', "    if failing_of(args, config, values, chosen_groups(config, groups, args) if groups else groups, True):",
        '    if False:', AHEAD),
    'a source with no top has no stamp': (
        'fetching/fetch.py', "([expand(source['top'], values)] if 'top' in source else [])",
        "[expand(source['top'], values)]", GOOD)}
MEMORY = '''#include <stdlib.h>

int main(void)
{
    void *some = malloc(9);
    const int end = some == NULL ? 3 : 0;

    free(some);
    return (end);
}
'''
LIBRARY, STORE = 'tests/%s.zip', 'own_archives'
STORES = {STORE: ('archives',)}
COMMANDS = ('fetch', 'build', 'check')
RECORDS = re.compile(r'.*\.lock|build/tmp/.*|(.*/)?times(_broken)?\.json|'
                     r'build/zig-cache/(h/timestamp|.*/dependencies\.zig)')
USED = 'build/trees/'


def state(root):
    found = {path.relative_to(root).as_posix(): path.stat() for path in sorted(root.rglob('*')) if path.is_file()}
    return {name: (0 if name.startswith(USED) else one.st_mtime_ns, one.st_size) for name, one in found.items()}


def written(root, before):
    return [name for name, seen in state(root).items() if before.get(name) != seen and not RECORDS.fullmatch(name)]


def is_output(name):
    return re.fullmatch(r'build/[^/]+-[^/]+/(scratch/)?[^/]+', name) and not name.endswith('.json')


def library(name, top):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        for path in ('license', 'code.txt'):
            archive.writestr(zipfile.ZipInfo(top + path), '%s of %s\n' % (path, name))
    source = {'name': name, 'url': LIBRARY % name, 'sha256': hashlib.sha256(data.getvalue()).hexdigest(),
              'into': '{build}/third_party/%s' % name, 'license': '{%s}/license' % name}
    return {**source, 'top': top.rstrip('/')} if top else source, (LIBRARY % name, data.getvalue())


def reader(draw, sources):
    return {'name': draw.word(), 'run': ['{python}', '-c', 'import sys; print(*map(len, sys.argv[1:]))',
                                         *('{%s}/code.txt' % one['name'] for one in sources)],
            'process': 'status', 'kind': 'whole', 'catches': 'a source that no case names', 'claims': {'status': 0},
            'false': {'run': ['{python}', '-c', 'exit(1)'], 'breaks': 'status'}}


def with_libraries(draw, project):
    sources, archives = zip(*[library(draw.word(), top) for top in draw.order(('', draw.word() + '/'))])
    return project.changed(more=(
        ('.toolchain/config/sources.toml', toml_text({'source': list(sources)})),
        ('tests/cases/library.toml', toml_text({'case': [reader(draw, sources)]})), *archives))


def again(draw, world, root):
    for word in COMMANDS:
        world.good(root, word)
    if world.aimed == OWN:
        return
    for word in draw.order(COMMANDS):
        before = state(root)
        world.good(root, word)
        new = written(root, before)
        claim(not new, '%s: not %s: %s' % (SECOND, word, new[:20]))


def changed(world, root, project, one):
    before = state(root)
    world.folder('project', dataclasses.replace(project, programs=tuple(
        dataclasses.replace(each, number=each.number + 1) if each == one else each for each in project.programs)))
    world.good(root, 'build')
    made = [name for name in written(root, before) if is_output(name)]
    claim(made and all(one.name in name for name in made), '%s: %s makes %s' % (OWN, one.name, made))


def needed(world, project, built, one):
    alone = world.folder('alone', only_tested(project, [each.name for each in built]))
    world.good(alone, 'fetch')
    world.good(alone, 'test', '-k', one.name)
    made = [name for name in state(alone) if is_output(name)]
    others = [name for name in made if any(each.name in name for each in built if each != one)]
    claim(made and not others, '%s: %s builds %s' % (NEEDED, one.name, others))
    return made


def ahead(draw, world):
    name = draw.word()
    path = 'src/%s/%s.c' % (name, name)
    run = {'run': ['{out}/%s{exe}' % name], 'process': 'status', 'kind': 'whole', 'catches': 'a tree that is not built'}
    cases = [{**run, 'name': draw.word(), 'claims': {'status': 0}, 'false': {'run': ['{python}', '-c', 'exit(1)'],
                                                                           'breaks': 'status'}},
             {**run, 'name': draw.word(), 'claims': {'status': 3}, 'fail': [{'at': path + ':main:malloc'}],
              'false': {'fail': [], 'breaks': 'status'}}]
    root = world.folder('ahead', Project(draw.word(), (), (
        (path, MEMORY), ('tests/cases/ahead.toml', toml_text({'case': cases})),
        ('.toolchain/config/artifacts.toml', toml_text({'artifact': [
            {'name': name, 'kind': 'program', 'sources': [path]}]})))))

    def programs():
        return {one: seen for one, seen in state(root).items() if one.startswith('build/') and '/cases/' not in one
                and re.fullmatch(name + r'(\.\w+)?', one.rpartition('/')[2]) and '/zig-cache/' not in one and not one.endswith('.said')}
    world.good(root, 'test', '--build', '--branches', '--leaks')
    before = programs()
    for words in draw.order(((), ('--branches', '--leaks', '--unmeasured'))):
        world.good(root, 'test', *words)
        after = programs()
        new = sorted(one for one in {*before, *after} if before.get(one) != after.get(one))
        claim(len(before) > 2 and not new, '%s: not test %s: %s, and %d files were there' % (
            AHEAD, ' '.join(words), new, len(before)))


def holds(draw, world):
    if world.aimed in ('', AHEAD):
        ahead(draw, world)
    if world.aimed == AHEAD:
        return ''
    world.tools = world.tools.with_store(STORE)
    project = with_libraries(draw, draw_project(draw, least=2))
    built = [one for one in project.programs if LANGUAGES[one.language].built]
    one = draw.pick(built)
    if world.aimed != NEEDED:
        root = world.folder('project', project)
        again(draw, world, root)
        if world.aimed != SECOND:
            changed(world, root, project, one)
    return repr((one.name, needed(world, project, built, one) if world.aimed in ('', NEEDED) else []))
