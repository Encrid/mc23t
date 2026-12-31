# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""pack composes what a project ships, packs it, and proves that the package is
enough.

machine_paths       The project, its output, the store and the folder of the
                    person. A file can have each of them as text, in JSON, in
                    an address, or with 2 bytes for each letter.
leaked              A path of the machine in a file. A package with such a
                    path works only on the machine that made it. Windows does
                    not tell a capital letter from a small one.
packed              The zip gets its name only after the proof. A package of
                    an earlier run goes first, so a red run leaves none.
proof_named         A package with no proof could lack a file, and nobody would
                    see it here. For headers and archives, the proof is a
                    program that uses them.
programs_left       Each program of the package has a command in `run`, so 1
                    good program is no proof for the others.
programs_started    A command starts its program from the package, and claims
                    how it ends, as a case does. Each of PLACES is the folder
                    of the package there, so no file of the project can stand
                    for one that the package lacks.
shipped_archives    The archives that the proof links.
prove               The zip goes into a folder that is empty before. The
                    commands run there, if this machine can run the target.
linked_proof        Builds a program with only the package.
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
from urllib.parse import quote

from building.build_graph import graphed
from building.code_of_others import licenses, unlisted
from building.project_parts import artifacts, formed, is_kind, part_table
from building.step_inputs import copy_file, planned
from core.files import LICENSE, files, own_name
from core.folders import store_folder
from core.machine import SYSTEM
from core.own_writes import cleared, need_own, put_whole, zip_extracted, zip_opened
from core.report import die
from core.settings import config_of, project_name
from core.stated_claims import claims_checked, untrue
from core.tool_commands import ended_with, run, status
from core.variables import expand, expanded, located, target_of, this_target, variables

UNPACKED, NOT_HERE = '<package>', 'did not start here, and a machine of %s has to start it'
PLACES = 'package', 'root', 'build', 'out', 'dist'
NOTE, NO_DATE = 'package.txt', (1980, 1, 1, 0, 0, 0)


def machine_paths(values):
    places = [(Path(one), '') for one in (values['root'], values['build'], store_folder())] + [(Path.home(), '/')]
    found = {}
    for place, end in ((form, end) for one, end in places for form in {one, one.resolve()} if len(form.parts) > 1):
        whole = place.as_posix() + end
        for form in (whole, whole.replace('/', '\\'), whole.replace('/', '\\\\'), quote(whole, safe='/:')):
            found.update({form.encode(code): form for code in ('utf-8', 'utf-16-le', 'utf-16-be')})
    return found


def leaked(values, kit):
    forms = [(SYSTEM.path_letters(data), form) for data, form in machine_paths(values).items()]
    for name in kit:
        data = SYSTEM.path_letters((Path(values['dist']) / name).read_bytes())
        for form in (form for path, form in forms if path in data):
            die('%s holds %s, a path of the machine that built it' % (name, form))


def packed(config, values, kit, tag):
    zipped = Path(values['build']) / ('%s-%s.zip' % (project_name(config), values['target']))
    cleared(zipped)
    lost = programs_left(config, values)
    if lost:
        die('\n'.join(lost))
    leaked(values, kit)
    part = own_name(zipped)
    try:
        zip_written(config, values, kit, tag, part)
        prove(config, values, part)
        put_whole(part, zipped)
    finally:
        cleared(part)
    print(zipped.as_posix())
    print('\n'.join([*kit, NOTE]))


def zip_written(config, values, kit, tag, part):
    dist = Path(values['dist'])
    with zip_opened(part) as packing:
        for name in kit:
            member = zipfile.ZipInfo(name, NO_DATE)
            member.external_attr = (dist / name).stat().st_mode << 16
            packing.writestr(member, (dist / name).read_bytes(), zipfile.ZIP_DEFLATED)
        note = zipfile.ZipInfo(NOTE, NO_DATE)
        note.external_attr = 0o100644 << 16
        packing.writestr(note, 'package %s\ntarget %s\nversion %s\n' % (
            project_name(config), values['target'], tag or 'none'), zipfile.ZIP_DEFLATED)


def shipped_archives(config, values):
    out = Path(values['out'])
    found = []
    for artifact in artifacts(config):
        if not artifact.get('test') and is_kind(artifact, 'archive'):
            found.append(Path(planned(config, values, artifact)[1]['output']).relative_to(out))
    return found


def unproved_package(config):
    package, name = config.get('package', {}), project_name(config)
    shipped = [one for one in artifacts(config) if not one.get('test')]
    if not shipped and not config.get('compose'):
        return []
    for one in starts_of(config):
        claims_checked(one['claims'], '[package] run')
    linked = any(table.get('headers') for table in config.get('compose', {}).values()) or any(
        is_kind(one, 'archive') for one in shipped)
    if package.get('proof') or package.get('run') and not linked:
        return []
    return ['%s has no proof: %s' % (name, 'it ships a header or an archive, so [package] proof names a program that '
                                     'uses only the package' if linked else '[package] run starts what it ships')]


def proof_named(config):
    for lost in unproved_package(config):
        die(lost)


def starts_of(config):
    return config.get('package', {}).get('run', [])


def programs_left(config, values):
    words = [word for one in starts_of(config) for word in expanded(one['run'], dict(values, package=UNPACKED))]
    names = [Path(planned(config, values, one)[1]['output']).name for one in artifacts(config)
             if is_kind(one, 'program') and not one.get('test')]
    return ['[package] run does not start %s, and each program of the package needs a command' % name
            for name in names if '%s/%s' % (UNPACKED, name) not in words]


def programs_started(config, values, clean):
    mine = {**values, **dict.fromkeys(PLACES, clean.as_posix())}
    for one in starts_of(config):
        words = expanded(one['run'], mine)
        code, said = ended_with(words, clean, most=config['test'].get('timeout'))
        wrong = untrue(one['claims'], code, said, mine)
        if wrong:
            die('%s\n  ended with %s, and these claims are false: %s\n%s' % (
                ' '.join(words), status(code), ', '.join(wrong), said))


def prove(config, values, part):
    clean = Path(values['out']) / 'proof'
    cleared(clean)
    with zipfile.ZipFile(part) as packing:
        zip_extracted(packing, packing.infolist(), clean)
    here = values['target'] == this_target(config['targets'])
    if config.get('package', {}).get('proof'):
        linked_proof(config, values, clean, here)
    if here:
        programs_started(config, values, clean)
    print('package proof: %s %s' % (project_name(config), 'ran' if here else NOT_HERE % values['target']))


def linked_proof(config, values, clean, here):
    included = clean / 'include'
    includes = [included.as_posix()]
    includes += sorted(sub.as_posix() for sub in included.rglob('*') if sub.is_dir())
    includes += expanded(config['package'].get('include', []), values)
    artifact = {'name': 'proof', 'kind': 'program', 'sources': [config['package']['proof']],
                'include': includes,
                'link': [(clean / name).as_posix() for name in shipped_archives(config, values)]
                + expanded(config['package'].get('link', []), values)}
    whole = dict(artifact, kind=formed(config['kinds'], artifact))
    [(_, built)] = graphed(config, dict(values, out=(clean / 'host').as_posix()), [whole])
    if here:
        run([built[0].as_posix()], clean.as_posix())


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
        need_own(dist / name, dist)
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
