# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""package_licenses, rule 45: if a package has code of others and its license is
lost, `pack` stops and names it. The check license tells it too, before a build.
packages has the claim that the license is in the package.

No package is made here. What a part contains comes from the settings, and they
name the same makers for each target. So this machine is enough.

lacking   The settings of a part name no maker. Then `pack` must name each one
          whose code is in the part, and no other one. The check reads all
          parts, so it also shows if a source of the tests counts.
alone     A project with no parts takes each license that it has. A license that
          is gone, or a source that names none, stops it.
"""
import tomllib

from building.drawn_package import UNNAMED, draw_kit, folder_of, refused, shapes_of, this_target
from projects.claims import claim
from projects.put_files import put_data, put_text
from projects.toml_text import toml_text

TESTED, RUN_ONLY = 'a source of the tests needs no license', 'a source that only runs needs no license'
SOURCE, MEMBER, ABOVE, STEP, GONE = (
    'pack names the lost license of ' + one for one in (
        'a source that an artifact names', 'a source in an archive of another part',
        'a source below a folder of include', 'a source in a step of a kind', 'a source with a lost file'))
CHECKED = 'the check license names what pack names'
EMPTY = 'a source with an empty list of licenses is refused'
COPIED = 'pack names the lost license of a source that a tool copies'
SHAPED = 'the project of the rule has each shape of a license'
LOST, NAMELESS = ' has no license at ', ' names no file of a license'
CLAIMS = (TESTED, RUN_ONLY, SOURCE, MEMBER, ABOVE, STEP, GONE, CHECKED, EMPTY, COPIED, SHAPED)
FAULTS = {
    '45: a license that its archive does not have stops nothing': (
        'fetching/fetch.py', '    if not path.is_file():', '    if False:', GONE),
    '45: the second license of a source can be lost': (
        'fetching/fetch.py', '    for path in paths:', '    for path in paths[:1]:', GONE),
    '45: a source can name no license': (
        'fetching/fetch.py', " or die('%s names no file of a license' % source['name'])", '', EMPTY),
    '45: a program of a source counts as code of the package': (
        'building/code_of_others.py', "{*config.get('variables', {})}",
        "{*config.get('variables', {}), *config.get('tools', {})}", RUN_ONLY),
    '45: a file that a step names does not count': (
        'building/code_of_others.py', 'return [steps, *stated, *read]', 'return [*stated, *read]', COPIED),
    '45: a folder above the files of a source does not count': (
        'building/code_of_others.py', 'or above.intersection(', 'or set().intersection(', ABOVE),
    '45: the variables of a kind do not count': (
        'building/code_of_others.py', "{*config.get('variables', {})}, mine)", 'set(), mine)', STEP),
    '45: a source of the tests counts': (
        'building/code_of_others.py', "for one in artifacts(view) if not one.get('test')]",
        'for one in artifacts(view)]', TESTED),
    '45: the code of others in an archive does not count': (
        'building/code_of_others.py', 'for one in linked if one and', 'for one in linked if False and',
        MEMBER),
    '45: the check asks no part': (
        'checks/project/license.py', 'values, files) + lost,', 'values, files),', CHECKED)}
SHAPES = {'a source that an artifact names', 'a source in an archive of another part', 'a source in a step of a kind',
          'a folder of include above a source', 'a source of the tests', 'a license in the archive of a source',
          'a license in the project', 'a folder of third_party with no source', '2 licenses in the archive of a source',
          'a source that only runs', 'a source that a tool copies'}


def need_told(world, root, said, words, rows, absent=()):
    checked = refused(world, root, ['license'], CHECKED, words)
    lost = ['%s: %s, and not %s' % (why, said[-2000:], one) for why, one in rows if one not in said]
    lost += ['%s: %s, and not %s' % (CHECKED, checked[-2000:], one) for _, one in rows if one not in checked]
    claim(not lost, *lost)
    for why, one in absent:
        claim(one not in said + checked, '%s: %s%s' % (why, said[-2000:], checked[-2000:]))


def lacking(world, kit):
    root = folder_of(world, kit, faulty=True)
    said = refused(world, root, ['pack', '--part', kit.tool], SOURCE, UNNAMED)
    *four, idle, ran, cited = kit.others
    need_told(world, root, said, UNNAMED, [(why, UNNAMED + one) for why, one in zip(
        (MEMBER, SOURCE, ABOVE, STEP, COPIED), (*four, cited))], ((TESTED, UNNAMED + idle), (RUN_ONLY, UNNAMED + ran)))
    return shapes_of(root, kit)


def alone(world, kit):
    root = folder_of(world, kit, parts=False)
    shapes = shapes_of(root, kit)
    [near, *_] = kit.others
    for path in kit.licenses(near):
        text = (root / path).read_bytes()
        (root / path).unlink()
        said = refused(world, root, ['pack'], GONE, LOST)
        need_told(world, root, said, LOST, [(GONE, near + LOST), (GONE, path)])
        put_data(root / path, text)
    settings = root / '.toolchain' / 'config' / 'artifacts.toml'
    table = tomllib.loads(settings.read_text(encoding='utf-8'))
    table['source'][0]['license'] = []
    put_text(settings, toml_text(table))
    said = refused(world, root, ['pack'], EMPTY, NAMELESS)
    need_told(world, root, said, NAMELESS, [(EMPTY, near + NAMELESS)])
    return shapes


def holds(draw, world):
    kit, found = draw_kit(draw), set()
    if world.aimed not in (GONE, EMPTY):
        found |= lacking(world, kit)
    if world.aimed in ('', GONE, EMPTY):
        found |= alone(world, kit)
    missed = set() if world.aimed else SHAPES - found
    claim(not missed, '%s: not %s' % (SHAPED, ', '.join(sorted(missed))))
    print('the parts were for a machine for %s' % this_target())
    return repr((kit.name, kit.tool, kit.sum, kit.listed))
