# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""new_project: a new project passes each command at once, in each language and
in a mix of them.

The rule makes a project of all languages in a drawn order, 1 of each language
with a namespace, and 1 of a drawn language alone. Then it runs the commands
that work on a project, as a person does who changed nothing. git must show no
file after the build and at the end, since the outputs are no part of the
project. refused_projects has the rule about what `new` must refuse.

HIDES     The name of this project changes only what its sources mean. So the
          commands that read them are enough.
ALONE     It proves only that its language needs no tool of another one.
COMMANDS  Each one ends with 0. The first commit comes after fetch.
owned     Each file or folder beside the outputs is one of the names that `new`
          refuses. So a new file of the tools cannot meet a program.
noticed   A file of the project needs the notice of the project, and project.py
          needs that of my_toolchain.
passed    Only the mix has a commit. The outputs of each project have the same
          names, so 1 project shows what git tells of them.
branched  A project can lose its package, and then it has no releases. `pin`
          writes its workflows again, with 1 branch.
NEEDS     A run with a planted fault needs only the project with its claim, and
          of the commands only these.
fewer     The check takes half of the time, and it grows with each language. 2
          languages show each fault of a mix. The fault of the check is in the
          first source of CHANGED, so there this language is enough. The build
          stops only if 2 programs have the same ending, so it has all of them.
