# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import checks
import objects
import rules

TOOL = '.toolchain/tools/scope.py'
CUTS = {'each-part': (TOOL, "return built and part_of_path(settings, root, path) == group['part']", 'return built'),
        'short-folder': ('.toolchain/tools/shared.py', 'return max(found)[1] if found else None', 'return min(found)[1] if found else None'),
        'no-config': (TOOL, '    if path.startswith(CONFIG):\n        return stated(root, path)\n', ''),
        'first-part': (TOOL, 'return next(iter(found)) if len(found) == 1 else None', 'return next(iter(found), None)'),
        'case-as-code': (TOOL, "    if path in [other['file'] for other in found]:\n        return path == group['file']\n", ''),
        'whole-code': (TOOL, "    if group['whole']:\n        return False\n", ''),
        'no-code': (TOOL, "if group['code'] is not None:", 'if False:'),
        'no-toolchain': (TOOL, 'if not mine and (path.startswith(BUILT) or path in FILES):', 'if False:'),
        'only-folders': (TOOL, '(path.startswith(BUILT) or path in FILES)', 'path.startswith(BUILT)'),
        'no-toolchain-file': (TOOL, "FILES = ('.toolchain/toolchain.toml', ", 'FILES = ('),
        'no-runtime': (TOOL, "'.toolchain/tools/', '.toolchain/runtime/')", "'.toolchain/tools/')"),
        'no-include': (TOOL, "TOPS = ('src/', 'include/', ", "TOPS = ('src/', "),
        'no-prose': (TOOL, "'prose', 'style')", "'style')"),
        'no-style': (TOOL, "'prose', 'style')", "'prose')"),
        'no-whole': (TOOL, ' or [group[\'name\'] for group in found]\n', '\n'),
        'no-release': (TOOL, "release = into == settings['branches']['release']", 'release = False'),
        'no-beside': (TOOL, 'return sorted(picked | more), ', 'return sorted(picked), '),
        'beside-dev': (TOOL, 'code = files(root, MEASURED) if release else []', 'code = files(root, MEASURED)'),
        'beside-whole': (TOOL, 'beside(settings, root, found, touched, ', 'beside(settings, root, found, picked, '),
        'beside-code': (TOOL, 'if path not in code:', 'if True:'),
        'beside-each': (TOOL, 'if names & set(testers) or ', 'if True or '),
        'beside-source': (TOOL, "MEASURED = ['src/**/*', 'include/**/*']", "MEASURED = ['src/**/*']"),
        'no-old': (TOOL, ' or any(tests(settings, root, found, group, path) for group in old)', ''),
        'old-there': (TOOL, "if path.endswith('.toml') and", "if (root / path).is_file() and"),
        'old-gone': (TOOL, "if path.endswith('.toml') and", "if not (root / path).is_file() and"),
        'no-unmeasured': (TOOL, 'release and not rest', 'False'),
        'each-unmeasured': (TOOL, 'release and not rest', 'release'),
        'toolchain-document': (TOOL, "return path.endswith('.md') and", "return path.endswith(('.md', '.py', '.c', '.zig')) and"),
        'settings-part': (TOOL, 'any(not path.startswith(CODE) and not is_document(path) for path in rest)', 'False'),
        'no-floor': (TOOL, 'or rest and not more and not set(rest) & set(code)', ''),
        'untested': (TOOL, 'if not mine and path.startswith(CODE) and not deleted(root, path, into):', 'if False:'),
        'no-deleted': (TOOL, ' and not deleted(root, path, into):', ':'),
        'each-project': (TOOL, 'if path == PROJECT and checked_only(root, into):', 'if False:'),
        'any-table': (TOOL, 'return kept[0] == kept[1]', 'return True'),
        'each-call': (TOOL, 'if names is not None:', 'if False:'),
        'any-call': (TOOL, 'if tables[0] != tables[1] or not all(', 'if not all('),
        'part-of-name': (TOOL, "'-w', '-F'", "'-F'"),
        'empty-group': (TOOL, "if table.get('case'):", 'if True:'),
        'slashes': (TOOL, "line.strip().replace('\\\\', '/')", 'line.strip()'),
        'no-order': (TOOL, 'return sorted(picked | more)', 'return sorted(picked | more, reverse=True)')}
