# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import hashlib
import sys
import tomllib
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import checks
import line_rule
import rules

TOOL, CHECK = '.toolchain/tools/commits.py', '.toolchain/tools/check.py'
CUTS = {'only-last': (TOOL, "return ['HEAD', '--not'] + refs if done.stdout.strip() else ['-1', 'HEAD']", "return ['-1', 'HEAD']"),
        'no-last': (TOOL, "return ['HEAD', '--not'] + refs if done.stdout.strip() else ['-1', 'HEAD']", "return ['HEAD', '--not'] + refs"),
        'each-commit': (TOOL, "    if not refs:\n        return ['-1', 'HEAD']\n", "    if not refs:\n        return ['HEAD']\n"),
        'no-release': (TOOL, "for branch in (branches['work'], branches['release']):", "for branch in (branches['work'],):"),
        'no-work': (TOOL, "for branch in (branches['work'], branches['release']):", "for branch in (branches['release'],):"),
        'local-first': (TOOL, "for name in ('origin/' + branch, branch):", "for name in (branch, 'origin/' + branch):"),
        'no-local': (TOOL, "for name in ('origin/' + branch, branch):", "for name in ('origin/' + branch,):"),
        'no-range': (TOOL, 'span = [args.commits] if args.commits is not None else', 'span ='),
        'subject': (TOOL, "'--format=%h%n%B'", "'--format=%h%n%s'"),
        'latin': (TOOL, "text=True, encoding='utf-8')\n    if done.returncode:", "text=True, encoding='latin-1')\n    if done.returncode:"),
        'no-first-commit': (TOOL, 'not (repository(args.root) and head.returncode == 0)', 'not repository(args.root)'),
        'outer-repository': (TOOL, 'not (repository(args.root) and head.returncode == 0)', 'head.returncode'),
        'no-program': (TOOL, "    if not shutil.which('git'):", '    if False:'),
        'not-in-check': (CHECK, "'commits', 'reasons', ", "'reasons', ")}
STATED = tomllib.loads((Path(sys.argv[1]) / '.toolchain/toolchain.toml').read_text(encoding='utf-8'))['commits']
SETTINGS, NAMES = '[project]\ntargets = ["x86_64-linux-gnu"]\n', ('dev', 'main')
# The first projects have a form of their own, because few drawn projects have it.
KINDS = {0: 'an outer repository', 1: 'no commit', 2: 'no git'}
PLACES = {3: 'none', 4: 'local', 5: 'local', 6: 'both', 7: 'both'}
WHO = 'c23 <c23@example.com> %d +0000'


class Repository:
    # The files of a repository that no git makes: its objects and its references. A commit knows all commits before it.
    def __init__(self):
        self.files, self.commits, self.refs = {'.git/refs/tags/none': '', '.git/HEAD': 'ref: refs/heads/topic\n'}, [], {}
        self.tree = self.kept('tree', b'')

    def kept(self, kind, data):
        whole = ('%s %d\0' % (kind, len(data))).encode() + data
        name = hashlib.sha1(whole).hexdigest()
        self.files['.git/objects/%s/%s' % (name[:2], name[2:])] = zlib.compress(whole)
        return name

    def commit(self, message, *parents):
        at = 1700000000 + len(self.commits)
        lines = ['tree ' + self.tree, *('parent ' + self.commits[one][0] for one in parents),
                 'author ' + WHO % at, 'committer ' + WHO % at, '', message + '\n']
        before = set().union(*(self.commits[one][2] for one in parents)) | {len(self.commits)}
        self.commits.append((self.kept('commit', '\n'.join(lines).encode('utf-8')), message, before))
        return len(self.commits) - 1

    def ref(self, name, commit):
        self.refs[name] = commit
        folder = 'remotes' if name.startswith('origin/') else 'heads'
        self.files['.git/refs/%s/%s' % (folder, name)] = self.commits[commit][0] + '\n'


