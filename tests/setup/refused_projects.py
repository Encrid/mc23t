# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""refused_projects: what `new` cannot make well, it refuses before it writes a
file. new_project has the rule about the projects that it makes.

CLOSED    A proxy that nobody serves, so nothing reaches the network.
SHIPPED   The files of .NET that a program could name. The rule reads them, so
          a new version brings its new names.
WRONG     The option, its value, and what the message says.
output_refused
          A person can also give a program such a name later, in the settings.
          Then the build must refuse it.
holds     A run with a planted fault needs only the part with its claim.
"""
from projects.claims import claim, need_refusal, run_part
from projects.put_files import put_text
from setup.drawn_options import (ADDRESS, HARD, LICENSES, LONGEST, SPACED, drawn_kit, drawn_languages, drawn_options,
                                 longest_name, told)

REFUSED = 'new refuses %s'
CLOSED = 'http://127.0.0.1:9'
SHIPPED = ('dotnet/*/packs/Microsoft.NETCore.App.Ref/*/ref/*/*.dll',
           'dotnet/*/shared/Microsoft.NETCore.App/*/*coreclr.*',
           'dotnet/*/shared/Microsoft.NETCore.App/*/System.Private.*.dll')
OFFLINE = 'new says that it needs the network, and writes no file'
LIBRARY = '%s refuses the name of a library of .NET'
WRONG = (
    ('the name of an output of the tools', '--repository', ADDRESS % 'obj', 'obj'),
    ('the name of a file of a package', '--repository', ADDRESS % 'license', 'license'),
    ('a name that is too long', '--repository', ADDRESS % ('n' * (LONGEST[0] + 1)), 'at most 40 characters'),
    ('a name with a capital letter', '--repository', ADDRESS % 'Upper', 'snake_case'),
    ('a holder that ends a comment', '--holder', 'A */ B', 'A */ B'),
    ('a holder that is not in ASCII', '--holder', 'Jos\xe9', 'ASCII'),
    ('a holder that is too long', '--holder', 'n' * (LONGEST[1] + 1), '48 characters'),
    ('a license with no text', '--license', 'nothing', 'nothing'))
TWICE, FILLED = REFUSED % 'a language that comes 2 times', REFUSED % 'a folder with a file'
OPTIONS = (*(REFUSED % why for why, *_ in WRONG), TWICE, FILLED)
CLAIMS = (*OPTIONS, OFFLINE, *(LIBRARY % one for one in ('new', 'build')), SPACED)
FAULTS = {
    'a name can be that of an output of the tools': (
        'setup/new.py', 'if named.group(1) in TAKEN + PACKED:', 'if False:',
        REFUSED % 'the name of an output of the tools'),
    'a name can have any length': (
        'setup/new.py', '{0,39}', '{0,99}', REFUSED % 'a name that is too long'),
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


def refused(world, kit, first, options):
    place = world.place / 'refused'
    rows = [(why, said, [(option, value) if one[0] == option else one for one in options])
            for why, option, value, said in WRONG]
    rows.append(('a language that comes 2 times', first, [*options, ('--language', first)]))
    for why, words, given in rows:
        said = kit.run(world.place, 'new', str(place), *told(given))
        need_refusal(said, REFUSED % why, words)
        claim('Traceback' not in said.text and not place.exists(), '%s: %s' % (REFUSED % why, said.text))
    place.mkdir()
    put_text(place / 'mine.txt', 'mine')
    said = kit.run(world.place, 'new', str(place), *told(options))
    why, left = REFUSED % 'a folder with a file', [one.name for one in place.iterdir()]
    need_refusal(said, why, ' holds files, and new makes a project only in an empty folder')
    claim(left == ['mine.txt'], '%s: %s: %s' % (why, left, said.text))


def offline(world, kit, options):
    place, closed = world.place / 'offline', {'MTC_STORE': str(world.place / 'empty'), 'https_proxy': CLOSED}
    said = kit.run(world.place, 'new', str(place), *told(options), more=closed)
    claim(said.status and 'has the network' in said.text and 'Traceback' not in said.text and not place.exists(),
          '%s: %s' % (OFFLINE, said.text))


def shipped_names(world):
    names = {path.stem.removeprefix('lib') for one in SHIPPED for path in world.tools.store.glob(one)}
    plain = sorted({name.lower() for name in names if '.' not in name})
    claim({'system', 'coreclr'} < set(plain), '%s: the rule finds only %s' % (LIBRARY % 'new', plain))
    return plain, sorted(name for name in names if name != name.lower())


def library_refused(draw, world, kit, options):
    place, name = world.place / 'library', draw.pick(shipped_names(world)[0])
    said = kit.run(world.place, 'new', str(place), *told([('--repository', ADDRESS % name), *options[1:]]))
    need_refusal(said, LIBRARY % 'new', 'have a file with the name ' + name)
    claim(not place.exists(), '%s: %s: the folder is there' % (LIBRARY % 'new', name))


def output_refused(draw, world, kit, options):
    root, name = world.place / 'project', draw.pick(shipped_names(world)[1])
    name = draw.pick((name, name.lower()))
    said = kit.run(world.place, 'new', str(root), *told(options))
    claim(said.status == 0, 'new makes the project of the rule: %s' % said.text)
    world.need_good(root, 'fetch')
    settings = root / '.toolchain' / 'config' / 'artifacts.toml'
    text = settings.read_text(encoding='utf-8')
    claim('"%s"' % HARD in text, '%s: the rule finds no name to change' % (LIBRARY % 'build'))
    put_text(settings, text.replace('"%s"' % HARD, '"%s"' % name))
    said = world.run(root, 'build')
    need_refusal(said, LIBRARY % 'build', 'have a file with the name ' + name)


def holds(draw, world):
    kit, (languages, hidden) = drawn_kit(draw, world), drawn_languages(draw, world)
    mixed = drawn_options(draw, longest_name(draw), draw.pick(LICENSES), languages, True)
    alone = drawn_options(draw, HARD, draw.pick(LICENSES), [draw.pick(hidden)], False)
    for claims, part in (
            (OPTIONS, lambda: refused(world, kit, languages[0], mixed)),
            ((OFFLINE,), lambda: offline(world, kit, alone)),
            ((LIBRARY % 'new',), lambda: library_refused(draw, world, kit, alone)),
            ((LIBRARY % 'build',), lambda: output_refused(draw, world, kit, alone))):
        if not world.aimed or world.aimed in claims:
            run_part(part)
    return repr([mixed, alone])
