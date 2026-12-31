# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""packages: 3 rules about what a project gives to others. They read the same
packages, so they are 1 test. package_licenses has the rule about a license that
is lost, and it needs no package.

enough    Rule 42: a program that has only the package builds and runs with it.
          The proof of the pack must say so. It must also refuse a package with
          1 header less, and a program that ends with a failure. A program of
          the package also runs in a folder that holds nothing else.
exact     Rule 43: the package has each file that the project names, with its
          mode, and no other file. The rule makes this list from what it drew,
          and asks no tool for it. The same files give the same zip, also if the
          command builds another part too.
same      The rule makes each entry itself, from the names, the bytes and the
          modes alone. So nothing in an entry can come from the machine. 2
          Pythons can pack the same bytes in 2 ways, so it does not look at that.
STOPS     The join ends in the middle, after a drawn number of files. Its part
          stays beside the zip, as after a kill.
wrong_zips
          A zip with 1 wrong byte or with no end, WRONG times each, at any place.
          The joins run in 1 process, so they cost only some seconds. JOINS
          starts them, and writes how each one ended.

alone     The same files as a project with no parts.
reserved  What the tools add to a package is a name that no program can have. The
          rule reads these names from the refusal of `new`.
joined    Rule 44: the zip of all targets has the same files as the zip of each
          target.
unjoined  Packages of 2 versions, or of another version than the tag, are no
          release. A package with a wrong byte stops the join in its middle, and
          no zip of an earlier run or of this one stays.
licensed  Rule 45: the license of each code of others is in the package. The
          settings of a part decide which ones, and that is the same for each
          target. The file of a license can differ, if a source has a folder for
          each target.
aided     The proof reads a header of the tests and links an archive of another
          project. No package has these, so only [package] can name them.
judged    A run with a planted fault packs for this machine alone, if its claim
          is not about the zip of all targets.
apart     The tool links the archive of the library. With no uses, a build of the
          tool alone must stop. On Linux, the check standalone_parts must say it
          too. The guard of Windows lets it make no link to a folder.
OLD       The deliverable gets this time before the last pack, so a zip with the
          times of its files differs.
