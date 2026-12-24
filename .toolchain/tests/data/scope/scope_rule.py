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
        'no-beside': (TOOL, 'set(wholes) | beside(settings, root, found, paths) if release', 'set(wholes) if release'),
        'beside-dev': (TOOL, 'beside(settings, root, found, paths) if release else set()',
                       'beside(settings, root, found, paths) if release else beside(settings, root, found, paths)'),
        'beside-each': (TOOL, 'for testers in sides if names & set(testers) for', 'for testers in sides for'),
        'beside-source': (TOOL, "MEASURED = ['src/**/*', 'include/**/*']", "MEASURED = ['src/**/*']"),
        'untested': (TOOL, 'if not mine and path.startswith(CODE) and not deleted(root, path, into):', 'if False:'),
        'no-deleted': (TOOL, ' and not deleted(root, path, into):', ':'),
        'each-project': (TOOL, 'if path == PROJECT and checked_only(root, into):', 'if False:'),
        'any-table': (TOOL, 'return kept[0] == kept[1]', 'return True'),
        'each-call': (TOOL, 'if names is not None:', 'if False:'),
        'any-call': (TOOL, 'if tables[0] != tables[1] or not all(isinstance(one, dict) for one in calls):', 'if False:'),
        'part-of-name': (TOOL, "'-w', '-F'", "'-F'"),
        'empty-group': (TOOL, "if table.get('case'):", 'if True:'),
        'slashes': (TOOL, "line.strip().replace('\\\\', '/')", 'line.strip()'),
        'no-order': (TOOL, 'return sorted(picked)', 'return sorted(picked, reverse=True)')}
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
NAMES = {0: ('close_stores', 'my_free_store'), 9: ('close_stores', 'my_free_store'), 18: ('free_store',)}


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
        elif kind == 'whole':
            text = 'whole = true\n\n' + CASE
        self.groups = [one for one in self.groups if one['name'] != name]
        self.groups.append({'name': name, 'file': file, 'code': code, 'whole': kind == 'whole', 'part': self.part(name)})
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
        built = path.startswith(CODE + (CONFIG,)) or path == PROJECT
        return [one for one in self.groups if (
            any(CODES[code](path) for code in one['code']) if one['code'] is not None else
            not one['whole'] and built and one['part'] == self.part_of(path))]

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
    repo = objects.Repository()
    repo.ref('topic', repo.commit('test: a state', tree=repo.tree(before)))
    repo.ref(rules.pick(draw, ('dev', 'origin/dev')), 0)
    repo.ref('main', 0)
    plan.files.update(repo.files)
    return meant


def beside(plan, paths, reached):
    # The groups that test a file of the code together with a group whose case file changed: only a run of all of them
    # measures the branches of that file.
    changed = {one['name'] for one in plan.groups if one['file'] in paths and not one['whole']}
    names = set()
    for path in plan.files:
        mine = {one['name'] for one in plan.testers(path)} if path.startswith(('src/', 'include/')) else set()
        names |= mine if mine & changed else set()
    reached += ['a changed case file whose code has more groups'] * bool(names - changed)
    return names


def wanted(plan, paths, into, meant, reached):
    # The names of the groups, or the path that stops the tool.
    if not plan.groups:
        return [], None
    names = {one['name'] for one in plan.wholes()} | beside(plan, paths, reached) if into == 'main' else set()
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
    return sorted(names), None


def case_changed(draw, number):
    # A pull request that changes only the case file of a group. The code of b is only a header, and a has a source.
    reached = []
    plan, into = Plan(draw, reached, True), 'dev' if number == 2 else 'main'
    plan.grouped(('plain',), False)
    plan.files.update({'src/a/x.c': 'int x;\n', 'include/b/x.c': 'int x;\n'})
    file = 'tests/cases/%s/one.toml' % ('b', 'a', 'a', rules.pick(draw, ('a', 'b', 'c/d')))[number]
    names, _ = wanted(plan, [file], into, {}, reached)
    return ({**plan.files, 'changed.txt': file + '\n'}, ('gives', 'None', [' '.join('--group ' + name for name in names)]),
            reached, ['--changed', '{root}/changed.txt', '--into', into])


def project(draw, number):
    if number >= COUNT:
        return case_changed(draw, number - COUNT)
    reached, meant, alone = [], {}, ALONE[number] if number < len(ALONE) else None
    number -= len(ALONE)
    plan = Plan(draw, reached, alone or number % 9 == 0)
    # Each third project is a repository. In half of these, only a group with patterns or of the whole is there.
    kinds = {0: ('code', 'whole'), 1: ('plain', 'code')}.get(number % 6 if number % 9 else 2, ('plain',) * 3 + ('code', 'whole'))
    plan.grouped(kinds, not alone and number % 12 == 5)
    if number % 3 == 0 and not alone or alone in TABLES:
        meant = changed_in(plan, draw, number, reached, alone)
        reached.append('a project in a repository')
    into = 'dev' if alone else rules.pick(draw, ('dev', 'dev', 'main'))
    paths = [] if alone else [plan.path() for _ in range((next(draw) % 4) if number % 3 else next(draw) % 2)]
    paths += [FAIL, PROJECT, meant['gone']][number // 3 % 3:][:1] if meant else rules.pick(
        draw, ([*plan.states], [one for one in plan.files if one.endswith('two.toml')], ['src/a/deep/x.c']))[:1]
    if alone:
        paths = [PROJECT if alone in TABLES else alone]
        reached.append('only the change ' + alone)
    names, untested = wanted(plan, paths, into, meant, reached)
    reached += ['a pull request into ' + into] + ['an empty list'] * (not paths)
    lines = [' '.join('--group ' + name for name in names)] * bool(names)
    want = ('stops', '%s: no case group tests this file' % untested, []) if untested else ('gives', 'None', lines)
    reached.append('a list that stops' if untested else 'a list with groups' if names else 'a list with no group')
    slashes = next(draw) % 4 == 0
    reached += ['a path with backslashes'] * (slashes and bool(paths))
    text = '\n'.join(path.replace('/', '\\') if slashes else path for path in paths) + '\n'
    return ({**plan.files, 'changed.txt': text}, want, reached, ['--changed', '{root}/changed.txt', '--into', into])


if __name__ == '__main__':
    checks.main('scope', project, CUTS, COUNT + 4, False)
