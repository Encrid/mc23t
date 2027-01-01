# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""last_version: my_toolchain passes its own checks, and its last version can
build, check and test the next one.

The next version is the state of this folder. The last version is the commit
where the branch left the main branch. So nobody writes a number by hand. CI
merges a pull request into the main branch before a run, so there it is the
head of the main branch. With no such commit the rule is broken, since nothing
was compared.

last_commit   Asks git in a repository, and changes nothing there. A parent is no
              version: after a rebase it is a commit of the same pull request,
              and no run tested it alone.
SAME          On the main branch itself, a folder with no change is the last
              version. The commands still run, and the rule says that they
              prove no change.
written_last  The files of that commit, and the place of the store. Its own
              project.py starts it.
before        A planted fault stands only in the files of this version. So for the
              claims OF_LAST, this version is the last one too. It is the main
              branch of a repository of its own, and the branch there has 1
              commit more.
SMALL         1 rule of the next version. All of them would take minutes, and
              each of them starts in the same way. In the guard of Windows, a
              rule cannot start a different one, since it can make no link to a
              folder. So ADDED, a case of 1 line, takes its place there.
TOLD          A last version that runs no case can end well too. So the output must
              have the name of the case, and say that it ended as written.
COMMANDS      No drawn input changes what fetch, build and check do. So 1 of 2
              seeds runs the check, and the other one the build and a case. A
              run with a planted fault needs only the command of its claim,
              and of the check only the part that reads what the fault changes.
holds         Draws the word that ADDED prints.
"""
import io
import platform
import subprocess
import sys
import tarfile

from core.any_place import version
from core.folders import HERE
from projects.claims import claim
from projects.put_files import put_text
from projects.tools import CODE
from setup.git_repository import GIT, fresh_variables, git_done, git_run, need_git

LINUX = platform.system() != 'Windows'
RUNS = 'the last version runs %s on the next one'
SMALL = 'only an author who signed the agreement passes, and each one who signed does'
NAMED = 'the last version runs a case of the next one'
ADDED = '''[[case]]
name = "%s"
run = ["{python}", "-c", "print('%s')"]
process = "status"
cost = [1, 1]
claims = { status = 0, line = ["%s"] }
false = { run = ["{python}", "-c", "print('no word')"], breaks = "line" }
'''
FETCH, BUILD, CHECK = ('fetch',), ('build',), ('check',)
TEST = 'test', '-k', SMALL if LINUX else NAMED
COMMANDS = (FETCH, BUILD, TEST), (FETCH, CHECK)
LAST, TOLD = 'the repository has the last version', 'the last version tells how the case of the next one ended'
OF_LAST = LAST, TOLD
NEEDS = {RUNS % 'fetch': (FETCH,), RUNS % 'build': (FETCH, BUILD), RUNS % 'test': (FETCH, TEST), LAST: (),
         RUNS % 'check': (FETCH, (*CHECK, '--only', 'code_in_trees')), TOLD: (FETCH, TEST)}
CLAIMS = (*(RUNS % words[0] for words in (FETCH, BUILD, CHECK, TEST)), *OF_LAST, GIT)
MAIN = 'origin/main'
SAME = 'this state is the last version itself, so this run proves no change'
LOCAL = '[toolchain]\nstore = "%s"\n'
FAULTS = {
    'no artifact compiles 1 file of the code': (
        '../../.toolchain/config/c.toml', 'windows_x86_64_*.c', 'windows_x86_64_m*.c', RUNS % 'check'),
    'the settings have a word that the last version does not know': (
        '../../.toolchain/project.toml', '\ntimeout = ', '\nword_of_the_next_version = 1\ntimeout = ', RUNS % 'fetch'),
    'the compiler refuses an artifact that is for the user': (
        '../../.toolchain/config/c.toml', 'name = "windows_memory"\nkind = "archive"\ntest = true\n',
        'name = "windows_memory"\nkind = "archive"\nflags = ["--no-such-flag"]\n', RUNS % 'build'),
    'the settings name a folder with no case': (
        '../../.toolchain/project.toml', '\ntimeout = ', '\ncases = "tests/projects"\ntimeout = ', RUNS % 'test'),
    'git leaves a file of the last version out': (
        '../../.gitattributes', '*.patch -text\n', '*.patch -text\nsrc/code/toolchain.toml export-ignore\n', LAST),
    'the last version runs no case, and ends well': (
        'testing/test.py', 'groups = groups if args.broken else seeds_added(values, groups, args.seeds)', 'groups = []',
        TOLD)}


def before(world):
    root = version(world, 'before')
    need_git(root, 'commit', '-q', '-m', 'the last version')
    need_git(root, 'update-ref', 'refs/remotes/' + MAIN, 'HEAD')
    need_git(root, 'commit', '-q', '--allow-empty', '-m', 'the next version')
    return root


def last_commit(root):
    passes, said = git_run(root, 'merge-base', 'HEAD', MAIN)
    claim(passes, '%s: %s has no common commit with this one: %s' % (LAST, MAIN, said))
    return said.strip()


def same_state(root, commit):
    return commit == git_done(root, 'rev-parse', 'HEAD') and not git_done(root, 'status', '--porcelain')


def written_last(world, root, commit):
    place = world.place / 'last'
    packed = subprocess.run(['git', '-C', str(root), 'archive', commit], stdin=subprocess.DEVNULL, capture_output=True)
    claim(packed.returncode == 0, '%s: git gives no files of %s' % (LAST, commit))
    with tarfile.open(fileobj=io.BytesIO(packed.stdout)) as archive:
        archive.extractall(place, filter='data')
    claim((place / CODE / 'toolchain.toml').is_file(), '%s: %s has no my_toolchain of this form' % (LAST, commit))
    settings = place / '.toolchain' / 'config' / 'toolchain.local.toml'
    put_text(settings, LOCAL % world.tools.store.as_posix())
    return place


def last_runs(world, last, root, commands, word):
    env = {**fresh_variables(), **dict.fromkeys(('MC23T_LOCKS', 'MC23T_MACHINE'), str(world.tools.store))}
    for words in commands:
        if words[-1] == NAMED:
            put_text(root / 'tests' / 'cases' / 'added.toml', ADDED % (NAMED, word, word))
        done = subprocess.run([sys.executable, str(last / 'project.py'), *words, '--root', str(root)], cwd=last,
                              env=env, stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8',
                              errors='replace')
        claim(done.returncode == 0, '%s: it ends with %d: %s' % (
            RUNS % words[0], done.returncode, (done.stdout + done.stderr)[-3000:]))
        claim(words != TEST or words[-1] + ': as written' in done.stdout.splitlines(), '%s: %s' % (
            TOLD, done.stdout[-3000:]))
        print('%s: %s' % (words[0], done.stdout.strip().rpartition('\n')[2]))


def holds(draw, world):
    root, printed = before(world) if world.aimed in OF_LAST else HERE, draw.word()
    commit = last_commit(root)
    commands = NEEDS[world.aimed] if world.aimed else COMMANDS[int(draw.seed) % 2]
    last_runs(world, written_last(world, root, commit), version(world, 'next'), commands, printed)
    print('the last version is %s, and it ran: %s' % (commit, ', '.join(' '.join(words) for words in commands)))
    if same_state(root, commit):
        print(SAME)
    return repr([commit, printed])
