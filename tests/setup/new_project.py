# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""new_project: a new project passes each command at once, in each language and
in a mix of them.

The rule makes a project of all languages in a drawn order, 1 of each language
with a namespace, and 1 of a drawn language alone. Then it runs the commands
that work on a project, as a person does who changed nothing. git must show no
file after the build and at the end, since the outputs are no part of the
project. What `new` cannot make well, it must refuse before it writes a file.

ALONE     The first projects run each command. The last one proves only that its
          language needs no tool of another one.
COMMANDS  Each one ends with 0. The first commit comes after fetch.
HARD      A language alone gets it. A namespace with only this name hides a
          class of .NET.
CLOSED    A proxy that nobody serves, so nothing reaches the network.
SHIPPED   The files of .NET that a program could name. The rule reads them, so
          a new version brings its new names.
LONGEST   The most characters of a name and of a holder. A line of a source
          must still have its place.
WRONG     The option, its value, and what the message says.
owned     Each file or folder beside the outputs is one of the names that `new`
          refuses. So a new file of the tools cannot meet a program.
noticed   A file of the project needs the notice of the project, and project.py
          needs that of my_toolchain.
needed    A run with a planted fault needs only the project with its claim, and
          the commands up to that claim.
kit       `new` writes the commit of the tools into the project. The folder of
          the tools has that name, as in the store.