def text(draw):
    if next(draw) % 3 == 0:
        return line_rule.message(draw, STATED)
    return rules.pick(draw, ('fix(sum): correct the sum', 'fix(sum): correct the sum', 'fix(sum): correct the sum’s part'))


def history(draw, repo, number, reached):
    # The 2 stated branches, with merges of 1 into the other, and then the branch that git has now. Gives its last commit.
    work = release = repo.commit(text(draw))
    old = work, release
    for _ in range(next(draw) % 4):
        old = rules.pick(draw, (old, (work, release)))
        step = next(draw) % 3
        if step == 0:
            work = repo.commit(text(draw), work)
        elif step == 1:
            release = repo.commit(text(draw), release)
        else:
            release = repo.commit('Merge branch dev into main', release, work)
    side, kind = rules.pick(draw, ((work, 'the work branch'), (release, 'the release branch')))
    if number == 4:
        side, kind = repo.commit('Merge branch dev into main', release, work), 'the release branch'
        release = side
    if number == 6:
        work = repo.commit(text(draw), work)
        old = work, release
        work = side = repo.commit('Correct the sum', work)
        kind = 'the work branch'
    count = {4: 2, 5: 0, 7: 2}.get(number, next(draw) % 4)
    for _ in range(count):
        side = repo.commit(text(draw), side)
    reached += ['a branch from %s' % kind] * (count > 0) + ['a branch with no commit of its own'] * (count == 0)
    return side, (work, release), old


def placed(draw, repo, last, old, stated, reached):
    # The references of the 2 branches. The one of the server can be behind the local one, and each can be absent.
    for name, now, before in zip(NAMES, last, old):
        kind = stated or rules.pick(draw, ('local', 'server', 'both', 'both', 'none'))
        if kind in ('server', 'both'):
            repo.ref('origin/' + name, before)
        if kind in ('local', 'both'):
            repo.ref(name, now)
        reached.append('a branch with the reference: ' + kind)


def own(repo, head, reached):
    refs = [next((repo.refs[one] for one in ('origin/' + name, name) if one in repo.refs), None) for name in NAMES]
    refs = [one for one in refs if one is not None]
    mine = repo.commits[head][2] - set().union(*(repo.commits[one][2] for one in refs)) if refs else set()
    reached += ['a repository with no reference of the 2 branches'] * (not refs)
    return mine or {head}


def project(draw, number):
    files, reached = {'.toolchain/project.toml': SETTINGS}, []
    kind = KINDS.get(number, 'commits')
    repo, more, env, checked = Repository(), [], {}, []
    if kind != 'no commit':
        head, last, old = history(draw, repo, number, reached)
        placed(draw, repo, last, old, PLACES.get(number), reached)
        repo.ref('topic', head)
        checked = own(repo, head, reached)
        if number == 7 or number > 7 and next(draw) % 4 == 0:
            start = head - 1 if number == 7 else rules.pick(draw, sorted(repo.commits[head][2]))
            repo.ref('start', start)
            checked = repo.commits[head][2] - repo.commits[start][2]
            more = ['--commits', 'start..HEAD']
            reached.append('a stated range')
    if kind == 'no git':
        env, checked = {'PATH': ''}, []
    if kind == 'an outer repository':
        files, more, checked = {'inner/.toolchain/project.toml': SETTINGS}, ['--root', '{root}/inner'], []
    reached += ['a project with %s' % kind] * (kind != 'commits')
    found = ['%s: %s' % (repo.commits[one][0][:7], fault) for one in sorted(checked, reverse=True)
             for fault in line_rule.wanted(repo.commits[one][1], STATED)]
    reached += ['more than 1 commit'] * (len(checked) > 1)
    reached += ['a message with a body'] * any('\n' in repo.commits[one][1] for one in checked)
    reached += ['a character that is not ASCII'] * any('U+2019' in one for one in found)
    reached.append('a project with %s' % ('faults' if found else 'no fault'))
    return {**files, **repo.files}, checks.reported(found, len(checked), 'commits'), reached, more, env


if __name__ == '__main__':
    checks.main('commits', project, CUTS, 10)
