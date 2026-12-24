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
        'no-whole': (TOOL, ' or [group[\'name\'] for group in found]\n', '\n'),
        'no-release': (TOOL, "set(wholes) if into == settings['branches']['release'] else set()", 'set()'),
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
OTHER = ('readme.md', 'docs/src/a/x.c.md', '.github/workflows/ci.yml', '.toolchain/docs/build.py.md', '.toolchain/tests/cases/a.toml')


class Plan:
    # A project with its parts and groups. It knows which group tests which path.
    def __init__(self, draw, reached):
        self.draw, self.reached, self.files, self.groups, self.states = draw, reached, {}, [], {}
        self.parts = [part for part in ('a', 'deep', 'b', 'c') if next(draw) % 3] if next(draw) % 4 else []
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
        if next(self.draw) % 3 == 0:
            self.files[CONFIG + 'two.toml'] = ''.join('[parts.%s]\nname = "%s"\nfolder = "%s"\n' % (one, one, one) for one in 'xy')
            self.parts += ['x', 'y']
        self.files[PROJECT] = HEAD + own

    def grouped(self, kinds):
        if next(self.draw) % 9 == 0:
            self.reached.append('a project with no group')
        else:
            for folder in ['', ''] + [FOLDERS[one] + '/' for one in self.parts]:
                for name in ('one', 'two'):
                    if next(self.draw) % 3:
                        self.group(name=folder + name, kinds=kinds)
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


def changed_in(plan, draw, number, reached):
    # A repository whose last commit is the state before the change. Gives what the change of the 2 special files means.
    # A project file with no change is a change of the checks too.
    before, meant = dict(plan.files), {'project': True}
    if next(draw) % 4:
        table, meant['project'] = rules.pick(draw, (('[[repeats.exception]]\nrule = "repeats"\npath = "a"\nwhy = "b"\n', True), ('[check]\nwithout = ["cla"]\n', True),
                                                    ('[test]\ntimeout = 7\n', False), ('[test]\ntimeout = 8\n', False)))
        plan.files[PROJECT] += '\n' + table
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
            draw, ('close_stores', 'my_free_store') if number == 9 else ('free_store', 'close_store', 'close_stores', 'my_free_store'))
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


def wanted(plan, paths, into, meant, reached):
    # The names of the groups, or the path that stops the tool.
    if not plan.groups:
        return [], None
    names = {one['name'] for one in plan.wholes()} if into == 'main' else set()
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


def project(draw, number):
    reached, meant = [], {}
    plan = Plan(draw, reached)
    # Each third project is a repository. In half of these, only a group with patterns or of the whole is there.
    kinds = {0: ('code', 'whole'), 1: ('plain', 'code')}.get(number % 6 if number % 9 else 2, ('plain',) * 3 + ('code', 'whole'))
    plan.grouped(kinds)
    if number % 3 == 0:
        meant = changed_in(plan, draw, number, reached)
        reached.append('a project in a repository')
    into = rules.pick(draw, ('dev', 'dev', 'main'))
    paths = [plan.path() for _ in range((next(draw) % 4) if number % 3 else next(draw) % 2)]
    paths += [FAIL, PROJECT, meant['gone']][number // 3 % 3:][:1] if meant else rules.pick(
        draw, ([*plan.states], [one for one in plan.files if one.endswith('two.toml')], ['src/a/deep/x.c']))[:1]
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
    checks.main('scope', project, CUTS, 24, False)