HEAD = '[project]\ntargets = ["x86_64-linux-gnu"]\n'
FOLDERS = {'a': 'a', 'deep': 'a/deep', 'b': 'b', 'c': 'c/d', 'x': 'x', 'y': 'y'}
CASE = '[[case]]\nname = "a case"\n'
CODES = {'src/a/*': lambda path: path.startswith('src/a/'), 'tools/*.c': lambda path: path.startswith('tools/') and path.endswith('.c'),
         '*/y.c': lambda path: path.endswith('/y.c'), '.toolchain/config/fail.toml': lambda path: path == '.toolchain/config/fail.toml'}
CODE = ('src/', 'include/', 'tests/', 'tools/')
CONFIG, FAIL, PROJECT = '.toolchain/config/', '.toolchain/config/fail.toml', '.toolchain/project.toml'
TOOLCHAIN = ('.toolchain/tools/build.py', '.toolchain/runtime/start.c', '.toolchain/toolchain.toml', '.toolchain/graph.zig',
             'project.py')
# The changes of the project file: the first 4 are tables of the checks.
TABLES = {'check': '[check]\nwithout = ["cla"]\n', 'test': '[test]\ntimeout = 7\n',
          **{one: '[[%s.exception]]\nrule = "F1"\npath = "a"\nwhy = "b"\n' % one for one in ('repeats', 'prose', 'style')}}
# Each of these is the only changed path of 1 project.
ALONE = (*TOOLCHAIN, 'include/a/x.c', 'tests/b/x.c', 'src/a/deep/x.c', 'tools/gen.c', CONFIG + 'two.toml', *TABLES)
COUNT = 24 + len(ALONE)
OTHER = ('readme.md', 'docs/src/a/x.c.md', '.github/workflows/ci.yml', '.toolchain/docs/build.py.md', '.toolchain/tests/cases/a.toml')
# In these projects, the changed call has no caller but a longer name, or it has callers only.
NAMES = {0: ('close_stores', 'my_free_store'), 9: ('close_stores',), 18: ('free_store',)}


