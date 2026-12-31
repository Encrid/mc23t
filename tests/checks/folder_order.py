# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""folder_order: the folders use each other only in the direction that the
project states, and no files use each other in a circle.

The rule draws the levels of a project, files of some languages in each folder,
and which file uses which. A project whose uses all go down must pass. One with
any uses must give each wrong use, and a circle for each group of files that
reach each other. Then the setting itself gets a fault, and the check must name
it: a level that permits each use would else be green.

USES     How a file of each language uses another one. The first line of a file
         of Python is its text of the module.
wrong    A use that goes up, or to another folder of the same level.
groups   The files that reach each other. The check gives 1 circle or more for
         each group, and each step of a circle is a real use.
neighbors
         2 folders of 1 level use each other in each language. So each seed has
         a wrong use and a circle for each of its languages, and C# is one.
pair     2 folders of the levels that stand in 1 folder, which is no level.
twin     2 headers of C with 1 name. Nobody knows which one is meant, so the use
         is a fault only if both are wrong. In the first pair, only 1 is wrong.
SETTINGS The faults of the setting, and the words that the check must say.
flat     A small project has 1 folder or none, and states no levels. 2 of its
         files use each other.
"""
from projects.claims import claim
from projects.small_projects import SETTINGS as STATED, Project
from projects.toml_text import toml_text

UP, SAME, CIRCLE = 'a use against the levels', 'a use inside 1 level', 'a circle of files is not named'
NONE, ALSO = 'no use inside 1 level is named', 'the check names what is good'
SETTING = 'the fault "%s" of the setting is not named'
LANGUAGES, TWO = ('c', 'cxx', 'csharp', 'python', 'slang'), 'a use of a name with 2 files is not named'
FALSE, STATUS = 'the check gives a circle that is none', 'the check is red if it names a use or a circle'
FLAT = 'a circle in a project with no levels is not named'
WAYS = 'one', 'inner', 'lost', 'empty', 'none'
CLAIMS = (*('%s of %s is not named' % (one, language) for one in (UP, SAME) for language in LANGUAGES),
          CIRCLE, NONE, ALSO, TWO, FALSE, STATUS, FLAT, *(SETTING % way for way in WAYS))
FAULTS = {
    'only the first circle is shown': (
        'checks/project/layers.py', '        graph[circle[1]].discard(circle[0])', '        return found', CIRCLE),
    'a project with no levels can have circles': (
        'checks/project/layers.py', 'return found + circles_of(uses)',
        'return found + circles_of(uses if levels else {})',
        FLAT),
    'a folder can use another one of its level': (
        'checks/project/layers.py', ' or theirs[0] == mine[0] and theirs[1] != mine[1])', ')', NONE),
    'a use of C# is not read': (
        'building/csharp/file_uses.py', "if use['other'] in known and use['path'] in found:", 'if False:',
        SAME + ' of csharp is not named'),
    'a name with 2 files is wrong if 1 of them is': (
        'checks/project/layers.py', 'levels and all(refused(levels', 'levels and any(refused(levels', ALSO),
    'src can be 1 level': (
        'checks/project/layers.py', "if 'src' in names else []", 'if False else []', SETTING % 'one'),
    'a project with no levels is green': (
        'checks/project/layers.py', 'if len(folders) > 1 else []', 'if False else []',
        SETTING % 'none')}
USES = {
    'c': ('{name}.h', '#include "{name}.h"', '', ''),
    'cxx': ('{name}.hpp', '#include "{name}.hpp"', '', ''),
    'python': ('{name}.py', 'import {name}', '"""{name} is a part."""\n', ''),
    'slang': ('{name}.slang', 'import {name};', 'module {name};\n', ''),
    'csharp': ('{title}.cs', '\t\tnumber += {title}.Get( number );',
               'public static class {title}\n{{\n\tpublic static int Get( int number )\n\t{{\n',
               '\t\treturn number;\n\t}}\n}}\n')}
SETTINGS = {
    'one': 'src is no layer', 'inner': 'is in the layer', 'lost': 'no layer of [check] layers holds this file',
    'empty': 'holds no file of the code', 'none': 'no setting gives their levels'}


def words_of(name):
    return {'name': name, 'title': ''.join(part.title() for part in name.split('_'))}


def text_of(language, name, others):
    _, use, start, end = USES[language]
    lines = ''.join(use.format(**words_of(other)) + '\n' for other in others)
    return start.format(**words_of(name)) + lines + end.format(**words_of(name))


class Folders:
    def __init__(self, draw, needed=()):
        top = draw.word()
        self.pair = ['src/%s/%s' % (top, draw.word()) for _ in range(2)]
        names = draw.order(self.pair + ['src/' + draw.word() for _ in range(2 + draw.below(3))])
        self.levels, self.files = [[]], {}
        for at, name in enumerate(names):
            if at == len(names) - 2 or at not in (0, 1, len(names) - 1) and draw.below(3):
                self.levels.append([])
            self.levels[-1].append(name)
        languages = sorted({*draw.some(tuple(USES), 2), *needed})
        for folder in names:
            for language in languages:
                for _ in range(1 + draw.below(2)):
                    name = draw.word()
                    path = '%s/%s' % (folder, USES[language][0].format(**words_of(name)))
                    self.files[path] = language, folder, name
        self.level = {name: at for at, level in enumerate(self.levels) for name in level}

    def wrong(self, path, other):
        mine, theirs = self.files[path][1], self.files[other][1]
        return self.level[theirs] >= self.level[mine] and mine != theirs

    def level_of(self, path):
        return self.level[self.files[path][1]]

    def drawn(self, draw, down):
        order, uses = list(self.files), {path: [] for path in self.files}
        for at, path in enumerate(order):
            same = [other for number, other in enumerate(order) if self.files[other][0] == self.files[path][0]
                    and (number < at and not self.wrong(path, other) if down else other != path)]
            uses[path] = draw.some(same)[:2]
        return uses

    def texts(self, uses, twins=None):
        texts = {path: text_of(self.files[path][0], self.files[path][2], [self.files[one][2] for one in others])
                 for path, others in uses.items()}
        return {**texts, **(twins or {})}


def groups(uses):
    reach = {path: set(others) for path, others in uses.items()}
    for middle in reach:
        for path in reach:
            if middle in reach[path]:
                reach[path] |= reach[middle]
    return {frozenset(other for other in reach[path] if path in reach[other]) for path in reach if path in reach[path]}


def stated(levels):
    head, _, tail = STATED.format(name='levels', layers='').partition('[check]\nlayers = [[]]\n')
    return [('.toolchain/project.toml', head + tail + toml_text({'check': {'layers': levels}} if levels else {}))]


def project_of(draw, folders, texts, levels):
    sharp = [path for path in texts if path.endswith('.cs')]
    artifacts = [{'name': 'parts', 'kind': 'library', 'sources': sharp}] if sharp else []
    return Project(draw.word(), (), (*texts.items(), *stated(levels), (
        '.toolchain/config/artifacts.toml', toml_text({'artifact': artifacts}))))


def twins_of(name, folders, first, second, third):
    texts = {'%s/%s.h' % (one, name): '\n' for one in (first, second)}
    texts['%s/%s_user.h' % (third, name)] = '#include "%s.h"\n' % name
    both = all(folders.level[one] >= folders.level[third] for one in (first, second))
    return texts, {('%s/%s_user.h' % (third, name), '%s/%s.h' % (one, name)) for one in (first, second)}, both


def neighbors(folders, uses):
    one, other = folders.levels[0][:2]
    for language in sorted({row[0] for row in folders.files.values()}):
        first, second = (next(path for path, row in folders.files.items() if row[:2] == (language, folder))
                         for folder in (one, other))
        uses[first], uses[second] = (list(dict.fromkeys([user, *uses[path]]))
                                     for path, user in ((first, second), (second, first)))


def judged(folders, uses, twins, said):
    lines = [line for line in said.lines() if ': uses ' in line and 'which is not in a layer below' in line]
    told = {(line.split(': uses ')[0].strip(), line.split(': uses ')[1].split(',')[0]) for line in lines}
    wanted = {(path, other) for path, others in uses.items() for other in others if folders.wrong(path, other)}
    rows = ['%s of %s is not named: %s uses %s' % (
        SAME if folders.level_of(path) == folders.level_of(other) else UP,
        folders.files[path][0], path, other) for path, other in sorted(wanted - told)]
    inside = {(path, other) for path, other in wanted if folders.level_of(path) == folders.level_of(other)}
    rows += ['%s: %s' % (NONE, sorted(inside))] if not inside & told else []
    claim(not rows, *rows)
    claim(told - wanted <= {one for _, pair, both in twins if both for one in pair}, '%s: %s' % (
        ALSO, sorted(told - wanted)))
    for _, pair, both in twins:
        claim(not both or told & pair, '%s: %s' % (TWO, sorted(pair)))
    start = 'the files use each other in a circle: '
    circles = [line.split(start)[1].split() for line in said.lines() if start in line]
    for circle in circles:
        steps = list(zip(circle, circle[1:]))
        claim(all(two in uses[one] for one, two in steps) or all(one in uses[two] for one, two in steps),
              '%s: %s' % (FALSE, circle))
    for group in groups(uses):
        claim(any(group.issuperset(circle) for circle in circles), '%s: %s' % (CIRCLE, sorted(group)))
    claim(bool(said.status) == bool(told or circles), '%s: status %d' % (STATUS, said.status))


def broken_setting(draw, folders, way):
    levels = [list(level) for level in folders.levels]
    level = draw.pick(levels)
    if way == 'inner':
        level.append(draw.pick(level) + '/inner')
    elif way == 'lost':
        del level[-1]
    elif way == 'empty':
        level.append('src/nobody')
    levels = [one for one in levels if one]
    return {'one': [['src']], 'none': []}.get(way, levels)


def holds(draw, world):
    folders = Folders(draw, ('csharp', draw.pick(('c', 'cxx', 'python', 'slang'))))
    first, *_, third, second = [name for level in folders.levels for name in level]
    twins = [twins_of('twin', folders, first, second, third), twins_of('pair', folders, *draw.order(folders.level)[:3])]
    down, any_uses = folders.drawn(draw, True), folders.drawn(draw, False)
    neighbors(folders, any_uses)
    root = world.folder('project', project_of(draw, folders, folders.texts(down), folders.levels))
    world.need_good(root, 'layers')
    world.put('project', project_of(draw, folders, folders.texts(
        any_uses, twins[0][0] | twins[1][0]), folders.levels))
    judged(folders, any_uses, twins, world.checked(root, 'layers'))
    for way in SETTINGS:
        levels = broken_setting(draw, folders, way)
        world.put('project', project_of(draw, folders, folders.texts(down), levels))
        said = world.run(root, 'layers')
        claim(said.status and SETTINGS[way] in said.text, '%s: %s: %d %s' % (
            SETTING % way, levels, said.status, said.text[-2000:]))
    flat(draw, world)
    return repr((folders.levels, down, any_uses, twins))


def flat(draw, world):
    language, folder = draw.pick(tuple(USES)), draw.pick(('src', 'src/' + draw.word()))
    names = draw.word(), draw.word()
    texts = {'%s/%s' % (folder, USES[language][0].format(**words_of(one))): text_of(language, one, [other])
             for one, other in (names, names[::-1])}
    said = world.checked(world.folder('flat', project_of(draw, None, texts, [])), 'layers')
    claim(said.status and all(path in said.text.partition('in a circle: ')[2] for path in texts), '%s: %s: %s' % (
        FLAT, sorted(texts), said.text[-2000:]))
