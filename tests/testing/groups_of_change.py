# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""groups_of_change: the groups that a change names have each case that the
change can break, and no other group.

The rule draws files of code and groups of cases in a repository of git. Then it
makes some changes, and asks for the groups of each one, into both branches. A
model says which groups must come and which can come.

GROUPS   A group names its files, or takes all code, or tests the project as a
         whole. Each seed has a repository with a group that takes all code, and
         1 with none, since such a group tests each file.
LONE     No group names this file. If somebody deletes it, nobody knows who
         still needs it.
AFTER    What a claim calls a change, so a planted fault names the change that it
         breaks.
CHANGES  What a change does. A key of [check] acts on no case. A changed entry
         of [fail.calls] acts only on the code that has this call.
wholes   A setting can change each output. So the groups of the whole project
         must run, or all groups if no group is one.
untested A file of code that no group tests stops the command, and it must name
         that file.
expected Into the branch of the releases, the groups of the whole project always
         run. A setting runs each group there. A change outside of src can also
         bring the groups that share a file with the ones that run.
"""
import subprocess

from projects.claims import claim
from projects.small_projects import SETTINGS as STATED
from projects.small_projects import Project, files_of
from projects.toml_text import toml_text

LACKS, ALSO = 'the change can break a group that is not named', 'the change names a group that it cannot break'
FREE = 'a file with no group is not named'
FAULTS = {
    'a deleted file gives no group': (
        'testing/affected_tests.py', 'if setting or not mine and path.startswith(CODE + BUILT):', 'if setting:',
        LACKS + ' after a deleted file'),
    'a setting gives no group': ('testing/affected_tests.py', 'BUILT = (CONFIG,)', 'BUILT = ()',
                                 LACKS + ' after a new setting'),
    'a group with all code stands for the whole project': (
        'testing/affected_tests.py', 'if setting or not mine', 'if not mine',
        LACKS + ' after a new setting'),
    'a changed case file gives each group with its code': (
        'testing/affected_tests.py', "if path in [other['file'] for other in found]:", 'if False:',
        LACKS + ' after a changed case file'),
    'a key that only check reads gives groups': (
        'testing/affected_tests.py', 'if path == PROJECT and checked_only(root, into):', 'if False:',
        ALSO + ' after a changed key of check'),
    'a changed call gives each group': ('testing/affected_tests.py', 'if names is not None:', 'if False:',
                                    ALSO + ' after a changed call'),
    'a file of code with no group passes': (
        'testing/affected_tests.py', 'if not mine and path.startswith(CODE) and not deleted(root, path, into):',
        'if False:', FREE)}
GROUPS, WHOLE, LONE = ('files', 'files', 'files', 'whole'), 'whole', 'src/lone/lone.py'
CHANGES = ('source', 'source', 'helper', 'cases', 'deleted', 'lost', 'free', 'text', 'setting', 'project', 'check',
           'call')
AFTER = {'deleted': 'a deleted file', 'lost': 'a deleted file', 'setting': 'a new setting', 'project': 'a new setting',
         'cases': 'a changed case file', 'check': 'a changed key of check', 'call': 'a changed call'}
RED, GIT_FAILS = 'the tool names the groups of each good change', 'git does what the rule asks'
CLAIMS = (*('%s after %s' % (one, AFTER.get(kind, kind)) for one in (LACKS, ALSO) for kind in (
    'source', 'helper', 'free', 'text', 'deleted', 'setting', 'cases', 'check', 'call')), FREE, RED, GIT_FAILS)
CALLS, PROJECT = '.toolchain/config/calls.toml', '.toolchain/project.toml'
GIT = ('git', '-c', 'user.name=case', '-c', 'user.email=case@example.org', '-c', 'commit.gpgsign=false', '-c',
       'core.hooksPath=/none')


def git(root, *words):
    done = subprocess.run([*GIT, '-C', str(root), *words], capture_output=True)
    claim(done.returncode == 0, '%s: %s: %s' % (GIT_FAILS, words[0], done.stderr.decode('utf-8', 'replace')))


class Change:
    def __init__(self, path, text, kind):
        self.path, self.text, self.kind = path, text, kind


class Repository:
    def __init__(self, draw, coded):
        self.name = draw.word()
        self.sources = ['src/%s/%s.py' % (folder, draw.word()) for folder in (draw.word(), draw.word(), draw.word())
                        for _ in range(1 + draw.below(2))]
        self.helpers = ['tests/data/%s.py' % draw.word() for _ in range(2)]
        self.groups = {}
        for number in range(3 + draw.below(4)):
            kind = {0: 'whole', 1: 'code'}.get(number if coded else number + 2, draw.pick(GROUPS))
            mine = draw.some(self.sources + self.helpers, 1)[:2] if kind == 'files' else []
            self.groups[draw.word()] = kind, [one.rpartition('/')[0] + '/*' if draw.happens(3) else one for one in mine]
        self.texts = {path: 'call_%s()\n' % path.rpartition('/')[2][:-3] for path in self.sources}
        self.texts.update({path: 'VALUE = 1\n' for path in self.helpers})
        self.texts.update({self.file(name): self.cases(name, 1) for name in self.groups})
        self.texts[LONE] = 'VALUE = 1\n'
        self.texts['docs/words.md'] = '# Words\n'
        self.texts[CALLS] = self.calls(None)
        self.texts[PROJECT] = self.stated('a', 60)

    def file(self, name):
        return 'tests/cases/%s.toml' % name

    def cases(self, name, status):
        kind, patterns = self.groups[name]
        head = {'files': 'code = %s\n' % toml_text({'a': patterns}).partition('= ')[2], 'whole': 'whole = true\n'}
        return head.get(kind, '') + toml_text({'case': [{
            'name': name, 'run': ['{python}', '-c', 'print()'], 'process': 'status', 'kind': 'whole', 'catches': 'it',
            'claims': {'status': status}}]})

    def calls(self, changed):
        return '[fail.calls]\n' + ''.join(
            '%s = "%d"\n' % (self.texts[path].partition('(')[0], 2 if path == changed else 1) for path in self.sources)

    def stated(self, word, seconds):
        text = STATED.format(name=self.name, layers='"src"').replace('timeout = 60', 'timeout = %d' % seconds)
        return text.replace('[check]\n', '[check]\nretired = { %s = "word" }\n' % word)

    def tests(self, name, path):
        kind, patterns = self.groups[name]
        if path == self.file(name):
            return True
        if path in {self.file(one) for one in self.groups}:
            return False
        folder = path.rpartition('/')[0] + '/*'
        return path in patterns or folder in patterns or kind == 'code' and path.startswith(('src/', 'tests/'))

    def testers(self, path):
        return {name for name in self.groups if self.tests(name, path)}

    def wholes(self):
        return {name for name, (kind, _) in self.groups.items() if kind == WHOLE} or set(self.groups)

    def change(self, draw, kind):
        source = draw.pick(self.sources)
        group = draw.pick([name for name, (one, _) in self.groups.items() if one != 'code'])
        path, text = {
            'source': (source, 'VALUE = 2\n'), 'helper': (draw.pick(self.helpers), 'VALUE = 2\n'),
            'cases': (self.file(group), self.cases(group, 0)), 'deleted': (source, None), 'lost': (LONE, None),
            'free': ('src/free/%s.py' % draw.word(), 'VALUE = 1\n'), 'text': ('docs/words.md', '# More words\n'),
            'setting': ('.toolchain/config/more.toml', '[variables]\nmore = "1"\n'),
            'project': (PROJECT, self.stated('a', 61)), 'check': (PROJECT, self.stated('b', 60)),
            'call': (CALLS, self.calls(source))}[kind]
        return Change(path, text, (kind, source))

    def expected(self, change, release):
        kind, source = change.kind
        every, mine = set(self.groups), self.testers(change.path)
        if kind in ('source', 'helper', 'free') and not mine:
            return None
        if kind in ('setting', 'project'):
            must = every if release else self.wholes()
            return must, must | {name for name in every if self.groups[name][0] == 'code'}
        if kind in ('check', 'text'):
            must = self.wholes() if release else set()
            return must, every if release and kind == 'check' else must
        must = self.testers(source) if kind == 'call' else mine or self.wholes()
        if not release:
            return must, must
        must = must | self.wholes()
        return must, must if kind in ('source', 'free') and mine else every


def named(said):
    words = said.text.split()
    return {words[at + 1] for at, word in enumerate(words[:-1]) if word == '--group'}


def holds(draw, world):
    return repr([judged(draw, world, Repository(draw, coded), coded) for coded in (True, False)])


def judged(draw, world, repository, coded):
    answers, start = [], Project(repository.name, (), tuple(repository.texts.items()))
    place = 'project%d' % coded
    root = world.folder(place, start)
    for words in (('init', '-q', '-b', 'dev'), ('add', '-A'), ('commit', '-q', '-m', 'start'), ('branch', 'main')):
        git(root, *words)
    listed = world.place / ('changed%d.txt' % coded)
    for kind in draw.order(CHANGES):
        change = repository.change(draw, kind)
        texts = {**files_of(start), change.path: change.text}
        world.folder(place, start.changed(more=tuple(
            (path, text) for path, text in texts.items() if text is not None)))
        listed.write_text(change.path + '\n', encoding='utf-8')
        for branch in ('dev', 'main'):
            said = world.run(root, 'affected_tests', '--changed', str(listed), '--into', branch)
            wanted, told = repository.expected(change, branch == 'main'), named(said)
            after = 'after ' + AFTER.get(kind, kind)
            where = '%s of %s into %s, with the groups %s' % (kind, change.path, branch, repository.groups)
            if wanted is None:
                claim(said.status and change.path in said.text, '%s: %s: %s' % (FREE, where, said.text[-900:]))
                continue
            claim(said.status == 0, '%s: %s: status %d: %s' % (RED, where, said.status, said.text[-900:]))
            wrong = ['%s %s: %s: %s' % (text, after, sorted(names), where) for text, names in (
                (LACKS, wanted[0] - told), (ALSO, told - wanted[1])) if names]
            claim(not wrong, *wrong)
        answers.append((kind, change.path))
    return repository.groups, answers