class Plan:
    # A project with its parts and groups. It knows which group tests which path.
    def __init__(self, draw, reached, alone):
        # With alone, each part has 2 plain groups, and 1 group is of the whole, so each path names other groups.
        self.draw, self.reached, self.files, self.groups, self.states, self.alone = draw, reached, {}, [], {}, alone
        self.parts = [part for part in ('a', 'deep', 'b', 'c') if alone or next(draw) % 3] if alone or next(draw) % 4 else []
        reached += [] if self.parts else ['a project with no part']
        own = ''
        for part in self.parts:
            table = '[parts.%s]\nname = "%s"\nfolder = "%s"\n' % (part, part.title(), FOLDERS[part])
            if next(draw) % 2:
                self.files[CONFIG + part + '.toml'], self.states[CONFIG + part + '.toml'] = table, part
            else:
                own += '\n' + table
        self.two(own)
        self.files[CONFIG + 'plain.toml'] = '[check]\ntags = ["dot"]\n'
        # Each pattern of a group names a file.
        self.files.update({'src/a/z.c': 'int x;\n', 'tools/gen.c': 'int x;\n'})

    def two(self, own):
        # A file that states 2 parts belongs to neither.
        if self.alone or next(self.draw) % 3 == 0:
            self.files[CONFIG + 'two.toml'] = ''.join('[parts.%s]\nname = "%s"\nfolder = "%s"\n' % (one, one, one) for one in 'xy')
            self.parts += ['x', 'y']
        self.files[PROJECT] = HEAD + own

    def grouped(self, kinds, none):
        if none:
            self.reached.append('a project with no group')
        else:
            for folder in ['', ''] + [FOLDERS[one] + '/' for one in self.parts]:
                for name in ('one', 'two'):
                    if self.alone or next(self.draw) % 3:
                        self.group(folder + name, ('whole' if folder + name == 'two' else 'plain',) if self.alone else kinds)
        self.files['tests/cases/none.toml'] = 'whole = true\n'

    def group(self, name, kinds):
        file = 'tests/cases/%s.toml' % name
        kind, code = rules.pick(self.draw, kinds), None
        text = CASE
        if kind == 'code':
            code = [one for one in CODES if next(self.draw) % 2]
            text = 'code = [%s]\n\n' % ', '.join('"%s"' % one for one in code) + CASE
        elif kind == 'whole with code':
            code = ['src/a/*', '*/y.c'][next(self.draw) % 2:]
            text = 'whole = true\ncode = [%s]\n\n' % ', '.join('"%s"' % one for one in code) + CASE
        elif kind == 'whole':
            text = 'whole = true\n\n' + CASE
        self.groups = [one for one in self.groups if one['name'] != name]
        self.groups.append({'name': name, 'file': file, 'code': code, 'whole': kind.startswith('whole'), 'part': self.part(name)})
        self.files[file] = text
        self.reached.append('a group: ' + kind)

    def part(self, inner):
        held = [part for part in self.parts if (inner + '/').startswith(FOLDERS[part] + '/')]
        return max(held, key=lambda part: len(FOLDERS[part])) if held else None

    def part_of(self, path):
        if path.startswith(CONFIG):
            return self.states.get(path)
        head, _, inner = path.partition('/')
        return self.part(inner) if head in ('src', 'include', 'tests') else None

    def testers(self, path):
        own = [one for one in self.groups if one['file'] == path]
        if own:
            return own
        return [one for one in self.groups if self.hit(one, path)]

    def hit(self, one, path):
        built = path.startswith(CODE + (CONFIG,)) or path == PROJECT
        return any(CODES[code](path) for code in one['code']) if one['code'] is not None else (
            not one['whole'] and built and one['part'] == self.part_of(path))

    def wholes(self):
        return [one for one in self.groups if one['whole']] or self.groups

    def path(self):
        kind = rules.pick(self.draw, ('code', 'code', 'code', 'config', 'case', 'toolchain', 'other', 'project'))
        self.reached.append('a changed path: ' + kind)
        if kind == 'code':
            folder = rules.pick(self.draw, ['', ''] + [FOLDERS[one] + '/' for one in self.parts])
            top = rules.pick(self.draw, ('src/', 'include/', 'tests/', 'src/'))
            return rules.pick(self.draw, (top + folder + 'x.c', top + folder + 'y.c', 'tools/gen.c', top + folder + 'one'))
        if kind == 'config':
            return rules.pick(self.draw, [one for one in self.files if one.startswith(CONFIG)])
        if kind == 'case':
            return rules.pick(self.draw, [one['file'] for one in self.groups] + ['tests/cases/none.toml'])
        return PROJECT if kind == 'project' else rules.pick(self.draw, TOOLCHAIN if kind == 'toolchain' else OTHER)


