# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""pack composes what a project ships, packs it, and proves that the package is
enough.

leaked              A path of the machine in a file. A package with such a
                    path works only on the machine that made it.
shipped_archives    The archives that the proof links.
prove               Builds a program with only the package, in a folder with
                    nothing of the project, and runs it if this machine can.
composed            Copies the outputs, the headers, the assets and the
                    licenses into dist. A folder of third_party with no
                    license stops it.
NO_DATE             The same files give the same zip at any time.
join                Puts the zips of the targets of a part into 1 zip.
"""
import shutil
import zipfile
from pathlib import Path

from building.build_graph import graphed
from building.project_parts import artifacts, formed, is_kind, part_table
from building.step_inputs import copy_file, planned
from core.files import LICENSE, files
from core.report import die
from core.settings import config_of, project_name
from core.tool_commands import run
from core.variables import expand, expanded, located, target_of, this_target, variables

NO_DATE = (1980, 1, 1, 0, 0, 0)


def leaked(values, kit):
    folders = {Path(values['root']).resolve(), Path(values['build']).resolve()}
    forms = sorted({form for folder in folders for form in (folder.as_posix(), str(folder))})
    for name in kit:
        data = (Path(values['dist']) / name).read_bytes()
        for form in forms:
            if form.encode('utf-8') in data:
                die('%s holds %s, a path of the machine that built it' % (name, form))


def packed(config, values, kit):
    leaked(values, kit)
    dist = Path(values['dist'])
    zipped = Path(values['build']) / ('%s-%s.zip' % (project_name(config), values['target']))
    with zipfile.ZipFile(zipped, 'w', zipfile.ZIP_DEFLATED) as packing:
        for name in kit:
            member = zipfile.ZipInfo(name, NO_DATE)
            member.external_attr = (dist / name).stat().st_mode << 16
            packing.writestr(member, (dist / name).read_bytes(), zipfile.ZIP_DEFLATED)
    print(zipped.as_posix())
    print('\n'.join(kit))


def shipped_archives(config, values):
    out = Path(values['out'])
    found = []
    for artifact in artifacts(config):
        if not artifact.get('test') and is_kind(artifact, 'archive'):
            found.append(Path(planned(config, values, artifact)[1]['output']).relative_to(out))
    return found


def prove(config, values):
    proof = config.get('package', {}).get('proof')
    if not proof:
        return
    clean = Path(values['out']) / 'proof'
    shutil.rmtree(clean, ignore_errors=True)
    zipped = Path(values['build']) / ('%s-%s.zip' % (project_name(config), values['target']))
    with zipfile.ZipFile(zipped) as packing:
        packing.extractall(clean)
    included = clean / 'include'
    includes = [included.as_posix()]
    includes += sorted(sub.as_posix() for sub in included.rglob('*') if sub.is_dir())
    includes += expanded(config['package'].get('include', []), values)
    artifact = {'name': 'proof', 'kind': 'program', 'sources': [proof],
                'include': includes,
                'link': [(clean / name).as_posix() for name in shipped_archives(config, values)]
                + expanded(config['package'].get('link', []), values)}
    whole = dict(artifact, kind=formed(config['kinds'], artifact))
    [(_, built)] = graphed(config, dict(values, out=(clean / 'host').as_posix()), [whole])
    if values['target'] == this_target(config['targets']):
        run([built[0].as_posix()], values['root'])
    print('package proof: %s %s' % (project_name(config),
          'ran' if values['target'] == this_target(config['targets']) else 'built'))


def composed(config, values, leave):
    dist, out, root, kit = Path(values['dist']), Path(values['out']), Path(values['root']), {}
    for artifact in artifacts(config):
        if artifact.get('test'):
            continue
        _, mine = planned(config, values, artifact)
        for path in [Path(mine['output'])] + [root / file for file in expanded(artifact.get('beside', []), mine)]:
            kit[path.name] = path
    for table in config.get('compose', {}).values():
        start, into = located(table.get('from', ''), values), expand(table.get('into', ''), values)
        for name in files(start, table.get('headers', [])):
            kit[(Path(into) / name).as_posix()] = start / name
        for asset in table.get('assets', []):
            kit[Path(asset).name] = out / asset
    named = ['third_party/%s/license' % folder for folder in config.get('third_party', ['*'])]
    missing = [name for name in named if '*' not in name and not (root / name).is_file()]
    if missing:
        die('%s is not there, and the deliverable needs it' % missing[0])
    for name in files(root, [LICENSE] + named):
        kit[name] = root / name
    if config.get('readme') and (root / config['readme']).is_file():
        kit['readme.md'] = root / config['readme']
    if leave is not None:
        if leave not in kit:
            die('--leave %s: the deliverable holds no %s' % (leave, leave))
        del kit[leave]
    for name, source in kit.items():
        copy_file(dist / name, source)
    print('\n'.join(kit))
    return list(kit)


def join(args):
    config = config_of(args.root)
    builder = Path(variables(config, args, target_of(config, args), '')['build'])
    for part in args.part or []:
        name = part_table(config, part)['name']
        zips = {each: builder / ('%s-%s.zip' % (name, each)) for each in config['targets']}
        missing = [each for each, zipped in zips.items() if not zipped.is_file()]
        if missing:
            die('%s is not there: pack %s for %s first' % (zips[missing[0]].as_posix(), part, missing[0]))
        archive = builder / (name + '.zip')
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as joining:
            for each, zipped in zips.items():
                with zipfile.ZipFile(zipped) as packing:
                    for member in packing.infolist():
                        copy = zipfile.ZipInfo('%s/%s' % (each, member.filename), NO_DATE)
                        copy.external_attr = member.external_attr
                        joining.writestr(copy, packing.read(member), zipfile.ZIP_DEFLATED)
        print(archive.as_posix())