"""

from projects.claims import claim
from projects.drawn_repository import repository
from projects.put_files import put_folder, put_text
from setup.drawn_options import (ADDRESS, HARD, LICENSES, SPACED, drawn_kit, drawn_languages, drawn_options,
                                 longest_name, told)
from setup.git_repository import GIT, git_done, need_git

ALL, HIDDEN, ONE = 'all languages', 'a name that hides one of .NET', '1 language'
PASSES, MADE = 'a new project of %s passes %s', 'new makes a project'
TEXTS = 'the rule draws from each license'
PROGRAMS, CASES = ('each language of a mix gets its ' + one for one in ('program', 'cases'))
SOURCE, TOOL_FILE = 'a source has the notice of the project', 'project.py keeps its notice'
CLEAN, NO_NAME = 'git shows no file after a command', 'no program can have a name of the tools'
BRANCHES = 'pin writes the branches of a project, each 1 time'
COMMANDS = (('build',), ('check',), ('test',), ('test', '--break'), ('pack',), ('clean',), ('distclean',))
HIDES, ALONE = COMMANDS[:3], (('test',),)
NEEDS = {PROGRAMS: (('build',),), CASES: (('test',),), CLEAN: (('build',),), NO_NAME: (('test',), ('pack',))}
CHANGED = 'c'
CLAIMS = (PROGRAMS, CASES, SOURCE, TOOL_FILE, CLEAN, NO_NAME, BRANCHES, GIT, MADE, TEXTS, SPACED,
          *(PASSES % (kind, one) for kind, commands in ((ALL, COMMANDS), (HIDDEN, HIDES), (ONE, ALONE))
            for one in dict.fromkeys(('fetch', *(words[0] for words in commands)))))
FAULTS = {
    'a mix gets only the program of the first language': (
        'setup/new.py', '    for language in languages:', '    for language in languages[:1]:', PROGRAMS),
    'each program of a mix has the name of the project': (
        'setup/new.py', "name += '_' + language if texts else ''", 'pass', PASSES % (ALL, 'build')),
    'the case of a language takes the place of another one': (
        'setup/new.py', "(language if texts else 'main')", "'main'", CASES),
    'the namespace of a program is the bare name': (
        'setup/csharp/first_files.py', '{title}Program;', '{title};', PASSES % (HIDDEN, 'build')),
    'the first source of a language breaks a rule of the guide': (
        'setup/c/first_files.py', 'int main(void)', 'int main()', PASSES % (ALL, 'check')),
    'git gets the outputs': (
        'setup/new.py', "('.gitattributes', '.gitignore')", "('.gitattributes',)", CLEAN),
    'a name of the tools is not in the list': (
        'building/build_graph.py', "'cases', 'failed'", "'failed'", NO_NAME),
    'no file is asked for its notice': (
        'checks/project/license.py', 'if path not in given else None', 'and None', SOURCE),
    'a file of the tools is not compared': (
        'checks/project/given_files.py', "errors='replace') != text:", "errors='replace') == '':", TOOL_FILE),
    'a workflow names the only branch 2 times': (
        'checks/project/given_files.py', "', '.join(dict.fromkeys(branches_of(config).values()))",
        "', '.join(branches_of(config).values())", BRANCHES),
    'a project with no package keeps its work branch': (
        'core/settings.py', 'return named if released else', 'return named if True else', BRANCHES)}


def delivered(root):
    return {path.name.partition('.')[0] for path in (root / 'build').glob('*-*-*/*') if path.is_file()}


def owned(world, kit, root, wanted):
    said = kit.run(world.place, 'new', str(world.place / 'refused'), *told([
        ('--repository', ADDRESS % 'obj'), ('--holder', 'A'), ('--license', LICENSES[0]), ('--language', 'c')]))
    names = set(said.text.rpartition(': ')[2].split())
    for path in (one for form in ('*-*-*/*', '*-*-*/scratch/*') for one in (root / 'build').glob(form)):
        claim(path.name in names or path.name.partition('.')[0] in wanted,
              '%s: they make %s' % (NO_NAME, path.relative_to(root).as_posix()))


def noticed(world, root, source):
    theirs = (world.tools.home / 'project.py').read_text(encoding='utf-8').splitlines()[:3]
    words = [line.lstrip('# ') for line in theirs if line.strip('# ')]
    for path, check, why in ((source, 'license', SOURCE),
                             ('project.py', 'given_files', TOOL_FILE)):
        text = (root / path).read_text(encoding='utf-8')
        mine = [line for line in text.splitlines()[:5] if 'SPDX-' in line]
        changed = text
        for line, word in zip(mine, words if path == source else ['SPDX-FileCopyrightText: 2026 A', LICENSES[1]]):
            changed = changed.replace(line, line[:line.index('SPDX-')] + word, 1)
        put_text(root / path, changed)
        said = world.run(root, 'check', '--only', check)
        claim(said.status and path in said.text, '%s: another one is no fault: %s' % (why, said.text))
        put_text(root / path, text)


def branched(kit, root):
    settings, flow = root / '.toolchain' / 'project.toml', root / '.github' / 'workflows' / 'warm.yml'
    whole = settings.read_text(encoding='utf-8')
    for text, names in ((whole, 'dev, main'), (whole.partition('[package]')[0], 'main')):
        put_text(settings, text)
        said, there = kit.run(root, 'pin'), flow.read_text(encoding='utf-8')
        claim(said.status == 0 and '    branches: [%s]\n' % names in there, '%s: not %s: %s: %s' % (
            BRANCHES, names, there, said.text))


def passed(world, kit, root, name, languages, commands, kind):
    put_folder(world.warm, root / 'build' / 'zig-cache')
    repository(root)
    wanted = {name, *('%s_%s' % (name, one) for one in languages[1:])}
    mix = ' and '.join(languages)
    for words in (('fetch', '--tests'), *commands):
        said = world.run(root, *words)
        claim(said.status == 0, '%s: %s ends with %d for %s: %s' % (
            PASSES % (kind, words[0]), ' '.join(words), said.status, mix, said.text[-3000:]))
        if words[0] == 'fetch' and kind == ALL:
            need_git(root, 'add', '-A')
            need_git(root, '-c', 'core.hooksPath=none', 'commit', '-q', '-m', 'feat(app): add the first programs')
        if kind == ALL and words in (('build',), *commands[-1:]):
            left = git_done(root, 'status', '--porcelain')
            claim(not left, '%s: after %s of %s: %s' % (CLEAN, words[0], mix, left[:2000]))
        if words == ('build',):
            lost = wanted - delivered(root)
            claim(not lost, '%s: not %s of %s' % (PROGRAMS, ' '.join(sorted(lost)), mix))
        if words == ('test',):
            groups = {line.partition(':')[0] for line in said.lines() if ' as written' in line and ' cases: ' in line}
            claim(groups == {'main', *languages[1:]}, '%s: %s has only %s: %s' % (
                CASES, mix, ' '.join(sorted(groups)), said.text))
        if words == ('pack',):
            owned(world, kit, root, wanted)


def needed(world, kind):
    commands = {ALL: COMMANDS, HIDDEN: HIDES, ONE: ALONE}[kind]
    return NEEDS.get(world.aimed, [words for words in commands if world.aimed in ('', PASSES % (kind, words[0]))])


def fewer(world, languages):
    whole = world.aimed in ('', PASSES % (ALL, 'build'))
    return languages if whole else [CHANGED] if world.aimed == PASSES % (ALL, 'check') else languages[:2]


def aimed_kind(claimed):
    return next((kind for kind in (HIDDEN, ONE) if claimed.startswith(PASSES % (kind, ''))),
                ONE if claimed == BRANCHES else ALL)


def holds(draw, world):
    texts = list((world.tools.home / 'src/code/checks/project/licenses').iterdir())
    claim(len(texts) == len(LICENSES), '%s: the tools have %d, and it has %d' % (TEXTS, len(texts), len(LICENSES)))
    kit, (languages, hidden) = drawn_kit(draw, world), drawn_languages(draw, world)
    alone = draw.pick([one for one in languages if one not in hidden])
    rows = [fewer(world, languages), *([one] for one in hidden), [alone]]
    names, licenses = [longest_name(draw), *(HARD for _ in rows[1:])], draw.order(LICENSES)
    for at, (mine, name) in enumerate(zip(rows, names)):
        options = drawn_options(draw, name, licenses[at % 2], mine, at == 0)
        kind = ALL if at == 0 else HIDDEN if at < len(rows) - 1 else ONE
        lent = at == licenses.index(LICENSES[1])
        if world.aimed and not (lent if world.aimed in (SOURCE, TOOL_FILE) else kind == aimed_kind(world.aimed)):
            continue
        root = world.place / ('project%d' % at)
        said = kit.run(world.place, 'new', str(root), *told(options))
        claim(said.status == 0, '%s: not of %s: %s' % (MADE, ' and '.join(mine), said.text))
        passed(world, kit, root, name, mine, needed(world, kind), kind)
        if kind == ONE and world.aimed in ('', BRANCHES):
            branched(kit, root)
        if lent:
            noticed(world, root, 'src/' + min(one.name for one in (root / 'src').iterdir()))
    return repr([rows, names])
