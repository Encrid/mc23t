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
bare_headers        A pattern that finds no header. The package would lack it
                    with no word.
package_files       The outputs and the headers, each with its name in the
                    package.
composed            Copies them and the licenses into dist. It stops with
                    each one that is not there, or that has the name of
                    another.
NOTE                The package says its name, its target and its version. The
                    version is the tag of the release. With no tag it is none,
                    so nobody takes such a package for a release.
NO_DATE             The same files give the same zip at any time.
join                Puts the zips of the targets of a part into 1 zip.
"""
import zipfile
from pathlib import Path

from building.build_graph import graphed
from building.code_of_others import licenses, unlisted
from building.project_parts import artifacts, formed, is_kind, part_table
from building.step_inputs import copy_file, planned
from core.files import LICENSE, files
from core.own_writes import all_extracted, cleared, own_path, zip_opened
from core.report import die
from core.settings import config_of, project_name
from core.tool_commands import run
from core.variables import expand, expanded, located, target_of, this_target, variables

NOTE, NO_DATE = 'package.txt', (1980, 1, 1, 0, 0, 0)


def leaked(values, kit):
    folders = {Path(values['root']).resolve(), Path(values['build']).resolve()}
    forms = sorted({form for folder in folders for form in (folder.as_posix(), str(folder))})
    for name in kit:
        data = (Path(values['dist']) / name).read_bytes()
        for form in forms:
            if form.encode('utf-8') in data:
                die('%s holds %s, a path of the machine that built it' % (name, form))


def packed(config, values, kit, tag):
    leaked(values, kit)
    dist = Path(values['dist'])
    zipped = Path(values['build']) / ('%s-%s.zip' % (project_name(config), values['target']))
    with zip_opened(zipped) as packing:
        for name in kit:
            member = zipfile.ZipInfo(name, NO_DATE)
            member.external_attr = (dist / name).stat().st_mode << 16
            packing.writestr(member, (dist / name).read_bytes(), zipfile.ZIP_DEFLATED)
        note = zipfile.ZipInfo(NOTE, NO_DATE)
        note.external_attr = 0o100644 << 16
        packing.writestr(note, 'package %s\ntarget %s\nversion %s\n' % (
            project_name(config), values['target'], tag or 'none'), zipfile.ZIP_DEFLATED)
    print(zipped.as_posix())
    print('\n'.join([*kit, NOTE]))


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
    cleared(clean)
    zipped = Path(values['build']) / ('%s-%s.zip' % (project_name(config), values['target']))
    with zipfile.ZipFile(zipped) as packing:
        all_extracted(packing, clean)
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


def bare_headers(config, values):
    return [(start, '[compose.%s] headers names %s, and %s has no such file' % (name, pattern, start.as_posix()))
            for name, table in config.get('compose', {}).items()
            for start in [located(table.get('from', ''), values)]
            for pattern in table.get('headers', []) if not files(start, [pattern])]


def package_files(view, values):
    out, root = Path(values['out']), Path(values['root'])
    for artifact in artifacts(view):
        if not artifact.get('test'):
            _, mine = planned(view, values, artifact)
            for path in [Path(mine['output'])] + [root / file for file in expanded(artifact.get('beside', []), mine)]:
                yield path.name, path
    for table in view.get('compose', {}).values():
        start, into = located(table.get('from', ''), values), expand(table.get('into', ''), values)
        for name in files(start, table.get('headers', [])):
            yield (Path(into) / name).as_posix(), start / name


def composed(config, view, values, leave):
    dist, root, kit = Path(values['dist']), Path(values['root']), {}
    wrong = unlisted(config, view, values) + [text for _, text in bare_headers(view, values)]
    others = [(LICENSE, root / LICENSE), *licenses(config, view, values).items()]
    others += [('readme.md', root / view['readme'])] if view.get('readme') else []
    for name, path in [*package_files(view, values), *others]:
        own_path(dist / name, dist)
        wrong += [] if path.is_file() else ['%s is not there, and the package needs it' % path.as_posix()]
        if kit.setdefault(name, path).resolve() != path.resolve():
            wrong.append('2 files of the package have the name %s: %s and %s' % (name, kit[name].as_posix(),
                                                                                 path.as_posix()))
    if NOTE in kit:
        wrong.append('%s has the name of a file that pack writes: %s' % (kit[NOTE].as_posix(), NOTE))
    if wrong:
        die('\n'.join(wrong))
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
        with zip_opened(archive) as joining:
            for each, zipped in zips.items():
                with zipfile.ZipFile(zipped) as packing:
                    for member in packing.infolist():
                        copy = zipfile.ZipInfo('%s/%s' % (each, member.filename), NO_DATE)
                        copy.external_attr = member.external_attr
                        joining.writestr(copy, packing.read(member), zipfile.ZIP_DEFLATED)
        print(archive.as_posix())