def changed_in(plan, draw, number, reached, table=None):
    # A repository whose last commit is the state before the change. Gives what the change of the 2 special files means.
    # A project file with no change is a change of the checks too.
    before, meant = dict(plan.files), {'project': True}
    if table or next(draw) % 4:
        table = table or rules.pick(draw, tuple(TABLES))
        meant['project'] = table != 'test'
        plan.files[PROJECT] += '\n' + TABLES[table]
        reached.append('a change of the project file: %s' % ('the checks' if meant['project'] else 'a different table'))
    calls = {'open_store': '"0"', 'close_store': '"1"'}
    before[FAIL] = '[fail.calls]\n' + ''.join('%s = %s\n' % one for one in calls.items())
    kinds = ('a different table', 'a changed call', 'a new call', 'a call that no code has')
    kind = kinds[number // 9 % 3] if number % 9 == 0 else rules.pick(draw, kinds)
    after = {'a new call': {**calls, 'free_store': '""'}, 'a changed call': {**calls, 'close_store': '"2"'},
             'a call that no code has': {**calls, 'lost_store': '""'}, 'a different table': {**calls, 'close_store': '"3"'}}[kind]
    plan.files[FAIL] = '[fail.calls]\n' + ''.join('%s = %s\n' % one for one in after.items())
    plan.files[FAIL] += '\n[fail.more]\nclose_store = "3"\n' if kind == 'a different table' else ''
    for name in ('src/a/x.c', 'src/y.c', 'include/b/x.c', 'tools/gen.c'):
        plan.files[name] = before[name] = 'int call(void) { return %s(); }\n' % rules.pick(
            draw, NAMES.get(number, ('free_store', 'close_store', 'close_stores', 'my_free_store')))
    if kind != 'a different table':
        word = {'a new call': 'free_store', 'a changed call': 'close_store'}.get(kind, 'lost_store')
        meant['callers'] = [name for name, text in plan.files.items() if ' %s()' % word in text]
    reached.append('a change of the failed calls: ' + kind)
    gone = rules.pick(draw, ('src/b/y.c', 'src/a/deep/x.c', 'tools/gone.sh')) if number % 2 else 'tools/gone.sh'
    before[gone] = 'int x;\n'
    meant['gone'] = gone
    in_repository(plan, before, rules.pick(draw, ('dev', 'origin/dev')))
    return meant


def in_repository(plan, before, name):
    repo = objects.Repository()
    repo.ref('topic', repo.commit('test: a state', tree=repo.tree(before)))
    repo.ref(name, 0)
    repo.ref('main', 0)
    plan.files.update(repo.files)


def beside(plan, changed, old):
    # The groups that test a file of the code together with a group of a changed path: only a run of all of them measures
    # the branches of that file.
    names = set()
    for path in plan.files:
        mine = {one['name'] for one in plan.testers(path)} if path.startswith(('src/', 'include/')) else set()
        code = path.startswith(('src/', 'include/'))
        names |= mine if mine & changed or code and any(plan.hit(one, path) for one in old) else set()
    return names


def wanted(plan, paths, into, meant, reached):
    # The names of the groups, or the path that stops the tool.
    # The option --unmeasured comes last, if no changed path has code to measure.
    if not plan.groups:
        return [], None
    names, changed = {one['name'] for one in plan.wholes()} if into == 'main' else set(), set()
    for path in paths:
        if path == PROJECT and meant.get('project'):
            continue
        mine = plan.testers(path)
        if not mine and path.startswith(CODE) and path != meant.get('gone'):
            reached.append('a file that no group tests')
            return [], path
        reached += ['a removed file that no group tests'] * (not mine and path == meant.get('gone'))
        if not mine and (path.startswith(('.toolchain/tools/', '.toolchain/runtime/', CONFIG)) or path in TOOLCHAIN + (PROJECT,)):
            mine = plan.wholes()
            reached.append('a file of the toolchain')
        if path == FAIL and 'callers' in meant and mine:
            mine = [one for one in mine if any(one in plan.testers(caller) for caller in meant['callers'])]
            reached.append('a change of the failed calls with %s' % ('a caller' if mine else 'no caller'))
        names |= {one['name'] for one in mine}
        changed |= set() if source_of(plan, path) else {one['name'] for one in mine}
    more = beside(plan, changed, meant.get('old', []) if into == 'main' else [])
    reached += ['a pull request into %s whose groups share code with more groups' % into] * bool(more - names)
    if into != 'main':
        return ['--group ' + name for name in sorted(names)], None
    # Only a list of documents alone measures no file. The toolchain and the settings can change each measure.
    rest = [path for path in paths if not document(path) or plan.testers(path)]
    sources = [path for path in rest if source_of(plan, path)]
    if any(not path.startswith(CODE) and not document(path) for path in rest) or rest and not more and not sources:
        more = {one['name'] for one in plan.groups}
    reached += ['a list of documents alone'] * (bool(paths) and not rest)
    reached += ['a changed source that its own groups measure'] * (bool(sources) and not more)
    measures(plan, names | more, rest, reached)
    return ['--group ' + name for name in sorted(names | more)] + ['--unmeasured'] * (not rest), None


def document(path):
    return path.endswith('.md') and not path.startswith(CODE)


def source_of(plan, path):
    return path in plan.files and path.startswith(('src/', 'include/'))


def measures(plan, names, rest, reached):
    # The claim about the model: each other list gives all groups of 1 source or more.
    sides = [{one['name'] for one in plan.testers(path)} for path in plan.files if source_of(plan, path)]
    if rest and any(sides):
        if not any(side and side <= names for side in sides):
            raise ValueError('the groups %s measure no file for the changes %s' % (sorted(names), rest))
        reached.append('a list that measures a file')


KINDS = {'documents': ('readme.md', 'docs/a.md', '.toolchain/docs/build.py.md'),
         'the toolchain': ('.toolchain/tools/build.py', '.toolchain/tools/branches.py', '.toolchain/runtime/start.c',
                           '.toolchain/graph.zig', 'project.py'),
         'settings': ('.toolchain/toolchain.toml', PROJECT, CONFIG + 'two.toml', '.github/workflows/ci.yml'),
         'a source': ('src/a/x.c', 'include/b/x.c', 'src/a/y.c'), 'a case file': ('tests/cases/a/one.toml', 'tests/cases/two.toml'),
         'a test source': ('tests/a/x.c', 'tests/b/x.c')}


def kinds_changed(draw, number):
    # A pull request into main with files of 1 kind, or of documents and more kinds. The last project removes a tool.
    reached = []
    plan = Plan(draw, reached, True)
    plan.grouped(('plain',), False)
    plan.group('two', ('whole with code',))
    plan.files.update({'src/a/x.c': 'int x;\n', 'include/b/x.c': 'int x;\n', 'src/a/y.c': 'int x;\n'})
    meant, kinds = {}, list(KINDS)[number:number + 1]
    if number == len(KINDS) + 3:
        in_repository(plan, {**plan.files, 'tools/gone.sh': 'a\n'}, 'dev')
        meant['gone'], paths = 'tools/gone.sh', ['tools/gone.sh']
        reached.append('a removed tool that no group tests')
    else:
        kinds = kinds or ['documents', *{rules.pick(draw, list(KINDS)[1:]): 0 for _ in range(2)}]
        paths = list(dict.fromkeys(rules.pick(draw, KINDS[kind]) for kind in kinds))
        reached.append('a list of the kinds ' + ' and '.join(kinds) if len(kinds) == 1 else 'a list with documents and more')
    names, _ = wanted(plan, paths, 'main', meant, reached)
    return ({**plan.files, 'changed.txt': '\n'.join(paths) + '\n'}, ('gives', 'None', [' '.join(names)]), reached,
            ['--changed', '{root}/changed.txt', '--into', 'main'])


def changed_case(plan, removed):
    # Gives the group of the case file as it was.
    file = 'tests/cases/a/one.toml'
    if not removed:
        now = plan.files[file], [one for one in plan.groups if one['file'] == file][0]
        plan.files[file] = 'code = ["*/y.c"]\n\n' + CASE
        old = dict(now[1], code=['*/y.c'])
        in_repository(plan, dict(plan.files), 'dev')
        plan.files[file] = now[0]
        return [old]
    in_repository(plan, dict(plan.files), 'dev')
    old = [one for one in plan.groups if one['file'] == file]
    plan.groups = [one for one in plan.groups if one['file'] != file]
    del plan.files[file]
    return old


def case_changed(draw, number):
    # A pull request that changes only the case file of a group, or 1 source. The code of b is only a header, and a has a
    # source. The last 2 projects are repositories: a case file is removed there, or it had other code.
    reached = []
    plan, into = Plan(draw, reached, True), 'dev' if number == 2 else 'main'
    plan.grouped(('plain',), False)
    plan.group('two', ('whole with code',)) if number > 2 else None
    plan.files.update({'src/a/x.c': 'int x;\n', 'include/b/x.c': 'int x;\n', 'src/a/y.c': 'int x;\n'})
    file = ('tests/cases/b/one.toml', 'tests/cases/a/one.toml', 'tests/cases/a/one.toml', 'tests/cases/two.toml',
            'src/b/y.c', 'tests/cases/a/one.toml', 'tests/cases/a/one.toml')[number]
    meant = {}
    if number > 3:
        plan.files['src/b/y.c'] = 'int x;\n'
    if number > 4:
        meant['old'] = changed_case(plan, number == 5)
        reached.append('a removed case file' if number == 5 else 'a case file that had other code')
    names, _ = wanted(plan, [file], into, meant, reached)
    return ({**plan.files, 'changed.txt': file + '\n'}, ('gives', 'None', [' '.join(names)]),
            reached, ['--changed', '{root}/changed.txt', '--into', into])


def project(draw, number):
    if number >= COUNT + 7:
        return kinds_changed(draw, number - COUNT - 7)
    if number >= COUNT:
        return case_changed(draw, number - COUNT)
    reached, meant, alone = [], {}, ALONE[number] if number < len(ALONE) else None
    number -= len(ALONE)
    plan = Plan(draw, reached, alone or number % 9 == 0)
    # Each third project is a repository. In half of these, only a group with patterns or of the whole is there.
    kinds = {0: ('code', 'whole'), 1: ('plain', 'code', 'whole with code')}.get(number % 6 if number % 9 else 2, ('plain',) * 3 + ('code', 'whole'))
    plan.grouped(kinds, not alone and number % 12 == 5)
    if number % 3 == 0 and not alone or alone in TABLES:
        meant = changed_in(plan, draw, number, reached, alone)
        reached.append('a project in a repository')
    # The change of the failed calls is alone in 3 projects of each seed. So no other path names the same groups.
    single = alone or number % 9 == 0
    into = 'dev' if single else rules.pick(draw, ('dev', 'dev', 'main'))
    paths = [] if single else [plan.path() for _ in range((next(draw) % 4) if number % 3 else next(draw) % 2)]
    paths += [FAIL, PROJECT, meant['gone']][number // 3 % 3:][:1] if meant else rules.pick(
        draw, ([*plan.states], [one for one in plan.files if one.endswith('two.toml')], ['src/a/deep/x.c']))[:1]
    if alone:
        paths = [PROJECT if alone in TABLES else alone]
        reached.append('only the change ' + alone)
    names, untested = wanted(plan, paths, into, meant, reached)
    reached += ['a pull request into ' + into] + ['an empty list'] * (not paths)
    lines = [' '.join(names)] * bool(names)
    want = ('stops', '%s: no case group tests this file' % untested, []) if untested else ('gives', 'None', lines)
    reached.append('a list that stops' if untested else 'a list with groups' if names else 'a list with no group')
    slashes = next(draw) % 4 == 0
    reached += ['a path with backslashes'] * (slashes and bool(paths))
    text = '\n'.join(path.replace('/', '\\') if slashes else path for path in paths) + '\n'
    return ({**plan.files, 'changed.txt': text}, want, reached, ['--changed', '{root}/changed.txt', '--into', into])


if __name__ == '__main__':
    checks.main('scope', project, CUTS, COUNT + 17, False)
