# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""package_proofs: a package is there only if its proof passed, and it holds no
path of the machine that built it.

Most projects of the rule ship 1 file with drawn bytes, so no compiler runs.

FORMS    A file can hold a path as text, in JSON, in an address or with 2 bytes
         for each letter. Windows takes small letters for capital ones too.
places   The project, its output, the store and the folder of the person. The
         last one has a space in its name, which an address writes as %20.
other    A path of no folder of the machine stays in the package.
proofs   The proof writes the files that it finds. A file of an earlier proof is
         not one of them. If a program holds such a file open, Windows does not
         remove it, and the package has no proof then.
red      A proof that ends with another number than 0 leaves no zip, also not
         the one of an earlier run.
claimed  A command states its end, its lines and its files, as a case does.
         A file that only the project has is not there for it.
programs_of
         2 programs, and commands for both or for 1. The other one can be an
         argument of a command, and nobody starts it then. For a target that
         does not run here, `pack` names the machine that starts them.
languages
         1 program of each language. A command that only names a program is no
         start of it, whatever its language is. A program that another program
         reads has no right to run.
endless  A program that never ends, as the proof and in `run`. ENDLESS is longer
         than the limit of the project, and it ends, so a fault costs no more.
behind   A program ends well, and one that it started still runs.
plain    A build with --debug is no release. The zip of the release stays.
ordered  The names of the headers begin with a small and a capital letter, and
         the paths of Windows sort these as 1.
lacking  A project with no proof, or with a header and no program that uses it. If
         all outputs are for the tests, the package ships none and needs no proof.
