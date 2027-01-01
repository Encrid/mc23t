# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""git asks git about the repository of a project.

TAG         The tag of a release: v1.2.3, or part-v1.2.3 for 1 part.
repository  False for a folder inside a repository of something else, such as
            a small project in a build folder. False with no git too. It
            starts no program, since each check asks.
answer      Each question to git goes through here. If git ends with a status
            that is not in `fine`, the tool stops. With another one than 0 it
            is None: git has no such thing. The name of a file has any letters,
            so a question for files asks for -z.
commit_named
            The full name of a commit, or None.
base        The last commit that HEAD shares with the branch on the server,
            or with the branch here if the server has none.
held        The bytes of a file in a commit, or None if the commit lacks it.
changed_files
            The files that differ between a commit and the folder, also the new
            ones that git does not hold yet. With `to`, those of 2 commits.
            A file that moved has 2 names, and a user of the old one can stay.
            By itself, git gives only the new one.
"""
import re
import shutil
import subprocess
from pathlib import Path

from core.report import die

TAG = re.compile(r'(?:([a-z0-9_]+)-)?v\d+\.\d+\.\d+')


def repository(root):
    return bool(shutil.which('git')) and (Path(root) / '.git').exists()


def answer(root, *words, fine=(0,)):
    done = subprocess.run(['git', '-C', str(root), *words], capture_output=True)
    if done.returncode not in fine:
        die('git %s fails in %s: %s' % (' '.join(words), Path(root).as_posix(),
                                        done.stderr.decode('utf-8', 'replace').strip()))
    return None if done.returncode else done.stdout


def need_quiet(root, *words):
    said = answer(root, *words)
    if said:
        die('git %s says in %s: %s' % (' '.join(words), Path(root).as_posix(), said.decode('utf-8', 'replace').strip()))


def one_line(found):
    return found and found.decode('utf-8', 'replace').strip()


def paths_in(found):
    return [path for path in (found or b'').decode('utf-8', 'surrogateescape').split('\0') if path]


def commit_named(root, name):
    return one_line(answer(root, 'rev-parse', '--verify', '-q', name + '^{commit}', fine=(0, 1)))


def base(root, branch):
    names = ('origin/' + branch, branch) if commit_named(root, 'HEAD') else ()
    shared = (one_line(answer(root, 'merge-base', 'HEAD', name, fine=(0, 1))) for name in names
              if commit_named(root, name))
    return next((one for one in shared if one), None)


def held(root, commit, path):
    there = answer(root, 'ls-tree', '-z', commit, '--', path)
    return answer(root, 'show', '%s:%s' % (commit, path)) if there else None


def changed_files(root, since, to=None):
    span = '%s...%s' % (since, to) if to else since
    new = answer(root, 'ls-files', '-z', '-o', '--exclude-standard') if not to else b''
    return [*paths_in(answer(root, 'diff', '--name-only', '--no-renames', '-z', span)), *paths_in(new)]
