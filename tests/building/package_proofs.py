# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""package_proofs: a package is there only if its proof passed, and it holds no
path of the machine that built it.

The project ships 1 file with drawn bytes, so no compiler runs.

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
         2 programs, and commands for both or for 1. For a target that does not
         run here, `pack` names the machine that starts them.
lacking  A project with no proof, or with a header and no program that uses it. If
         all outputs are for the tests, the package ships none and needs no proof.
"""
import platform
from pathlib import Path
from urllib.parse import quote

from projects.claims import claim
from projects.put_files import put_text
from projects.small_projects import Project, files_of
from projects.toml_text import toml_text

PATHS, OTHER = 'a package holds no path of the machine as %s', 'a path that is none of the machine stays'
EMPTY, RED = 'the proof finds only what the package has', 'a package with a red proof has no zip'
FALSE, LEFT = 'a program of the package does what `run` claims', 'each program of the package has a command'
AWAY = 'pack says which machine has to start the programs of another target'
LACKING, HEADER = 'a package with no proof is red', 'a package with a header needs a program that uses it'
TESTED = 'a project whose outputs are all for the tests needs no proof'
FORMS = {'text': str, 'text of Windows': lambda path: path.replace('/', '\\'),
         'JSON': lambda path: path.replace('/', '\\\\'), 'an address': lambda path: quote(path, safe='/:'),
         '2 bytes for each letter': lambda path: path.encode('utf-16-le')}
WINDOWS = platform.system() == 'Windows'
FORMS |= {'small letters': str.lower} if WINDOWS else {}
CLAIMS = (*(PATHS % form for form in FORMS), OTHER, EMPTY, RED, LACKING, HEADER, TESTED, FALSE, LEFT, AWAY)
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
        PACK, "        wrong = untrue(one['claims'], code, said, mine)\n",
        "        wrong = untrue({'status': one['claims']['status']}, code, said, mine)\n", FALSE),
    'a claim reads the files of the project': (
        PACK, "'package', 'root', 'build', 'out', 'dist'", "('package',)", FALSE),
    'only pack names a lost proof': (
        'checks/project/stated_names.py', 'in unproved_package(view) or', 'in', LACKING),
    '1 good program is the proof for all': (PACK, '    if lost:\n', '    if False:\n', LEFT),
    'a program that did not start here is told as good': (
        PACK, "'ran' if here else NOT_HERE % values['target']", "'ran'", AWAY),
    'a header needs no program': (PACK, " and not linked:\n", ':\n', HEADER)}
FAULTS |= {'small letters are another path': (
    'core/systems/windows.py', 'return data.lower()', 'return data', PATHS % 'small letters')} if WINDOWS else {}
LISTS = "import os; print('it has', *sorted(os.listdir()))"
ENDS = 'raise SystemExit(3)'
MAIN = 'int main(void)\n{\n    return 0;\n}\n'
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
    artifacts = toml_text({'artifact': [
        {'name': each, 'kind': 'program', 'sources': ['src/%s.c' % each]} for each in (one, other)]})
    for starts in (draw.order(run)[:1], run):
        root = world.folder('programs', Project(name, (), (
            *(('src/%s.c' % each, MAIN) for each in (one, other)), ('.toolchain/config/artifacts.toml', artifacts),
            ('.toolchain/config/package.toml', toml_text({'package': {'run': starts}})))))
        said = world.run(root, 'pack')
        lost = [each for each in (one, other) if each not in str(starts)]
        claim(said.status == bool(lost) and all('does not start ' + each in said.text for each in lost)
              and bool(zips(root)) != bool(lost), '%s: not %s: %d: %s' % (LEFT, lost, said.status, said.text[-900:]))
        for target in TARGETS if not lost else ():
            said = world.run(root, 'pack', '--target', target)
            ran = 'package proof: %s ran' % name in said.lines()
            away = [line for line in said.lines() if line.startswith('package proof: ') and target in line]
            near = target.split('-')[1] == ('windows' if WINDOWS else 'linux')
            claim(said.status == 0 and ran != bool(away) and (near or not ran), '%s: %s: %s' % (
                AWAY, target, said.text[-900:]))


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
    if world.aimed in ('', LACKING, HEADER, TESTED):
        lacking(draw.inner('lacking'), world, name)
    return repr(sorted(files_of(project_of(name, b'', package_of(LISTS)))))
