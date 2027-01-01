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
deep     A star stays in 1 folder, and a capital letter counts. So 1 of 2 groups
         has the deep file, and the other one does not. A last group has only it.
asked_git
         The command finds the change itself: a new file, a name that git writes
         in its own form, and a clone with no other branch. A move also changes
         the group of the old place, and git shows it as 1 file of the new one.
only_branch
         A project with no releases has 1 branch. So the command compares with
         it by itself, and gives the groups that a release needs.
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
from projects.drawn_repository import committed, pointed
from projects.drawn_repository import repository as made_repository
from projects.put_files import put_text
from projects.small_projects import SETTINGS as STATED
from projects.small_projects import Project, files_of, unreleased
from projects.toml_text import toml_text

LACKS, ALSO = 'the change can break a group that is not named', 'the change names a group that it cannot break'
FREE = 'a file with no group is not named'
NEW, HELD_NEW = 'a file that git does not hold yet is no change', 'a file with a letter that is not ASCII is no change'
ALONE = 'with no branch to compare with, a file with no group is not named'
MOVED = 'a move of a file names the groups of its old place'
ASKED = NEW, HELD_NEW, ALONE, MOVED
ONLY = 'into the only branch of a project, the change names the groups of a release'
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
        'if False:', FREE),
    'a star goes into each folder': (
        'core/files.py', "'*': '[^/]*'", "'*': '.*'", ALSO + ' after deep'),
    'a new file is no change': (
        'core/git.py', '*paths_in(new)]', "*paths_in(b'' and new)]", NEW),
    'a move has only its new place': ('core/git.py', "'--no-renames', ", '', MOVED),
    'git writes the name of a file in its own form': (
        'core/git.py', "'--no-renames', '-z', span", "'--no-renames', span", HELD_NEW),
    'a change of a project with 1 branch goes into the other one': (
        'testing/affected_tests.py', "args.into or branches_of(settings)['work']",
        "args.into or settings['branches']['work']", ONLY),
    'the only branch is no branch of the releases': (
        'testing/affected_tests.py', "release = into == branches_of(settings)['release']",
        "release = into == branches_of(settings)['release'] != branches_of(settings)['work']",
        ONLY),
    'without another branch, nothing changed': (
        'testing/affected_tests.py', 'if since else files_listed(root)', 'if since else []', ALONE)}
GROUPS, WHOLE, LONE = ('files', 'files', 'files', 'whole'), 'whole', 'src/lone/lone.py'
CHANGES = ('source', 'deep', 'helper', 'cases', 'deleted', 'lost', 'free', 'text', 'setting', 'project', 'check',
           'call')
AFTER = {'deleted': 'a deleted file', 'lost': 'a deleted file', 'setting': 'a new setting', 'project': 'a new setting',
         'cases': 'a changed case file', 'check': 'a changed key of check', 'call': 'a changed call'}
RED, GIT_FAILS = 'the tool names the groups of each good change', 'git does what the rule asks'
CLAIMS = (*('%s after %s' % (one, AFTER.get(kind, kind)) for one in (LACKS, ALSO) for kind in (
    'source', 'deep', 'helper', 'free', 'text', 'deleted', 'setting', 'cases', 'check', 'call')), FREE, *ASKED, ONLY,
    RED, GIT_FAILS)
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
        self.deep = self.sources[0].rpartition('/')[0] + '/deep/%s.py' % draw.word()
        self.sources.append(self.deep)
        self.helpers = ['tests/data/%s.py' % draw.word() for _ in range(2)]
        self.groups = {}
        for number in range(3 + draw.below(4)):
            kind = {0: 'whole', 1: 'code'}.get(number if coded else number + 2, draw.pick(GROUPS))
            mine = draw.some(self.sources + self.helpers, 1)[:2] if kind == 'files' else []
            self.groups[draw.word()] = kind, [one.rpartition('/')[0] + '/*' if draw.happens(3) else one for one in mine]
        near = self.sources[0].rpartition('/')[0]
        self.groups[draw.word()] = 'files', [near + '/*']
        self.groups[draw.word()] = 'files', [near + '/**/*.py', self.deep.upper()]
        self.groups[draw.word()] = 'files', [self.deep]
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
        folder = path.rpartition('/')[0]
        above = {one + '/**/*.py' for one in (folder, folder.rpartition('/')[0])}
        return path in patterns or folder + '/*' in patterns or bool(above & {*patterns}) \
            or kind == 'code' and path.startswith(('src/', 'tests/'))

    def testers(self, path):
        return {name for name in self.groups if self.tests(name, path)}

    def wholes(self):
        return {name for name, (kind, _) in self.groups.items() if kind == WHOLE} or set(self.groups)

    def change(self, draw, kind):
        source = draw.pick(self.sources)
        group = draw.pick([name for name, (one, _) in self.groups.items() if one != 'code'])
        path, text = {
            'source': (source, 'VALUE = 2\n'), 'deep': (self.deep, 'VALUE = 2\n'),
            'helper': (draw.pick(self.helpers), 'VALUE = 2\n'),
            'cases': (self.file(group), self.cases(group, 0)), 'deleted': (source, None), 'lost': (LONE, None),
            'free': ('src/free/%s.py' % draw.word(), 'VALUE = 1\n'), 'text': ('docs/words.md', '# More words\n'),
            'setting': ('.toolchain/config/more.toml', '[variables]\nmore = "1"\n'),
            'project': (PROJECT, self.stated('a', 61)), 'check': (PROJECT, self.stated('b', 60)),
            'call': (CALLS, self.calls(source))}[kind]
        return Change(path, text, (kind, source))

    def expected(self, change, release):
        kind, source = change.kind
        every, mine = set(self.groups), self.testers(change.path)
        if kind in ('source', 'deep', 'helper', 'free') and not mine:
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
        return must, must if kind in ('source', 'deep', 'free') and mine else every


