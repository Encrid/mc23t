# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""own_files: a command changes only the files that it says it makes. It never
writes to the tools, or to the folder of the user.

The rule runs some commands on a project in git, with an empty folder in place of
the folder of the user. After each one, the files of the project are as before,
the folder of the user is empty, and the hooks of a person are as the person
wrote them. The guard of the rules stops a write to the tools or to another
place, and the command then ends with an error.

COMMANDS  In the order in which a person runs them.
CHECK     1 check of our own, and 1 that starts the SDK of .NET.
HOMES     The names of the folder of the user on each system.
NOTE      An artifact whose file has the name of a file of the build. No command
          can take it for its own.
HOOK      A hook of the person. fetch writes only the ones that are not there.
"""
import subprocess

from projects.claims import claim
from projects.drawn_repository import repository
from projects.languages import LANGUAGES
from projects.put_files import put_text
from projects.small_projects import draw_project, files_of

USER = 'a command writes nothing into the folder of the user'
FAULTS = {
    'the SDK of .NET writes to the folder of the user': (
        'fetching/csharp/tool_values.py', '**dict.fromkeys(HOMES, str(home))', '**{}', USER),
    'a hook of a person is replaced': (
        'setup/git_hooks.py', "if hook.is_file() and MARK not in", "if hook.is_file() and MARK in",
        'the hook of a person stays'),
    'a build writes beside the sources': (
        'core/files.py', "    path.parent.mkdir(parents=True, exist_ok=True)\n    part =",
        "    path.parent.mkdir(parents=True, exist_ok=True)\n    open('kept.txt', 'w').close()\n    part =",
        'a command changes no file of a project')}
CLAIMS = ('the hook of a person stays', 'a command changes no file of a project',
          USER, 'an output with a folder of its own stays', 'git lists no settings of 1 machine')
LOCAL = '.toolchain/config/words.local.toml'
CHECK = 'check', '--only', 'stated_names', '--only', 'csharp_style'
COMMANDS = (('fetch',), ('build',), ('test',), ('test', '--break'), ('pack',), ('clean',), ('distclean',))
HOMES = ('HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'XDG_CACHE_HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME',
         'XDG_RUNTIME_DIR', 'XDG_STATE_HOME')
HOOK = '#!/bin/sh\nexit 0\n'
NOTE = """
[[artifact]]
name = "notes.txt"
kind = "file"
folder = "notes"
sources = ["readme.md"]
"""


def files_in(folder):
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in folder.rglob('*') if path.is_file()
            and path.relative_to(folder).parts[0] not in ('build', '.git')}


def holds(draw, world):
    project = draw_project(draw, languages=['csharp'] if world.aimed == USER else draw.some(LANGUAGES, 1)[:2])
    texts, home, wrong = files_of(project), world.place / 'home', []
    name = '.toolchain/config/artifacts.toml'
    root = world.folder('project', project.changed(more=((name, texts[name] + NOTE),
        (LOCAL, '[check.retired]\n%s = "%s"\n' % (
        draw.word(), draw.word())))))
    home.mkdir()
    repository(root)
    hook = root / '.git' / 'hooks' / draw.pick(('commit-msg', 'pre-push'))
    hook.parent.mkdir()
    put_text(hook, HOOK)
    before = files_in(root)
    listed = subprocess.run(['git', '-C', str(root), 'ls-files', '-co', '--exclude-standard'], check=True,
                            capture_output=True, encoding='utf-8').stdout.splitlines()
    chosen = [*COMMANDS[:2], CHECK, *sorted(draw.order(COMMANDS[2:])[:2], key=COMMANDS.index)]
    for words in chosen:
        world.need_good(root, *words, more=dict.fromkeys(HOMES, str(home)))
        after, more = files_in(root), [path.relative_to(home).as_posix() for path in home.rglob('*')]
        differ = sorted(one for one in {*before, *after} if before.get(one) != after.get(one))
        wrong += ['a command changes no file of a project: not %s: %s' % (' '.join(words), differ)] if differ else []
        if more:
            wrong.append('%s: not %s: %s' % (USER, ' '.join(words), sorted(more)[:5]))
        if words[0] in ('build', 'test'):
            notes = [path for path in (root / 'build').rglob('notes.txt') if path.parent.name == 'notes']
            wrong += [] if notes else ['an output with a folder of its own stays: not after %s' % ' '.join(words)]
    wrong += [] if set(listed) == {*before} - {LOCAL} else ['git lists no settings of 1 machine: %s' % listed]
    wrong += [] if hook.read_text(encoding='utf-8') == HOOK else ['the hook of a person stays: %s' % hook.name]
    claim(not wrong, *wrong)
    return repr((chosen, sorted(before)))
