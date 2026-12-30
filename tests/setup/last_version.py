# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""last_version: my_toolchain passes its own checks, and its last version can
build, check and test the next one.

The next version is the state of this folder. The last version is the commit
where the branch left the main branch, or the first parent of a commit on the
main branch. So nobody writes a number by hand. With no such commit the rule is
broken, since nothing was compared.

last_commit   Asks git in this folder, and changes nothing there.
written_last  The files of that commit, and the place of the store. Its own
              project.py starts it.
next_files    A fault stands in the copy of the tools, so these files come from
              the copy if it has them.
SMALL         1 rule of the next version. All of them would take minutes, and
              each of them starts in the same way. In the guard of Windows, a
              rule cannot start a different one, since it can make no link to a
              folder. So ADDED, a case of 1 line, takes its place there.
holds         A run with a planted fault needs only the part with its claim.
moved_stop    A check whose own files have a new place must stop. Else it reads
              nothing and passes. The rule draws the name of that place, and
              the word that ADDED prints.
"""
import io
import platform
import shutil
import subprocess
import sys
import tarfile

from core.folders import HERE
from projects.claims import claim
from projects.tools import CODE, Tools
from setup.git_repository import GIT, fresh_variables, git_done, git_run

LINUX = platform.system() != 'Windows'
RUNS, SMALL = 'the last version runs %s on the next one', 'only an author who signed'
NAMED = 'the last version runs a case of the next one'
ADDED = '''[[case]]
name = "%s"
run = ["{python}", "-c", "print('%s')"]
process = "status"
claims = { status = 0, line = ["%s"] }
false = { run = ["{python}", "-c", "print('no word')"], breaks = "line" }
'''
COMMANDS = (('fetch',), ('build',), ('check',), ('test', '-k', SMALL if LINUX else NAMED))
LAST = 'the repository has the last version'
OTHER, MOVED = 'this version checks a version that is not itself', 'the tools stop if their own files moved'
CLAIMS = (*(RUNS % words[0] for words in COMMANDS), LAST, OTHER, MOVED, GIT)
MAIN = 'origin/main'
LOCAL = '[toolchain]\nstore = "%s"\n'
FAULTS = {
    'the tools know only their own folder': (
        'core/folders.py', 'return (Path(root) / DEFAULTS.relative_to(HERE)).is_file()',
        'return Path(root).resolve() == HERE', OTHER),
    'no artifact compiles the runtime of C#': (
        '../../.toolchain/config/csharp.toml', 'cs", "src/code/*/runtime/csharp/*.cs"]', 'cs"]', RUNS % 'check'),
    'the settings have a word that the last version does not know': (
        '../../.toolchain/project.toml', '\ntimeout = ', '\nword_of_the_next_version = 1\ntimeout = ', RUNS % 'fetch'),
    'a pattern with no file is no fault': (
        'core/files.py', 'if HERE == Path(root).resolve() else []', 'if False else []', MOVED)}


def last_commit():
    passes, said = git_run(HERE, 'merge-base', 'HEAD', MAIN)
    claim(passes, '%s: %s has no common commit with this one: %s' % (LAST, MAIN, said))
    commit = said.strip()
    if commit == git_done(HERE, 'rev-parse', 'HEAD'):
        passes, said = git_run(HERE, 'rev-parse', '--verify', 'HEAD^')
        claim(passes, '%s: the commit has no parent: %s' % (LAST, said))
        commit = said.strip()
    return commit


def written_last(world, commit):
    place = world.place / 'last'
    packed = subprocess.run(['git', '-C', str(HERE), 'archive', commit], stdin=subprocess.DEVNULL, capture_output=True)
    claim(packed.returncode == 0, '%s: git gives no files of %s' % (LAST, commit))
    with tarfile.open(fileobj=io.BytesIO(packed.stdout)) as archive:
        archive.extractall(place, filter='data')
    claim((place / CODE / 'toolchain.toml').is_file(), '%s: %s has no my_toolchain of this form' % (LAST, commit))
    settings = place / '.toolchain' / 'config' / 'toolchain.local.toml'
    settings.write_text(LOCAL % world.tools.store.as_posix(), encoding='utf-8')
    return place


def next_files(world, name):
    place = world.place / name
    for path in git_done(HERE, 'ls-files', '-z', '-co', '--exclude-standard').split('\0'):
        source = next((home / path for home in (world.tools.home, HERE) if (home / path).is_file()), None)
        if path and source:
            (place / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, place / path)
    git_done(place, 'init', '-q')
    git_done(place, 'add', '-A')
    return place


def last_runs(world, last, root, word):
    env = {**fresh_variables(), **dict.fromkeys(('MC23T_LOCKS', 'MC23T_MACHINE'), str(world.tools.store))}
    for words in COMMANDS:
        if words[-1] == NAMED:
            (root / 'tests' / 'cases' / 'added.toml').write_text(ADDED % (NAMED, word, word), encoding='utf-8')
        done = subprocess.run([sys.executable, str(last / 'project.py'), *words, '--root', str(root)], cwd=last,
                              env=env, stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8',
                              errors='replace')
        claim(done.returncode == 0, '%s: it ends with %d: %s' % (
            RUNS % words[0], done.returncode, (done.stdout + done.stderr)[-3000:]))
        print('%s: %s' % (words[0], done.stdout.strip().rpartition('\n')[2]))


def moved_stop(world, word):
    root = next_files(world, 'moved')
    (root / 'tests' / 'cases').rename(root / 'tests' / word)
    said = Tools(world.tools.store, root).run(root, 'case_files')
    claim(said.status != 0 and 'names no file of the toolchain' in said.text, '%s: it ends with %d: %s' % (
        MOVED, said.status, said.text[-2000:]))


def checked_other(world, root):
    said = world.run(root, 'check')
    claim(said.status == 0, '%s: it ends with %d: %s' % (OTHER, said.status, said.text[-3000:]))


def holds(draw, world):
    commit, moved, printed = last_commit(), 'other_%s' % draw.word(), draw.word()
    last, root = written_last(world, commit), next_files(world, 'next')
    for name, part in ((MOVED, lambda: moved_stop(world, moved)), (OTHER, lambda: checked_other(world, root)),
                       ('', lambda: last_runs(world, last, root, printed))):
        if world.aimed in ('', name) or not name and world.aimed not in (MOVED, OTHER):
            part()
    print('the last version is %s, and test ran: %s' % (commit, COMMANDS[-1][-1]))
    return repr([commit, moved, printed])