def named(said):
    words = said.text.split()
    return {words[at + 1] for at, word in enumerate(words[:-1]) if word == '--group'}


def holds(draw, world):
    if world.aimed in ('', ONLY):
        only_branch(draw.inner('only'), world)
    return repr([judged(draw, world, Repository(draw, coded), coded) for coded in (True, False)])


def only_branch(draw, world):
    repository = Repository(draw, True)
    start = unreleased(Project(repository.name, (), tuple(repository.texts.items())))
    root, change = world.folder('only', start), repository.change(draw, 'deep')
    made_repository(root)
    commit = committed(root, 'start', texts=files_of(start).items())
    pointed(root, 'mine', {'heads/mine': commit, 'heads/main': commit})
    git(root, 'read-tree', 'HEAD')
    put_text(root / change.path, change.text)
    said, (wanted, _) = world.run(root, 'affected_tests'), repository.expected(change, True)
    claim('case groups that test the change: %d' % len(wanted) in said.lines(), '%s: not %s after %s: %s' % (
        ONLY, sorted(wanted), change.path, said.text[-900:]))


def asked_git(draw, world, repository, root):
    path = 'src/free/%s\u00e9.py' % draw.word()
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    put_text(root / path, 'VALUE = 1\n')
    for name, words, branch, wanted in ((NEW, (), 'dev', path), (HELD_NEW, ('add', '-A'), 'dev', path),
                                        (ALONE, ('rm', '-q', '--cached', path), 'none', '')):
        if words:
            git(root, *words)
        if name == ALONE:
            (root / path).unlink()
        said = world.run(root, 'affected_tests', '--into', branch)
        claim(said.status == 1 and wanted + ': no case group' in said.text, '%s: %s: %d: %s' % (
            name, wanted, said.status, said.text[-900:]))
    if world.aimed in ('', MOVED):
        moved(draw, world, repository, root)


def moved(draw, world, repository, root):
    old, new = repository.deep, '%s/%s.py' % (repository.sources[0].rpartition('/')[0], draw.word())
    git(root, 'mv', old, new)
    said = world.run(root, 'affected_tests', '--into', 'dev')
    wanted = repository.testers(old) | repository.testers(new)
    claim('case groups that test the change: %d' % len(wanted) in said.lines(), '%s: %s to %s: not %s: %s' % (
        MOVED, old, new, sorted(wanted), said.text[-900:]))


def judged(draw, world, repository, coded):
    answers, start = [], Project(repository.name, (), tuple(repository.texts.items()))
    place = 'project%d' % coded
    root = world.folder(place, start)
    made_repository(root, 'dev')
    commit = committed(root, 'start', texts=files_of(start).items())
    pointed(root, 'dev', {'heads/dev': commit, 'heads/main': commit})
    if not coded and world.aimed in ('', *ASKED):
        git(root, 'read-tree', 'HEAD')
        asked_git(draw.inner('git'), world, repository, root)
    listed = world.place / ('changed%d.txt' % coded)
    for kind in draw.order(CHANGES):
        change = repository.change(draw, kind)
        texts = {**files_of(start), change.path: change.text}
        world.put(place, start.changed(more=tuple(
            (path, text) for path, text in texts.items() if text is not None)))
        put_text(listed, change.path + '\n')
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