"""
import shutil
import tomllib

from projects.claims import claim
from setup.git_repository import GIT, git_done

ALL, HIDDEN, ONE = 'all languages', 'a name that hides one of .NET', '1 language'
PASSES, REFUSED = 'a new project of %s passes %s', 'new refuses %s'
PROGRAMS, CASES = ('each language of a mix gets its ' + one for one in ('program', 'cases'))
SOURCE, TOOL_FILE = 'a source has the notice of the project', 'project.py keeps its notice'
CLEAN, NO_NAME = 'git shows no file after a command', 'no program can have a name of the tools'
COMMANDS = (('build',), ('check',), ('test',), ('test', '--break'), ('pack',), ('clean',), ('distclean',))
ALONE = (('test',),)
HARD, LONGEST = 'console', (40, 48)
CLOSED = 'http://127.0.0.1:9'
SHIPPED = ('dotnet/*/packs/Microsoft.NETCore.App.Ref/*/ref/*/*.dll', 'dotnet/*/shared/Microsoft.NETCore.App/*/*coreclr.*',
           'dotnet/*/shared/Microsoft.NETCore.App/*/System.Private.*.dll')
OFFLINE = 'new says that it needs the network, and writes no file'
LIBRARY = '%s refuses the name of a library of .NET'
LICENSES = ('AGPL-3.0-only', 'PolyForm-Noncommercial-1.0.0')
ADDRESS = 'https://github.com/someone/%s'
WRONG = (
    ('the name of an output of the tools', '--repository', ADDRESS % 'obj', 'obj'),
    ('the name of a file of a package', '--repository', ADDRESS % 'license', 'license'),
    ('a name that is too long', '--repository', ADDRESS % ('n' * (LONGEST[0] + 1)), 'at most 40 characters'),
    ('a name with a capital letter', '--repository', ADDRESS % 'Upper', 'snake_case'),
    ('a holder that ends a comment', '--holder', 'A */ B', 'A */ B'),
    ('a holder that is not in ASCII', '--holder', 'Jos\xe9', 'ASCII'),
    ('a holder that is too long', '--holder', 'n' * (LONGEST[1] + 1), '48 characters'),
    ('a license with no text', '--license', 'nothing', 'nothing'))
CLAIMS = (PROGRAMS, CASES, SOURCE, TOOL_FILE, CLEAN, NO_NAME, GIT, *(REFUSED % why for why, *_ in WRONG),
          REFUSED % 'a language that comes 2 times', REFUSED % 'a folder with a file', OFFLINE,
          'new makes a project',
          *(LIBRARY % one for one in ('new', 'build')), 'the rule draws from each license', 'a language has a namespace, and one has none',
          *(PASSES % (kind, one) for kind in (ALL, HIDDEN, ONE) for one in dict.fromkeys(
              ('fetch', *(words[0] for words in COMMANDS)))))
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
    'a name can be that of an output of the tools': (
        'setup/new.py', 'if named.group(1) in TAKEN + PACKED:', 'if False:',
        REFUSED % 'the name of an output of the tools'),
    'a name can have any length': (
        'setup/new.py', '{0,39}', '{0,99}', REFUSED % 'a name that is too long'),
    'a name of the tools is not in the list': (
        'building/build_graph.py', "'cases', 'failed'", "'failed'", NO_NAME),
    'no file is asked for its notice': (
        'checks/project/license.py', 'if path not in given else None', 'and None', SOURCE),
    'a file of the tools is not compared': (
        'checks/project/given_files.py', "errors='replace') != text:", "errors='replace') == '':", TOOL_FILE),
    'a holder can have any text': (
        'setup/new.py', 'if not HOLDER.fullmatch(args.holder):', 'if False:', REFUSED % 'a holder that ends a comment'),
    'a language can come 2 times': (
        'setup/new.py', '    if twice:', '    if False:', REFUSED % 'a language that comes 2 times'),
    'new asks no language for its libraries': (
        'setup/new.py', '        name_free(config, language, name)\n', '', LIBRARY % 'new'),
    'a library of .NET counts only in its own letters': (
        'fetching/csharp/tool_values.py', 'path.stem.lower()', 'path.stem', LIBRARY % 'build'),
    'the build asks no language for its libraries': (
        'building/build_graph.py', '            name_free(config, language, output.stem)\n', '            continue\n',
        LIBRARY % 'build'),
    'a server that does not answer is a crash': (
        'fetching/download.py', '    except (OSError, http.client.HTTPException):', '    except ValueError:', OFFLINE),
    'new writes into a folder with files': (
        'setup/new.py', 'if args.folder.exists() and any(args.folder.iterdir()):', 'if False:',
        REFUSED % 'a folder with a file')}
SIGNS = ".,'\"&()@<>{}/%$#-"


def told(options):
    return [word for pair in options for word in pair]


def refused(world, kit, first, options):
    place = world.place / 'refused'
    rows = [(why, said, [(option, value) if one[0] == option else one for one in options])
            for why, option, value, said in WRONG]
    rows.append(('a language that comes 2 times', first, [*options, ('--language', first)]))
    for why, words, given in rows:
        said = kit.run(world.place, 'new', str(place), *told(given))
        claim(said.status and words in said.text and 'Traceback' not in said.text and not place.exists(),
              '%s: it takes it, or does not say why not: %s' % (REFUSED % why, said.text))
    place.mkdir()
    (place / 'mine.txt').write_text('mine', encoding='utf-8')
    said = kit.run(world.place, 'new', str(place), *told(options))
    claim(said.status and [one.name for one in place.iterdir()] == ['mine.txt'],
          '%s: %s' % (REFUSED % 'a folder with a file', said.text))


def offline(world, kit, options):
    place, closed = world.place / 'offline', {'C23_STORE': str(world.place / 'empty'), 'https_proxy': CLOSED}
    said = kit.run(world.place, 'new', str(place), *told(options), more=closed)
    claim(said.status and 'has the network' in said.text and 'Traceback' not in said.text and not place.exists(),
          '%s: %s' % (OFFLINE, said.text))


def libraries_refused(draw, world, kit, root, options):
    names = {path.stem.removeprefix('lib') for one in SHIPPED for path in world.tools.store.glob(one)}
    plain = sorted({name.lower() for name in names if '.' not in name})
    claim({'system', 'coreclr'} < set(plain), '%s: the rule finds only %s' % (LIBRARY % 'new', plain))
    place, name = world.place / 'library', draw.pick(plain)
    said = kit.run(world.place, 'new', str(place), *told([('--repository', ADDRESS % name), *options[1:]]))
    wrong = [] if said.status and 'have a file with the name ' + name in said.text and not place.exists() else [
        '%s: not %s: %s' % (LIBRARY % 'new', name, said.text)]
    settings, name = root / '.toolchain' / 'config' / 'artifacts.toml', draw.pick(
        sorted(name for name in names if name != name.lower()))
    name = draw.pick((name, name.lower()))
    text = settings.read_text(encoding='utf-8')
    settings.write_text(text.replace('"%s"' % HARD, '"%s"' % name), encoding='utf-8', newline='\n')
    said = world.run(root, 'build')
    settings.write_text(text, encoding='utf-8', newline='\n')
    wrong += [] if said.status and 'have a file with the name ' + name in said.text else [
        '%s: not %s: %s' % (LIBRARY % 'build', name, said.text)]
    claim(not wrong, *wrong)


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
        (root / path).write_text(changed, encoding='utf-8', newline='\n')
        said = world.run(root, 'check', '--only', check)
        claim(said.status and path in said.text, '%s: another one is no fault: %s' % (why, said.text))
        (root / path).write_text(text, encoding='utf-8', newline='\n')


def passed(world, kit, root, name, languages, commands, kind):
    shutil.copytree(world.warm, root / 'build' / 'zig-cache')
    git_done(root, 'init', '-q', '-b', 'main')
    wanted = {name, *('%s_%s' % (name, one) for one in languages[1:])}
    mix = ' and '.join(languages)
    for words in (('fetch', '--tests'), *commands):
        said = world.run(root, *words)
        claim(said.status == 0, '%s: %s ends with %d for %s: %s' % (
            PASSES % (kind, words[0]), ' '.join(words), said.status, mix, said.text[-3000:]))
        if words[0] == 'fetch':
            git_done(root, 'add', '-A')
            git_done(root, '-c', 'core.hooksPath=none', 'commit', '-q', '-m', 'feat(app): add the first programs')
        if words in (('build',), *commands[-1:]):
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


def needed(world, kind, commands):
    ends = {PROGRAMS: 'build', CASES: 'test', CLEAN: 'build', NO_NAME: 'pack',
            **{PASSES % (kind, words[0]): words[0] for words in commands}}
    names = [words[0] for words in commands]
    return commands[:names.index(ends[world.aimed]) + 1] if world.aimed in ends else () if world.aimed else commands


def aimed_kind(claimed):
    hidden = (OFFLINE, LIBRARY % 'new', LIBRARY % 'build')
    return next((kind for kind in (HIDDEN, ONE) if claimed.startswith(PASSES % (kind, '')) or
                 kind == HIDDEN and claimed in hidden), ALL)


def holds(draw, world):
    table = tomllib.loads((world.tools.home / 'src' / 'code' / 'toolchain.toml').read_text(encoding='utf-8'))
    languages = draw.order(name for name, row in table['languages'].items() if 'first_files' not in row['lacks'])
    texts = list((world.tools.home / 'src/code/checks/project/licenses').iterdir())
    claim(len(texts) == len(LICENSES), 'the rule draws from each license: the tools have %d, and it has %d' % (
        len(texts), len(LICENSES)))
    kit = world.tools.copied(world.place / ('%040x' % draw.number()))
    sources = {one: (world.tools.home / 'src' / 'code' / 'setup' / one / 'first_files.py').read_text(encoding='utf-8')
               for one in languages}
    hidden = [one for one in languages if '{title}' in sources[one]]
    claim(hidden and len(languages) > len(hidden), 'a language has a namespace, and one has none: %s' % hidden)
    rows = [languages, *([one] for one in hidden), [draw.pick([one for one in languages if one not in hidden])]]
    longest = (draw.word() + '_' + draw.word() * 9)[:LONGEST[0]]
    names, licenses = [longest, *(HARD for _ in rows[1:])], draw.order(LICENSES)
    for at, (mine, name) in enumerate(zip(rows, names)):
        signs = ''.join(draw.pick(SIGNS + 'abc XYZ09') for _ in range(LONGEST[1] - 2))
        holder = 'A%sZ' % (signs if at == 0 else signs[:draw.below(20)])
        options = [('--repository', ADDRESS % name), ('--holder', holder), ('--license', licenses[at % 2]),
                   *(('--language', one) for one in mine)]
        kind = ALL if at == 0 else HIDDEN if at < len(rows) - 1 else ONE
        lent = at == licenses.index(LICENSES[1])
        if world.aimed and not (lent if world.aimed in (SOURCE, TOOL_FILE) else kind == aimed_kind(world.aimed)):
            continue
        if at == 0:
            refused(world, kit, mine[0], options)
        root = world.place / ('project%d' % at)
        said = kit.run(world.place, 'new', str(root), *told(options))
        claim(said.status == 0, 'new makes a project: not of %s: %s' % (' and '.join(mine), said.text))
        passed(world, kit, root, name, mine, needed(world, kind, ALONE if kind == ONE else COMMANDS), kind)
        if kind == HIDDEN:
            offline(world, kit, options)
            libraries_refused(draw, world, kit, root, options)
        if lent:
            noticed(world, root, next(one for one in sorted((root / 'src').iterdir())).relative_to(root).as_posix())
    return repr([rows, names])