"""
import platform
import tomllib
import zipfile
from pathlib import Path
from urllib.parse import quote

from projects.claims import claim
from projects.languages import LANGUAGES
from projects.put_files import put_text
from projects.small_projects import Project, draw_project, files_of
from projects.toml_text import toml_text

PATHS, OTHER = 'a package holds no path of the machine as %s', 'a path that is none of the machine stays'
EMPTY, RED = 'the proof finds only what the package has', 'a package with a red proof has no zip'
FALSE, LEFT = 'a program of the package does what `run` claims', 'each program of the package has a command'
AWAY = 'pack says which machine has to start the programs of another target'
LACKING, HEADER = 'a package with no proof is red', 'a package with a header needs a program that uses it'
TESTED = 'a project whose outputs are all for the tests needs no proof'
ENDS_IN, BEHIND = 'a program of a package ends in the time of a case', 'a package leaves no program behind'
RUNS, PLAIN = 'only a program that starts alone has the right to run', 'pack and join refuse a build that is no release'
SORTED = 'the files of a package have 1 order on each machine'
FORMS = {'text': str, 'text of Windows': lambda path: path.replace('/', '\\'),
         'JSON': lambda path: path.replace('/', '\\\\'), 'an address': lambda path: quote(path, safe='/:'),
         '2 bytes for each letter': lambda path: path.encode('utf-16-le')}
WINDOWS = platform.system() == 'Windows'
FORMS |= {'small letters': str.lower} if WINDOWS else {}
CLAIMS = (*(PATHS % form for form in FORMS), OTHER, EMPTY, RED, LACKING, HEADER, TESTED, FALSE, LEFT, AWAY,
          ENDS_IN, BEHIND, RUNS, PLAIN, SORTED)
STARTS = 'building/package_programs.py'
PACK, STORE = 'building/pack.py', "values['build'], store_folder())]"
FAULTS = {
    'the store is no place of the machine': (PACK, STORE, "values['build'])]", PATHS % 'text'),
    'the folder of the person is no place of the machine': (
        PACK, " + [(Path.home(), '/')]", '', PATHS % 'an address'),
    'a path in JSON is not seen': (PACK, "whole.replace('/', '\\\\\\\\'), ", '', PATHS % 'JSON'),
    'a path in an address is not seen': (PACK, ', quote(whole, safe=\'/:\')', '', PATHS % 'an address'),
    'only 1 byte for each letter is seen': (
        PACK, "('utf-8', 'utf-16-le', 'utf-16-be')", "('utf-8',)", PATHS % '2 bytes for each letter'),
    'an earlier proof leaves its files': (PACK, '    cleared(clean)\n', '', EMPTY),
    'the zip gets its name before its proof': (
        PACK, '        prove(config, values, part)\n        put_whole(part, zipped)\n',
        '        put_whole(part, zipped)\n        prove(config, values, zipped)\n', RED),
    'the zip of an earlier run stays': (PACK, '    cleared(zipped)\n', '', RED),
    'a package needs no proof': (
        PACK, '    if not shipped and', '    if True or', LACKING),
    'an output for the tests is one of the package': (
        PACK, " if not one.get('test')]\n    if not shipped", ']\n    if not shipped', TESTED),
    'only the status of a program counts': (
        STARTS, "        wrong = untrue(one['claims'], code, said, mine)\n",
        "        wrong = untrue({'status': one['claims']['status']}, code, said, mine)\n", FALSE),
    'a claim reads the files of the project': (
        STARTS, "'package', 'root', 'build', 'out', 'dist'", "('package',)", FALSE),
    'only pack names a lost proof': (
        'checks/project/stated_names.py', 'in unproved_package(view) or', 'in', LACKING),
    '1 good program is the proof for all': (PACK, '    if lost:\n', '    if False:\n', LEFT),
    'a program that a command names is started': (
        STARTS, '    return len(pairs) == len(form) and', '    return program in words or', LEFT),
    'each file of a package has the right to run': (
        STARTS, ' if start_forms(config, one) == ALONE}', '}', RUNS),
    'a program of a package has no limit': (STARTS, 'limited(most, stop)', 'limited(600, stop)', ENDS_IN),
    'the proof has no limit': (
        STARTS, "program_end([program.as_posix()], clean, clean.with_name('proof.txt'), time_limit(config))",
        "program_end([program.as_posix()], clean, clean.with_name('proof.txt'), 600)", ENDS_IN),
    'a package can leave a program behind': (STARTS, '    if left:\n', '    if False:\n', BEHIND),
    'a package can be a build with --debug': (
        'building/build.py', '    if args.debug and (args.pack or args.join):\n', '    if False:\n', PLAIN),
    'a capital letter sorts as a small one': (
        'core/files.py', 'key=Path.as_posix', 'key=lambda path: path.as_posix().lower()', SORTED),
    'a capital letter of a settings file sorts as a small one': (
        'core/settings.py', 'key=Path.as_posix', 'key=lambda path: path.as_posix().lower()', SORTED),
    'a program that did not start here is told as good': (
        PACK, "'ran' if here else NOT_HERE % values['target']", "'ran'", AWAY),
    'a header needs no program': (PACK, " and not linked:\n", ':\n', HEADER)}
FAULTS_OF = {'Windows': {'small letters are another path': (
    'core/systems/windows.py', 'return data.lower()', 'return data', PATHS % 'small letters')}}
LISTS = "import os; print('it has', *sorted(os.listdir()))"
ENDS = 'raise SystemExit(3)'
MAIN = 'int main(void)\n{\n    return 0;\n}\n'
ENDLESS = """#include <time.h>