"""
import hashlib
import io
import json
import os
import platform
import subprocess
import zipfile

from building.drawn_package import (
    NOTE, TARGETS, draw_kit, folder_of, judges, notice, refused, shapes_of, this_target)
from projects.claims import claim, need_refusal, run_part
from projects.put_files import put_copy, put_data, put_folder, put_text
from projects.small_projects import Project
from projects.toml_text import toml_text

LESS, FAILED = 'the proof needs each header of the package', 'the proof runs its program'
STARTS = 'the program of the proof finds no file of the project'
LACKS, EXTRA = 'the package has each file', 'the package has no file that the project does not name'
MODE, BYTES, AGAIN = 'each file has its mode', 'each file has its bytes', 'the same files give the same zip'
BARE, TWICE = 'pack names a header that no file has', 'pack names 2 files with 1 name'
RESERVED = 'no program can have the name of a file that pack adds'
ALONE, OURS = 'the program of the package runs alone', 'the package has files of the tools'
APART = 'a part that links another one names it in its uses'
NOTED = 'the package says its name, its target, and no version without a tag'
MINE = 'pack refuses a file with the name of its own'
GIVEN = 'the proof gets the headers and the archives that the project names for it'
JOINED, JOINED_MODE = 'the zip of all targets has each file', 'the zip of all targets has the modes'
LICENSED = 'the package has the license of each code of others'
SAME = 'each entry of a zip is the same on each machine'
VERSIONS, HALF = 'join takes packages of 1 version', 'a join that stops leaves no zip'
SHAPED = 'the project of the rule has each shape of a package'
OTHERS = 'a build of 1 part leaves the files of the others'
CLAIMS = (LESS, FAILED, STARTS, LACKS, EXTRA, MODE, BYTES, AGAIN, BARE, TWICE, RESERVED, ALONE, OURS, APART, NOTED,
          MINE,
          GIVEN, SAME, VERSIONS, HALF, JOINED, JOINED_MODE, LICENSED, SHAPED, OTHERS)
OPENS = 'return (!fopen("%s", "r") || '
LATER = LESS, APART, BARE, TWICE, MINE, OTHERS
FAULTS = {
    '22: a build of 1 part knows only its own files': (
        'building/build.py', 'output_names(config_of(args.root), values)', 'output_names(config, values)', OTHERS),
    '42: a part builds with each part of the project': (
        'building/project_parts.py', 'found, waiting = set(), list(parts)',
        "found, waiting = set(), list(config.get('parts', {}))", APART),
    '42: the proof also reads the headers of the project': (
        'building/pack.py', 'includes = [included.as_posix()]',
        "includes = [included.as_posix(), *map(str, (Path(values['root']) / 'include').iterdir())]", LESS),
    '42: the proof is built and does not run': (
        'building/pack.py', '        proof_started(config, built[0], clean)\n', '        pass\n', FAILED),
    '42: the proof starts in the folder of the project': (
        'building/package_programs.py', 'program_end([program.as_posix()], clean,',
        "program_end([program.as_posix()], '.',", STARTS),
    '42: the proof gets no header of its own': (
        'building/pack.py', "includes += expanded(config['package'].get('include', []), values)", 'pass', GIVEN),
    '42: the proof gets no archive of its own': (
        'building/pack.py', "+ expanded(config['package'].get('link', []), values)}", '}', GIVEN),
    '43: the zip has 1 mode for all files': (
        'building/pack.py', '(0o100755 if runs else', '(0o100755 if runs or name != NOTE else', MODE),
    '43: the zip names the system of this machine': (
        'building/pack.py', '(1980, 1, 1, 0, 0, 0), 3', '(1980, 1, 1, 0, 0, 0), 10', SAME),
    '43: the files of a zip are not compressed': (
        'building/pack.py', '    member.compress_type = zipfile.ZIP_DEFLATED\n', '', SAME),
    '43: the zip has the times of its files': (
        'building/pack.py', '            packing.writestr(packed_member(name, name in alone), (dist',
        "            member = packed_member(name, name in alone)\n            member.extra = b'UT\\5\\0\\1' + int("
        "(dist / name).stat().st_mtime).to_bytes(4, 'little')\n            packing.writestr(member, (dist", AGAIN),
    '43: a file beside an output is left out': (
        'building/pack.py', "for file in expanded(artifact.get('beside', []), mine)]:", 'for file in []]:',
        LACKS),
    '43: each header is public': (
        'building/pack.py', "files(start, table.get('headers', []))", "files(start, ['**/*.h'])", EXTRA),
    '43: a pattern of headers finds nothing': (
        'building/pack.py', ' + [text for _, text in bare_headers(view, values)]', '', BARE),
    '43: a package with no tag has a version': (
        'building/pack.py', "tag or 'none'", "tag or 'v0.0.1'", NOTED),
    '43: a file can have the name of the one that pack writes': (
        'building/pack.py', '    if NOTE in kit:', '    if False:', MINE),
    '43: 2 files have the same name': (
        'building/pack.py', 'if kit.setdefault(name, path).resolve() != path.resolve():',
        'if kit.setdefault(name, path) is None:', TWICE),
    '43: a name of the tools in a package is not in the list': (
        'building/build_graph.py', "'third_party', 'package.txt')", "'third_party')", RESERVED),
    '44: the zip of all targets lacks 1 target': (
        'building/pack.py', 'for each, zipped in zips.items():\n                with',
        'for each, zipped in list(zips.items())[1:]:\n                with', JOINED),
    '44: packages of 2 versions are joined': (
        'building/pack.py', '        need_version(zips, args.tag)\n', '', VERSIONS),
    '44: the tag of a join is not compared': (
        'building/pack.py', 'need_version(zips, args.tag)', 'need_version(zips, None)', VERSIONS),
    '44: join writes into the zip itself': (
        'building/pack.py', 'with zip_opened(part) as joining:', 'with zip_opened(archive) as joining:', HALF),
    '44: nobody compares the sum of a zip': (
        'building/pack.py', 'if data[-SUM - len(LENGTH):] !=', 'if not', HALF),
    '44: the zip of an earlier join stays': ('building/pack.py', '        cleared(archive)\n', '', HALF),
    '44: the zip of all targets has no modes': (
        'building/pack.py', 'copy.external_attr = member.external_attr', 'copy.external_attr = 0', JOINED_MODE),
    '45: the licenses of others are left out': (
        'building/pack.py', ', *licenses(config, view, values).items()]', ']', LICENSED),
    '45: a license is that of the project': (
        'building/code_of_others.py', ': path for maker', ": Path(values['root'], 'license') for maker", LICENSED),
    '45: a license is that of another target': (
        'building/code_of_others.py', "license_paths(one, values) for one in config.get('source', [])",
        "license_paths(one, {**values, one['name']: one['into'].replace('{target}', min({*config['targets']} - {"
        "values['target']}))}) for one in config.get('source', [])", LICENSED),
    '45: only the first license of a source is in the package': (
        'building/code_of_others.py', 'in enumerate(known[maker], 1)}', 'in enumerate(known[maker][:1], 1)}', LICENSED)}
SHAPES = {'a project with parts', 'a project with no parts', 'a table of compose',
          'a source with a folder for each target'}
AID = '''int {name}_aid(void);

int {name}_aid(void)
{{
    return (0);
}}
'''
AWAY = 'did not start here, and a machine of %s has to start it'
OLD, LINUX = 1000000000, platform.system() != 'Windows'


def aided(world, kit, root, targets):
    name = kit.name + '_aid'
    texts = {'src/%s/%s.c' % (name, name): AID.format(name=kit.name),
             '.toolchain/project.toml': (root / '.toolchain' / 'project.toml').read_text(encoding='utf-8'),
             '.toolchain/config/artifacts.toml': toml_text({'artifact': [
                 {'name': name, 'kind': 'archive', 'sources': ['src/%s/*.c' % name]}]})}
    maker = world.folder('aid', Project(name, (), tuple(texts.items())))
    for target in targets:
        world.need_good(maker, 'build', '--target', target)
        put_copy(maker / 'build' / target / 'scratch' / (name + '.a'),
                        root / 'build' / kit.place(list(kit.others)[4]) / (target + '.a'))

STOPS = '''import os, runpy, sys, zipfile
at, sys.argv, writes, count = int(sys.argv[1]), sys.argv[2:], zipfile.ZipFile.writestr, []


def stopping(*given, **more):
    count.append(1)
    writes(*given, **more)
    if len(count) == at:
        os._exit(9)


zipfile.ZipFile.writestr = stopping
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name='__main__')
'''
WRONG, JOINS = 40, '''import contextlib, importlib, io, json, shutil, sys
from pathlib import Path
folder, count, zipped, archive, tool, *words = sys.argv[1:]
sys.path.insert(0, str(Path(tool).parent))
commands, folders = importlib.import_module('commands'), importlib.import_module('core.folders')
for at in range(int(count)):
    shutil.copyfile(Path(folder, str(at)), zipped)
    Path(archive).write_bytes(b'')
    said, sys.argv, status = io.StringIO(), [tool, *words], None
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        try:
            commands.main(folders.start_root())
        except SystemExit as end:
            status = end.code
        except BaseException as error:
            status = 'Traceback of %r' % error
    print(json.dumps([status, Path(archive).exists(), said.getvalue()]), flush=True)
'''


def members(path):
    with zipfile.ZipFile(path) as packed:
        return {one.filename: (packed.read(one), one.external_attr >> 16) for one in packed.infolist()}


def wanted_of(kit, root, target, parts):
    out, (program, library) = root / 'build' / target / 'scratch', TARGETS[target]
    found = {'license': root / 'license'}
    found.update({name: root / path for part in parts for name, path in kit.packed_licenses(part, target).items()})
    found[kit.name + '.txt'] = out / (kit.name + '.txt')
    if kit.name in parts:
        found.update({name: out / name for name in (kit.name + '.a', kit.name + '_shared' + library)})
        found.update({path: root / path for path in ('include/%s/%s%s.h' % (kit.name, kit.name, ending)
                                                     for ending in ('', '_value'))})
    if kit.tool in parts:
        found[kit.tool + '.h'] = out / (kit.tool + '.h')
        found.update({kit.tool + program: out / (kit.tool + program), 'start.sh': root / 'src' / kit.tool / 'start.sh'})
    return found if len(parts) > 1 else {**found, 'readme.md': root / 'docs' / 'usage' / (parts[0] + '.md')}


def noted(held, part, target, what):
    said, mode = held.get(NOTE, (b'', 0))
    claim(said.decode() == 'package %s_kit\ntarget %s\nversion none\n' % (part, target) and mode & 0o777 == 0o644,
          '%s: %s says %s with the mode %o' % (NOTED, what, said, mode))


def written_zip(rows):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as packing:
        for name, data, mode in rows:
            member = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            member.external_attr = mode << 16
            packing.writestr(member, data, zipfile.ZIP_DEFLATED)
    return out.getvalue()


def same(path, held, wanted, program, what):
    files = {name: one.read_bytes() for name, one in wanted.items()}
    wanted = [(name, files.get(name, held[NOTE][0]), (1980, 1, 1, 0, 0, 0), 3, zipfile.ZIP_DEFLATED,
               (0o100755 if name == program else 0o100644) << 16) for name in held]
    with zipfile.ZipFile(path) as packed:
        found = [(one.filename, packed.read(one), one.date_time, one.create_system, one.compress_type,
                  one.external_attr) for one in packed.infolist()]
    claim(found == wanted, '%s: %s: %s' % (SAME, what, [
        (name, *rest) for (name, _, *rest), right in zip(found, wanted) if (name, _, *rest) != right]))


def exact(held, wanted, program, what):
    held = {name: one for name, one in held.items() if name != NOTE}
    for name in sorted({*held} | {*wanted}):
        claim(name in held, '%s: %s lacks %s' % (LACKS, what, name))
        claim(name in wanted, '%s: %s has %s' % (EXTRA, what, name))
        text, mode = held[name]
        claim(text == wanted[name].read_bytes(), '%s: not %s in %s' % (BYTES, name, what))
        right = 0o755 if name == program else 0o644
        claim(mode & 0o7777 == right, '%s: %s has %o in %s, and not %o' % (MODE, name, mode & 0o7777, what, right))


def started(world, kit, root, target):
    folder, name = world.folder('user'), kit.tool + TARGETS[target][0]
    with zipfile.ZipFile(root / kit.zipped(kit.tool, target)) as packed:
        packed.extractall(folder, [name])
    (folder / name).chmod(0o755)
    done = subprocess.run([str(folder / name)], cwd=folder, capture_output=True, encoding='utf-8', timeout=60)
    _, far, over, *_ = kit.others.values()
    said = '%s %d' % (kit.name, kit.sum + far + over)
    claim(done.stdout.strip() == said, '%s: it says %r, and not %r' % (
        ALONE, done.stdout, said))


def enough(world, kit, root, pack):
    header = '%s_value.h' % kit.name
    need_refusal(world.run(root, *pack, '--leave', 'include/%s/%s' % (kit.name, header)), LESS, header)
    proof = root / 'tests' / kit.name / 'proof.c'
    right = proof.read_text(encoding='utf-8')
    put_text(proof, right.replace('!= %d' % kit.sum, '!= %d' % (kit.sum + 1)))
    need_refusal(world.run(root, *pack), FAILED, 'proof', 'ended with 1')
    for path in 'include/%s/%s' % (kit.name, header), 'tests/%s/proof.c' % kit.name:
        put_text(proof, '#include <stdio.h>\n\n' + right.replace('return (', OPENS % path))
        said = world.run(root, *pack)
        claim(said.status == 0 if path.startswith('include') else 'ended with 1' in said.text, '%s: %s: %d: %s' % (
            STARTS, path, said.status, said.text[-2000:]))
    put_text(proof, right)


def packed_again(world, kit, root, target, pack):
    first = (root / kit.zipped(kit.name, target)).read_bytes()
    for path in (root / 'build' / target).rglob('*'):
        if path.is_file() and 'scratch' not in path.relative_to(root).parts:
            os.utime(path, (OLD, OLD))
    world.need_good(root, *pack)
    claim((root / kit.zipped(kit.name, target)).read_bytes() == first, AGAIN + ': the second one differs')


def lacking(world, kit):
    said = refused(world, folder_of(world, kit, faulty=True), ['pack', '--part', kit.tool], BARE, '_lost.h')
    for why, file in ((BARE, kit.tool + '_lost.h'), (TWICE, 'start.sh')):
        claim(file in said, '%s: not %s: %s' % (why, file, said[-2000:]))
    claim('has the name of a file that pack writes' in said, '%s: %s' % (MINE, said[-2000:]))


def beside(world, kit, root):
    world.need_good(root, 'build')
    every = set(world.outputs(root))
    said = world.good(root, 'build', '--part', kit.name)
    lost = sorted(every - set(world.outputs(root)))
    claim(not lost, '%s: %s: %s' % (OTHERS, ' '.join(lost), said.text[-900:]))


def apart(world, kit, root):
    settings, fresh = root / '.toolchain' / 'config' / 'artifacts.toml', root / 'build' / 'apart'
    right = settings.read_text(encoding='utf-8')
    put_folder(root / 'build' / 'third_party', fresh / 'third_party')
    put_text(settings, right.replace('"uses" = ["%s"]' % kit.name, '"uses" = []'))
    claim(settings.read_text(encoding='utf-8') != right, '%s: the rule finds no uses to change' % APART)
    commands = [['pack', '--part', kit.tool, '--out', str(fresh)]] + [['standalone_parts']] * LINUX
    for words in commands:
        need_refusal(world.run(root, *words), APART, '%s.a is not there' % kit.name)
    put_text(settings, right)


def reserved(world, kit, held):
    said = world.run(world.place, 'new', str(world.place / 'none'), '--repository', 'https://example.org/a/obj',
                     '--holder', 'A', '--license', 'AGPL-3.0-only', '--language', 'c')
    names, mine = set(said.text.rpartition(': ')[2].split()), ('include', 'start.sh', kit.name, kit.tool)
    made = {path.partition('/')[0] for path in held if not path.startswith(mine)}
    claim({'license', 'readme.md'} < made, '%s: only %s' % (OURS, made))
    claim(made <= names, '%s: pack makes %s' % (RESERVED, ' '.join(sorted(made - names))))


def licensed(kit, held, parts, target, what):
    for name, path in sorted({row for part in parts for row in kit.packed_licenses(part, target).items()}):
        text, _ = held.get(name, (b'', 0))
        claim(text.decode() == notice(path), '%s: %s has not that of %s' % (LICENSED, what, path))


def joined(world, kit, root):
    world.need_good(root, 'join', '--part', kit.name, '--part', kit.tool)
    for part in (kit.name, kit.tool):
        wanted = {'%s/%s' % (target, path): one for target in kit.targets
                  for path, one in members(root / kit.zipped(part, target)).items()}
        held = members(root / 'build' / (part + '_kit.zip'))
        differ = sorted(path for path in {*held} | {*wanted} if held.get(path, b'')[:1] != wanted.get(path, b'')[:1])
        claim(wanted and not differ, '%s: that of %s differs in %s' % (JOINED, part, ' '.join(differ)))
        differ = sorted(path for path in wanted if held[path] != wanted[path])
        claim(not differ, '%s: that of %s differs in %s' % (JOINED_MODE, part, ' '.join(differ)))


def summed(data):
    return data[:-2] + b'\x40\0' + hashlib.sha256(data[:-2]).hexdigest().encode()


def wrong_zips(draw, data):
    for _ in range(WRONG):
        at = draw.below(len(data))
        yield 'the first %d bytes' % at, data[:at]
        at = draw.below(len(data))
        yield 'another byte at %d' % at, data[:at] + bytes([data[at] ^ (1 + draw.below(255))]) + data[at + 1:]


def many_joins(draw, world, root, words, archive, zipped, data):
    folder, forms = root / 'wrong', []
    folder.mkdir()
    for at, (form, wrong) in enumerate(wrong_zips(draw, data)):
        put_data(folder / str(at), wrong)
        forms.append(form)
    said = world.run(root, *words, hook=('-c', JOINS, str(folder), str(len(forms)), str(zipped), str(archive)))
    ends = [json.loads(line) for line in said.lines() if line.startswith('[')]
    claim(len(ends) == len(forms), '%s: %d of %d joins ended: %s' % (HALF, len(ends), len(forms), said.text[-2000:]))
    for form, (status, there, text) in zip(forms, ends):
        claim(status == 1 and zipped.name + ' is no whole zip' in text and not there,
              '%s: %s: %s, a zip is there: %s: %s' % (HALF, form, status, there, text[-900:]))


def unjoined(draw, world, kit, root, here):
    good, archive = (root / kit.zipped(kit.tool, here)).read_bytes(), root / 'build' / (kit.tool + '_kit.zip')
    held = members(root / kit.zipped(kit.tool, here))
    words = ['join', '--part', kit.tool]
    newer = [(name, data.replace(b'version none', b'version v2.0.0') if name == NOTE else data, mode)
             for name, (data, mode) in held.items()]
    for target in kit.targets:
        put_data(root / kit.zipped(kit.tool, target), good)
    stopped = world.run(root, *words, hook=('-c', STOPS, str(1 + draw.below(len(held)))))
    claim(stopped.status == 9 and not archive.exists(), '%s: a stop in the middle: %d, a zip is there: %s: %s' % (
        HALF, stopped.status, archive.exists(), stopped.text[-900:]))
    parts = {path.name for path in archive.parent.glob(archive.name + '*')}
    world.need_good(root, *words)
    whole = archive.read_bytes()
    for what, form, data, tag, words_of in (
            (VERSIONS, '2 versions', summed(written_zip(newer)), [], 'must have 1 version'),
            (VERSIONS, 'another tag', good, ['--tag', 'v2.0.0'], 'must have 1 version and it is v2.0.0'),
            (HALF, 'no sum', good[:-66] + b'\0\0', [], 'is no whole zip')):
        put_data(archive, whole)
        put_data(root / kit.zipped(kit.tool, kit.targets[-1]), data)
        said = world.run(root, *words, *tag)
        left = sorted({path.name for path in archive.parent.glob(archive.name + '*')} - parts)
        claim(said.status == 1 and words_of in said.text, '%s: %s: %d: %s' % (
            what, form, said.status, said.text[-900:]))
        claim(not left or what != HALF, '%s: %s: %s' % (HALF, form, left))
    many_joins(draw, world, root, words, archive, root / kit.zipped(kit.tool, kit.targets[-1]), good)


def judged(world, kit, root, here):
    targets = kit.targets if judges(world, JOINED, JOINED_MODE) else [here]
    aided(world, kit, root, targets)
    for target in targets:
        said = world.run(root, 'pack', '--part', kit.name, '--part', kit.tool, '--target', target)
        for one in (list(kit.others)[4] + '.h', kit.name + '_aid', 'undefined symbol'):
            claim(not said.status or one not in said.text, '%s: %s' % (GIVEN, said.text[-2000:]))
        claim(said.status == 0, 'a good project gives no error: pack ended with %d: %s' % (
            said.status, said.text[-3000:]))
        proof = 'package proof: %s_kit %s' % (kit.name, 'ran' if target == here else AWAY % target)
        claim(proof in said.lines(), '%s: pack for %s does not say "%s"' % (FAILED, target, proof))
        for part in (kit.name, kit.tool):
            held, what = members(root / kit.zipped(part, target)), 'the package of %s for %s' % (part, target)
            noted(held, part, target, what)
            licensed(kit, held, (part,), target, what)
            wanted, program = wanted_of(kit, root, target, (part,)), kit.tool + TARGETS[target][0]
            exact(held, wanted, program, what)
            same(root / kit.zipped(part, target), held, wanted, program, what)
    return held


def with_parts(draw, world, kit):
    root, here, pack = folder_of(world, kit), this_target(), ['pack', '--part', kit.name]
    shapes = shapes_of(root, kit)
    if world.aimed in LATER:
        aided(world, kit, root, [here])
    else:
        held = judged(world, kit, root, here)
    for claims, part in (
            ((RESERVED, OURS), lambda: reserved(world, kit, held)),
            ((JOINED, JOINED_MODE), lambda: joined(world, kit, root)),
            ((VERSIONS, HALF), lambda: unjoined(draw, world, kit, root, here)),
            ((ALONE,), lambda: started(world, kit, root, here)),
            ((AGAIN,), lambda: packed_again(world, kit, root, here, pack)),
            ((LESS, FAILED, STARTS), lambda: enough(world, kit, root, pack)),
            ((OTHERS,), lambda: beside(world, kit, root)),
            ((APART,), lambda: apart(world, kit, root)),
            ((BARE, TWICE, MINE), lambda: lacking(world, kit))):
        if judges(world, *claims):
            run_part(part)
    return shapes


def alone(world, kit):
    root, here = folder_of(world, kit, parts=False), this_target()
    aided(world, kit, root, [here])
    world.need_good(root, 'pack')
    held, what = members(root / kit.zipped(kit.name, here)), 'the package of a project with no parts'
    noted(held, kit.name, here, what)
    licensed(kit, held, (kit.name, kit.tool), here, what)
    exact(held, wanted_of(kit, root, here, (kit.name, kit.tool)), kit.tool + TARGETS[here][0], what)
    return shapes_of(root, kit)


def holds(draw, world):
    kit = draw_kit(draw)
    found = with_parts(draw.inner('wrong'), world, kit)
    missed = set() if world.aimed else SHAPES - found - alone(world, kit)
    claim(not missed, '%s: not %s' % (SHAPED, ', '.join(sorted(missed))))
    print('packed for %s on a machine for %s' % (' '.join(kit.targets), this_target()))
    return repr((kit.name, kit.tool, kit.sum, kit.listed, kit.targets))