int main(void)
{
    const time_t end = time(0) + 25;

    while (time(0) < end) {
    }
    return 0;
}
"""
WAITS = 'import time; time.sleep(25)'
LEAVES = "import subprocess, sys; subprocess.Popen([sys.executable, '-c', '%s'])" % WAITS
SHORT, SETTINGS = 3, '.toolchain/project.toml'
TARGETS = 'x86_64-windows-gnu', 'x86_64-linux-gnu'


def project_of(name, data, package, more=(), **keys):
    row = {'name': name + '.bin', 'kind': 'file', 'sources': ['data/%s.bin' % name], **keys}
    artifacts = {'artifact': [row]}
    return Project(name, (), (('data/%s.bin' % name, data), ('.toolchain/config/artifacts.toml', toml_text(artifacts)),
                              ('.toolchain/config/package.toml', toml_text(package)), *more))


def package_of(code, **claims):
    return {'package': {'run': [{'run': ['{python}', '-c', code], 'claims': {'status': 0, **claims}}]}}


def zips(root):
    return sorted(path.name for path in (root / 'build').glob('*.zip*'))


def paths_kept_out(draw, world, name, home):
    package, more = package_of(LISTS), {'HOME': str(home), 'USERPROFILE': str(home)}
    root = world.folder('project')
    places = {'text': world.tools.store, 'an address': home, 'JSON': root, 'text of Windows': root / 'build'}
    for form, change in FORMS.items():
        path = change(places.get(form, root).resolve().as_posix() + '/' + draw.word())
        data = path if isinstance(path, bytes) else path.encode()
        world.put('project', project_of(name, b'\0\1' + data + b'\0', package))
        said = world.run(root, 'pack', more=more)
        claim(said.status == 1 and name + '.bin holds ' in said.text and not zips(root), '%s: %s: %d: %s: %s' % (
            PATHS % form, data, said.status, zips(root), said.text[-900:]))
    data = '/%s/%s C:\\%s\\%s' % tuple(draw.word() for _ in range(4))
    world.put('project', project_of(name, data.encode(), package))
    said = world.run(root, 'pack', more=more)
    claim(said.status == 0, '%s: %s: %s' % (OTHER, data, said.text[-900:]))


def proofs(draw, world, name):
    wanted = 'it has ' + ' '.join(sorted(('license', name + '.bin', 'package.txt')))
    root = world.folder('project', project_of(name, draw.word().encode(), package_of(LISTS, line=[wanted])))
    said = world.run(root, 'pack')
    [folder] = (root / 'build').glob('*/scratch/proof') if said.status == 0 else [None]
    claim(folder and zips(root), '%s: %s: %s' % (EMPTY, wanted, said.text[-900:]))
    old = folder / (draw.word() + '.h')
    put_text(old, 'old')
    said = world.run(root, 'pack')
    claim(said.status == 0, '%s: beside %s: %s' % (EMPTY, old.name, said.text[-900:]))
    put_text(old, 'old')
    with open(old, encoding='utf-8'):
        said = world.run(root, 'pack')
    claim(bool(said.status) == WINDOWS, '%s: %s is open: %d: %s' % (
        EMPTY, old.name, said.status, said.text[-900:]))
    claim(bool(zips(root)) != WINDOWS, '%s: %s is open: %s' % (RED, old.name, zips(root)))
    world.need_good(root, 'pack')
    world.put('project', project_of(name, draw.word().encode(), package_of(ENDS)))
    said = world.run(root, 'pack')
    claim(said.status == 1 and 'ended with 3' in said.text and not zips(root), '%s: %d: %s: %s' % (
        RED, said.status, zips(root), said.text[-900:]))


def lacking(draw, world, name):
    header = {'compose': {'all': {'headers': ['include/*.h']}}, **package_of(LISTS)}
    for what, package, more in ((LACKING, {}, ()), (HEADER, header, (('include/%s.h' % name, '#define ONE 1\n'),))):
        root = world.folder('lacking', project_of(name, draw.word().encode(), package, more))
        said = world.run(root, 'pack')
        claim(said.status == 1 and name + ' has no proof: ' in said.text and not zips(root), '%s: %d: %s: %s' % (
            what, said.status, zips(root), said.text[-900:]))
        said = world.run(root, 'check', '--only', 'stated_names')
        claim(name + ' has no proof: ' in said.text, '%s: check: %s' % (what, said.text[-900:]))
    root = world.folder('lacking', project_of(name, draw.word().encode(), {}, test=True))
    said = world.run(root, 'check', '--only', 'stated_names')
    claim(' has no proof: ' not in said.text and name in said.text, '%s: %s' % (TESTED, said.text[-900:]))


def claimed(draw, world, name):
    word, source = draw.word(), 'data/%s.bin' % name
    for claims, right in (({'line': [word]}, True), ({'line': [word + ' of it']}, False), ({'lacks': [word]}, False),
                          ({'line': []}, False), ({'files': {name + '.bin': word}}, True),
                          ({'files': {source: word}}, False),
                          ({'files': {'{root}/' + source: word}}, False), ({'output': 'said.txt'}, False)):
        root = world.folder('project', project_of(name, word.encode(), package_of("print('%s')" % word, **claims),
                                                 (('said.txt', word + '\n'),)))
        said = world.run(root, 'pack')
        claim((said.status == 0) == right == bool(zips(root)) and 'Traceback' not in said.text, '%s: %s: %d: %s' % (
            FALSE, claims, said.status, said.text[-900:]))


def programs_of(draw, world, name):
    one, other = name + '_one', name + '_two'
    run = [{'run': ['{package}/%s{exe}' % each], 'claims': {'status': 0}} for each in (one, other)]
    named = [{'run': [*row['run'], *far['run']], 'claims': {'status': 0}} for row, far in zip(run, run[::-1])]
    artifacts = toml_text({'artifact': [
        {'name': each, 'kind': 'program', 'sources': ['src/%s.c' % each]} for each in (one, other)]})
    for starts in (draw.order(run)[:1], draw.order(named)[:1], run):
        root = world.folder('programs', Project(name, (), (
            *(('src/%s.c' % each, MAIN) for each in (one, other)), ('.toolchain/config/artifacts.toml', artifacts),
            ('.toolchain/config/package.toml', toml_text({'package': {'run': starts}})))))
        said = world.run(root, 'pack')
        lost = {one, other} - {row['run'][0][len('{package}/'):-len('{exe}')] for row in starts}
        claim(said.status == bool(lost) and all('does not start ' + each in said.text for each in lost)
              and bool(zips(root)) != bool(lost), '%s: not %s: %d: %s' % (LEFT, lost, said.status, said.text[-900:]))
        for target in TARGETS if not lost else ():
            said = world.run(root, 'pack', '--target', target)
            ran = 'package proof: %s ran' % name in said.lines()
            away = [line for line in said.lines() if line.startswith('package proof: ') and target in line]
            near = target.split('-')[1] == ('windows' if WINDOWS else 'linux')
            claim(said.status == 0 and ran != bool(away) and (near or not ran), '%s: %s: %s' % (
                AWAY, target, said.text[-900:]))


def of_languages(draw, world):
    project = draw_project(draw, languages=tuple(LANGUAGES), least=len(LANGUAGES))
    root, path = world.folder('languages', project), '.toolchain/config/package.toml'
    if world.aimed != LEFT:
        world.need_good(root, 'pack')
        [zipped] = (root / 'build').glob('*.zip')
        with zipfile.ZipFile(zipped) as packing:
            runs = {one.filename.partition('.')[0] for one in packing.infolist() if one.external_attr >> 16 & 0o111}
        right = {one.name for one in project.programs if one.language in ('c', 'cxx')}
        claim(runs == right, '%s: %s, and not %s' % (RUNS, sorted(runs), sorted(right)))
    if world.aimed != RUNS:
        table = tomllib.loads(files_of(project)[path])
        for row in table['package']['run']:
            row.update(run=['{python}', '-c', 'print()', *row['run']], claims={'status': 0})
        put_text(root / path, toml_text(table))
        said = world.run(root, 'pack')
        built = [one.name for one in project.programs if LANGUAGES[one.language].built]
        lost = [name for name in built if 'does not start %s' % name not in said.text]
        claim(said.status == 1 and not lost and not zips(root), '%s: only a name of %s: %d: %s' % (
            LEFT, lost, said.status, said.text[-900:]))


def short_of(name, package, more=()):
    project = project_of(name, b'it', package, more)
    settings = files_of(project)[SETTINGS]
    return project.changed(more=(*project.more, (SETTINGS, settings.replace('timeout = 60', 'timeout = %d' % SHORT))))


def endless(world, name):
    proof = {'package': {'proof': 'tests/proof.c'}}
    for package, more in ((proof, (('tests/proof.c', ENDLESS),)), (package_of(WAITS), ())):
        root = world.folder('endless', short_of(name, package, more))
        said = world.run(root, 'pack')
        claim(said.status == 1 and 'did not end in %d seconds' % SHORT in said.text and not zips(root),
              '%s: %s: %d: %s' % (ENDS_IN, package, said.status, said.text[-900:]))


def behind(world, name):
    root = world.folder('behind', project_of(name, b'it', package_of(LEAVES)))
    said = world.run(root, 'pack')
    claim(said.status == 1 and 'leaves programs that still run' in said.text and not zips(root), '%s: %d: %s' % (
        BEHIND, said.status, said.text[-900:]))


def plain(world, name):
    root = world.folder('plain', project_of(name, b'it', package_of(LISTS)))
    world.need_good(root, 'pack')
    [zipped] = (root / 'build').glob('*.zip')
    right = zipped.read_bytes()
    for words in (('pack', '--debug'), ('pack', '--sanitize'), ('join', '--debug'), ('join', '--sanitize')):
        said = world.run(root, *words)
        claim(said.status == 1 and 'a package has only the build of a release' in said.text
              and zipped.is_file() and zipped.read_bytes() == right, '%s: %s: %d: %s' % (
                  PLAIN, ' '.join(words), said.status, said.text[-900:]))


def ordered(draw, world, name):
    names = ['a' + draw.word(), 'B' + draw.word(), 'c' + draw.word(), 'D' + draw.word()]
    root = world.folder('ordered', project_of(
        name, b'it', {'compose': {'all': {'headers': ['include/*.h']}}, 'package': {'proof': 'tests/proof.c'}},
        (('tests/proof.c', MAIN), *(('include/%s.h' % one, '#define ONE 1\n') for one in names),
         *(('.toolchain/config/%s.toml' % one, toml_text(
             {'artifact': [{'name': one + '.txt', 'kind': 'file', 'sources': ['include/%s.h' % one]}]}))
           for one in names))))
    world.need_good(root, 'pack')
    [zipped] = (root / 'build').glob('*.zip')
    with zipfile.ZipFile(zipped) as packing:
        for ending in ('.h', '.txt'):
            held = [path for path in packing.namelist() if path.endswith(ending) and path != 'package.txt']
            claim(held == sorted(held) and len(held) == len(names), '%s: %s' % (SORTED, held))


def holds(draw, world):
    name, home = draw.word(), Path(world.place) / ('home of ' + draw.word())
    home.mkdir(parents=True, exist_ok=True)
    if world.aimed in ('', OTHER, *(PATHS % form for form in FORMS)):
        paths_kept_out(draw.inner('paths'), world, name, home)
    if world.aimed in ('', EMPTY, RED):
        proofs(draw.inner('proofs'), world, name)
    if world.aimed in ('', FALSE):
        claimed(draw.inner('claimed'), world, name)
    if world.aimed in ('', LEFT, AWAY):
        programs_of(draw.inner('programs'), world, name)
    if world.aimed in ('', LEFT, RUNS):
        of_languages(draw.inner('languages'), world)
    if world.aimed in ('', ENDS_IN):
        endless(world, name)
    if world.aimed in ('', BEHIND):
        behind(world, name)
    if world.aimed in ('', PLAIN):
        plain(world, name)
    if world.aimed in ('', SORTED):
        ordered(draw.inner('ordered'), world, name)
    if world.aimed in ('', LACKING, HEADER, TESTED):
        lacking(draw.inner('lacking'), world, name)
    return repr(sorted(files_of(project_of(name, b'', package_of(LISTS)))))
