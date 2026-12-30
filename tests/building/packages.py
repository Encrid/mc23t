# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""packages: 4 rules about what a project gives to others. They read the same
packages, so they are 1 test. Each rule has its own claims, and rows of its own
in FAULTS that name them.

enough    Rule 42: a program that has only the package builds and runs with it.
          The proof of the pack must say so. It must also refuse a package with
          1 header less, and a program that ends with a failure. A program of
          the package also runs in a folder that holds nothing else.
exact     Rule 43: the package has each file that the project names, with its
          mode, and no other file. The rule makes this list from what it drew,
          and asks no tool for it. The same files give the same zip, also if the
          command builds another part too.
joined    Rule 44: the zip of all targets has the same files as the zip of each
          target.
licensed  Rule 45: the license of each code of others is in the package.

lacking   A pack that cannot hold a file or a license stops, and names it. All
          of these faults are in 1 pack, since it must tell each one. The check
          license tells it before a build.
Kit       2 parts. The tool links the archive of the library, so its package
          has the code of near too, and only the settings of the library name
          near. The tool names far, and a folder above over. A kind of the
          project names held through a variable. No package has the code of
          idle, since only a program of the tests reads it. That kind also
          starts a program of ran, which only runs, and writes a text of cited.
IN        Where the licenses of each source are: in its archive, or in the
          project if the archive has none. An archive can hold code of others
          with a license of its own.
shapes_of  What the settings of the project have, read back from its files. The
          rule breaks if 1 of SHAPES is not there, since a good result would
          then say less than its claims.
judges    A run with a planted fault needs only the parts with its claim, and
          those of LATER need no good package before.
aided     The proof reads a header of the tests and links an archive of another
          project. No package has these, so only [package] can name them.
alone     The same files as a project with no parts. It takes each license that
          it has.
SPARE     A project also has files that a package must not have: a header that
          no pattern names, and a program of the tests.
reserved  What the tools add to a package is a name that no program can have. The
          rule reads these names from the refusal of `new`.
apart     The tool links the archive of the library. With no uses, a build of the
          tool alone must stop. On Linux, the check standalone_parts must say it
          too. The guard of Windows lets it make no link to a folder.
OLD       The deliverable gets this time before the last pack, so a zip with the
          times of its files differs.
targets   This machine and 1 more. The rule of all targets builds for each one.
"""
import dataclasses
import os
import platform
import shutil
import stat
import subprocess
import tomllib
import zipfile

from projects.claims import claim
from projects.small_projects import SETTINGS, Project
from projects.toml_text import toml_text

LESS, FAILED = 'the proof needs each header of the package', 'the proof runs its program'
LACKS, EXTRA = 'the package has each file', 'the package has no file that the project does not name'
MODE, BYTES, AGAIN = 'each file has its mode', 'each file has its bytes', 'the same files give the same zip'
JOINED, JOINED_MODE = 'the zip of all targets has each file', 'the zip of all targets has the modes'
LICENSED = 'the package has the license of each code of others'
BARE, TWICE = 'pack names a header that no file has', 'pack names 2 files with 1 name'
RESERVED, TESTED = 'no program can have a name of the tools', 'a source of the tests needs no license'
SOURCE, MEMBER, ABOVE, STEP, GONE = (
    'pack names the lost license of ' + one for one in (
        'a source that an artifact names', 'a source in an archive of another part',
        'a source below a folder of include', 'a source in a step of a kind', 'a source with a lost file'))
CHECKED, UNNAMED = 'the check license names what pack names', 'its third_party in [parts] does not name '
ALONE, OURS = 'the program of the package runs alone', 'the package has files of the tools'
APART = 'a part that links another one names it in its uses'
RUN_ONLY = 'a source that only runs needs no license'
EMPTY = 'a source with an empty list of licenses is refused'
COPIED = 'pack names the lost license of a source that a tool copies'
NOTED = 'the package says its name, its target, and no version without a tag'
MINE = 'pack refuses a file with the name of its own'
GIVEN = 'the proof gets the headers and the archives that the project names for it'
SHAPED = 'the project of the rule has each shape'
CLAIMS = (LESS, FAILED, LACKS, EXTRA, MODE, BYTES, AGAIN, JOINED, JOINED_MODE, LICENSED, BARE, TWICE, RESERVED, TESTED,
          SOURCE, MEMBER, ABOVE, STEP, GONE, CHECKED, ALONE, OURS, APART,
          RUN_ONLY, EMPTY, COPIED, NOTED, MINE, GIVEN, SHAPED)
LATER = LESS, APART, BARE, TWICE, MEMBER, SOURCE, ABOVE, STEP, COPIED, CHECKED, MINE
FAULTS = {
    '42: a part builds with each part of the project': (
        'building/project_parts.py', 'found, waiting = set(), list(parts)',
        "found, waiting = set(), list(config.get('parts', {}))", APART),
    '42: the proof also reads the headers of the project': (
        'building/pack.py', 'includes = [included.as_posix()]',
        "includes = [included.as_posix(), *map(str, (Path(values['root']) / 'include').iterdir())]", LESS),
    '42: the proof is built and does not run': (
        'building/pack.py', "        run([built[0].as_posix()], values['root'])\n", '        pass\n', FAILED),
    '42: the proof gets no header of its own': (
        'building/pack.py', "includes += expanded(config['package'].get('include', []), values)", 'pass', GIVEN),
    '42: the proof gets no archive of its own': (
        'building/pack.py', "+ expanded(config['package'].get('link', []), values)}", '}', GIVEN),
    '43: the zip has no modes': (
        'building/pack.py', 'member.external_attr = (dist / name).stat().st_mode << 16', 'member.external_attr = 0',
        MODE),
    '43: the zip has the times of its files': (
        'building/pack.py', 'member = zipfile.ZipInfo(name, NO_DATE)',
        'member = zipfile.ZipInfo.from_file(dist / name, name)', AGAIN),
    '43: a file beside an output is left out': (
        'building/pack.py', "for file in expanded(artifact.get('beside', []), mine)]:", 'for file in []]:',
        LACKS),
    '43: each header is public': (
        'building/pack.py', "files(start, table.get('headers', []))", "files(start, ['**/*.h'])", EXTRA),
    '44: the zip of all targets lacks 1 target': (
        'building/pack.py', 'for each, zipped in zips.items():\n                with',
        'for each, zipped in list(zips.items())[1:]:\n                with', JOINED),
    '44: the zip of all targets has no modes': (
        'building/pack.py', 'copy.external_attr = member.external_attr', 'copy.external_attr = 0', JOINED_MODE),
    '43: a pattern of headers finds nothing': (
        'building/pack.py', ' + [text for _, text in bare_headers(view, values)]', '', BARE),
    '43: a package with no tag has a version': (
        'building/pack.py', "tag or 'none'", "tag or 'v0.0.1'", NOTED),
    '43: a file can have the name of the one that pack writes': (
        'building/pack.py', '    if NOTE in kit:', '    if False:', MINE),
    '43: 2 files have the same name': (
        'building/pack.py', 'if kit.setdefault(name, path).resolve() != path.resolve():',
        'if kit.setdefault(name, path) is None:', TWICE),
    '45: the licenses of others are left out': (
        'building/pack.py', ', *licenses(config, view, values).items()]', ']', LICENSED),
    '45: a license that its archive does not have stops nothing': (
        'fetching/fetch.py', '    if not path.is_file():', '    if False:', GONE),
    '45: a license is that of the project': (
        'building/code_of_others.py', ': path for maker', ": Path(values['root'], 'license') for maker", LICENSED),
    '45: only the first license of a source is in the package': (
        'building/code_of_others.py', 'in enumerate(known[maker], 1)}', 'in enumerate(known[maker][:1], 1)}', LICENSED),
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
    '43: a name of the tools in a package is not in the list': (
        'building/build_graph.py', "'third_party', 'package.txt')", "'third_party')", RESERVED),
    '45: the check asks no part': (
        'checks/project/license.py', 'values, files) + lost,', 'values, files),', CHECKED)}
SHAPES = {'a project with parts', 'a project with no parts', 'a table of compose', 'a source that an artifact names',
          'a source in an archive of another part', 'a source in a step of a kind',
          'a folder of include above a source', 'a source of the tests', 'a license in the archive of a source',
          'a license in the project', 'a folder of third_party with no source', '2 licenses in the archive of a source',
          'a source that only runs', 'a source that a tool copies'}
IN = (['{%s}/NOTICE', '{%s}/inner/COPYING'], ['third_party/%s/license'], *[['{%s}/NOTICE']] * 5)
TARGETS = {'x86_64-windows-gnu': ('.exe', '.dll'), 'aarch64-windows-gnu': ('.exe', '.dll'),
           'x86_64-linux-gnu': ('', '.so'), 'aarch64-linux-gnu': ('', '.so')}
WRITES = ('import pathlib, sys; _, output, tool, *texts = map(pathlib.Path, sys.argv); '
          'assert tool.is_file(); output.write_bytes(b"".join(one.read_bytes() for one in texts))')
NOTE = 'package.txt'
PROCESSORS = {'AMD64': 'x86_64', 'ARM64': 'aarch64'}
OLD, LINUX = 1000000000, platform.system() != 'Windows'
INNER = '''#ifndef {upper}_VALUE_H
    #define {upper}_VALUE_H

    #include <stdint.h>

typedef struct {{
    int32_t number;
}} {name}_value_t;

#endif
'''
HEADER = '''#ifndef {upper}_H
    #define {upper}_H

    #include "{name}_value.h"

{name}_value_t {name}_get_value(void);

#endif
'''
SPARE = '''#ifndef {upper}_OWN_H
    #define {upper}_OWN_H

#endif
'''
LIBRARY = '''#include "{near}.h"
#include "{name}/{name}.h"

{name}_value_t {name}_get_value(void)
{{
    return (({name}_value_t){{{number} + {upper_near}}});
}}
'''
AID = '''int {name}_aid(void);

int {name}_aid(void)
{{
    return (0);
}}
'''
PROOF = '''#include "{idle}.h"
#include "{name}.h"

int {name}_aid(void);

int main(void)
{{
    return ({name}_get_value().number != {sum} || {name}_aid() || {upper_idle} != {idle_number});
}}
'''
TOOL = '''#include "{far}.h"
#include "{name}/{name}.h"
#include "{over}/{over}.h"

#include <stdio.h>

int main(void)
{{
    return (printf("{name} %d\\n", {name}_get_value().number + {upper_far} + {upper_over}) < 0);
}}
'''


@dataclasses.dataclass(frozen=True)
class Kit:
    name: str
    tool: str
    sum: int
    others: dict
    listed: dict
    texts: dict
    targets: tuple

    def zipped(self, part, target):
        return 'build/%s_kit-%s.zip' % (part, target)

    def place(self, one):
        return 'third_party/%s%s' % ('outer/' if one == list(self.others)[2] else '', one)

    def licenses(self, one):
        paths = IN[list(self.others).index(one)] if one in self.others else IN[1]
        return [(path % one).replace('{%s}' % one, 'build/' + self.place(one)) for path in paths]

    def packed_licenses(self, part):
        return {'third_party/%s/license%s' % (one, '_%d' % at if at > 1 else ''): path
                for one in self.listed[part] for at, path in enumerate(self.licenses(one), 1)}


def notice(path):
    return 'Copyright 2026, the maker of %s. Each person can use this code.\n' % path


def this_target():
    machine = platform.machine()
    system = 'windows' if platform.system() == 'Windows' else 'linux'
    return '%s-%s-gnu' % (PROCESSORS.get(machine, machine), system)


def rows_of(kit, faulty):
    (near, far, _, _, idle, _, _), link = kit.others, ['{out}/%s.a' % kit.name]
    code = {'sources': ['src/%s/*.c' % kit.name], 'include': ['include', '{%s}' % near], 'part': kit.name}
    beside = ['%s/%s/start.sh' % (folder, kit.tool) for folder in ('src', 'tests')[:1 + faulty]]
    beside += ['{out}/%s.txt' % kit.name, *['tests/%s/%s' % (kit.tool, NOTE)] * faulty]
    return [{'name': kit.name, 'kind': 'archive', **code}, {'name': kit.name + '_shared', 'kind': 'library', **code},
            {'name': kit.name + '_test', 'kind': 'program', 'sources': ['tests/%s/*.c' % kit.name], 'link': link,
             'include': ['include/' + kit.name, '{%s}' % idle], 'test': True, 'part': kit.name},
            {'name': kit.tool, 'kind': 'program', 'sources': ['src/%s/*.c' % kit.tool], 'link': link,
             'include': ['include', '{%s}' % far, '{build}/third_party/outer'], 'beside': beside, 'part': kit.tool},
            {'name': kit.name + '.txt', 'kind': 'file', 'sources': ['docs/usage/%s.md' % kit.name], 'part': kit.name},
            {'name': kit.tool + '.h', 'kind': 'copied', 'sources': ['src/%s/start.sh' % kit.tool], 'part': kit.tool}]


def table_text(name, table):
    return '\n[%s]\n%s' % (name, toml_text(table))


def settings_of(kit, parts, faulty):
    rows, proof = rows_of(kit, faulty), {
        'proof': 'tests/%s/proof.c' % kit.name, 'include': ['{%s}' % list(kit.others)[4]],
        'link': ['{%s}/{target}.a' % list(kit.others)[4]]}
    headers = {'from': 'include', 'headers': ['%s/%s.h' % (kit.name, kit.name), '%s/*_value.h' % kit.name],
               'into': 'include', 'part': kit.name}
    listed = {**kit.listed, kit.tool: [one for one in kit.listed[kit.tool] if not faulty or one not in kit.others]}
    sources = [{'name': one, 'url': 'https://example.org/%s.zip' % one, 'sha256': 'a' * 64, 
                'license': [path % one for path in paths] if len(paths) > 1 else paths[0] % one,
                'into': '{build}/' + kit.place(one)} for one, paths in zip(kit.others, IN)]
    if not parts:
        *rows, headers = [{key: value for key, value in row.items() if key != 'part'} for row in (*rows, headers)]
    *_, held, _, ran, cited = kit.others
    text = toml_text({'artifact': rows, 'source': sources}) + table_text('compose.headers', headers)
    text += table_text('variables', {'held': '{%s}/%s.h' % (held, held)}) + table_text(
        'tools', {'writer': '{%s}/%s' % (ran, ran)}) + table_text('kinds.copied', {'output': '{name}'})
    text += table_text('[kinds.copied.steps]', {'run': ['{python}', '-c', WRITES, '{output}', '{writer}', '{held}',
                                                        '{%s}/%s.h' % (cited, cited)]})
    if not parts:
        return text + table_text('package', proof)
    if faulty:
        text += table_text('compose.lost', {'headers': ['include/*/%s_lost.h' % kit.tool], 'part': kit.tool})
    for part, uses in ((kit.name, []), (kit.tool, [kit.name])):
        text += table_text('parts.' + part, {'name': part + '_kit', 'folder': part, 'uses': uses,
                                             'third_party': listed[part]})
    return text + table_text('parts.%s.package' % kit.name, proof)


def draw_kit(draw):
    name, tool, near, far, over, held, idle, ran, cited = (draw.word() for _ in range(9))
    number, extra = 1 + draw.below(1000), [draw.word() for _ in range(1 + draw.below(2))]
    others = {one: draw.below(1000) for one in (near, far, over, held, idle, ran, cited)}
    words = {'name': name, 'upper': name.upper(), 'number': number, 'near': near, 'far': far, 'over': over, 'idle': idle,
             'upper_idle': idle.upper(), 'idle_number': others[idle],
             'upper_near': near.upper(), 'upper_far': far.upper(), 'upper_over': over.upper(),
             'sum': number + others[near]}
    texts = {'include/%s/%s_value.h' % (name, name): INNER, 'include/%s/%s.h' % (name, name): HEADER,
             'include/%s/%s_own.h' % (name, name): SPARE, 'src/%s/%s.c' % (name, name): LIBRARY,
             'src/%s/%s.c' % (tool, tool): TOOL, 'tests/%s/proof.c' % name: PROOF}
    texts = {path: text.format(**words) for path, text in texts.items()}
    texts.update({'%s/%s/start.sh' % (folder, tool): '#!/bin/sh\nexec ./%s "$@"\n' % tool
                  for folder in ('src', 'tests')})
    texts['tests/%s/%s' % (tool, NOTE)] = 'The project has a file with this name.\n'
    texts.update({'docs/usage/%s.md' % part: '# %s\n\nIt gives a number.\n' % part for part in (name, tool)})
    texts.update({'third_party/%s/license' % one: notice('third_party/%s/license' % one) for one in (far, *extra)})
    here = this_target()
    targets = draw.order((here, draw.pick(sorted(set(TARGETS) - {here}))))
    listed = {name: draw.order((near, *extra)), tool: draw.order((near, far, over, held, cited))}
    return Kit(name, tool, words['sum'], others, listed, texts, tuple(targets))


def folder_of(world, kit, parts=True, faulty=False):
    layers = '"src/%s"], ["src/%s"' % (kit.name, kit.tool)
    texts = {**kit.texts, '.toolchain/config/artifacts.toml': settings_of(kit, parts, faulty)}
    texts['.toolchain/project.toml'] = '\n'.join(
        toml_text({'targets': list(kit.targets)}).strip() if line.startswith('targets = ') else line
        for line in SETTINGS.format(name=kit.name + '_kit', layers=layers).split('\n'))
    root = world.folder('kit', Project(kit.name + '_kit', (), tuple(texts.items())))
    for one, number in kit.others.items():
        fetched = root / 'build' / kit.place(one)
        fetched.mkdir(parents=True, exist_ok=True)
        (fetched / (one + '.h')).write_text('enum { %s = %d };\n' % (one.upper(), number), encoding='utf-8')
        (fetched / 'fetched.txt').write_text('a' * 64, encoding='utf-8')
        for name in ('', '.exe'):
            (fetched / (one + name)).write_text('a program', encoding='utf-8')
            (fetched / (one + name)).chmod(0o755)
        for path in [path for path in kit.licenses(one) if path.startswith('build/')]:
            (root / path).parent.mkdir(exist_ok=True)
            (root / path).write_text(notice(path), encoding='utf-8', newline='\n')
    (root / 'src' / kit.tool / 'start.sh').chmod(0o755)
    return root


def wanted_of(kit, root, target, parts):
    out, (program, library) = root / 'build' / target / 'scratch', TARGETS[target]
    found = {'license': root / 'license'}
    found.update({name: root / path for part in parts for name, path in kit.packed_licenses(part).items()})
    found[kit.name + '.txt'] = out / (kit.name + '.txt')
    if kit.name in parts:
        found.update({name: out / name for name in (kit.name + '.a', kit.name + '_shared' + library)})
        found.update({path: root / path for path in ('include/%s/%s%s.h' % (kit.name, kit.name, ending)
                                                     for ending in ('', '_value'))})
    if kit.tool in parts:
        found[kit.tool + '.h'] = out / (kit.tool + '.h')
        found.update({kit.tool + program: out / (kit.tool + program), 'start.sh': root / 'src' / kit.tool / 'start.sh'})
    return found if len(parts) > 1 else {**found, 'readme.md': root / 'docs' / 'usage' / (parts[0] + '.md')}


def members(path):
    with zipfile.ZipFile(path) as packed:
        return {one.filename: (packed.read(one), one.external_attr >> 16) for one in packed.infolist()}


def licensed(kit, held, parts, what):
    for name, path in sorted({row for part in parts for row in kit.packed_licenses(part).items()}):
        text, _ = held.get(name, (b'', 0))
        claim(text.decode() == notice(path), '%s: %s has not that of %s' % (LICENSED, what, path))
    ran = list(kit.others)[5]
    claim('third_party/%s/license' % ran not in held, '%s: %s has that of %s' % (RUN_ONLY, what, ran))


def noted(held, part, target, what):
    said, mode = held.get(NOTE, (b'', 0))
    claim(said.decode() == 'package %s_kit\ntarget %s\nversion none\n' % (part, target) and mode & 0o777 == 0o644,
          '%s: %s says %s with the mode %o' % (NOTED, what, said, mode))


def exact(held, wanted, what):
    held = {name: one for name, one in held.items() if name != NOTE}
    for name in sorted({*held} | {*wanted}):
        claim(name in held, '%s: %s lacks %s' % (LACKS, what, name))
        claim(name in wanted, '%s: %s has %s' % (EXTRA, what, name))
        text, mode = held[name]
        claim(text == wanted[name].read_bytes(), '%s: not %s in %s' % (BYTES, name, what))
        right = stat.S_IMODE(wanted[name].stat().st_mode) | stat.S_IWUSR
        claim(stat.S_IMODE(mode) == right, '%s: %s has %o in %s, and not %o' % (
            MODE, name, stat.S_IMODE(mode), what, right))


def joined(world, kit, root):
    world.good(root, 'join', '--part', kit.name, '--part', kit.tool)
    for part in (kit.name, kit.tool):
        wanted = {'%s/%s' % (target, path): one for target in kit.targets
                  for path, one in members(root / kit.zipped(part, target)).items()}
        held = members(root / 'build' / (part + '_kit.zip'))
        differ = sorted(path for path in {*held} | {*wanted} if held.get(path, b'')[:1] != wanted.get(path, b'')[:1])
        claim(wanted and not differ, '%s: that of %s differs in %s' % (JOINED, part, ' '.join(differ)))
        differ = sorted(path for path in wanted if held[path] != wanted[path])
        claim(not differ, '%s: that of %s differs in %s' % (JOINED_MODE, part, ' '.join(differ)))


def started(world, kit, root, target):
    folder, name = world.folder('user'), kit.tool + TARGETS[target][0]
    with zipfile.ZipFile(root / kit.zipped(kit.tool, target)) as packed:
        packed.extract(name, folder)
    (folder / name).chmod(0o755)
    done = subprocess.run([str(folder / name)], cwd=folder, capture_output=True, text=True, timeout=60)
    _, far, over, *_ = kit.others.values()
    said = '%s %d' % (kit.name, kit.sum + far + over)
    claim(done.stdout.strip() == said, '%s: it says %r, and not %r' % (
        ALONE, done.stdout, said))


def refused(world, root, words, why):
    said = world.run(root, *words)
    claim(said.status != 0, '%s: %s is green: %s' % (why, words[0], said.text[-2000:]))
    return said.text


def shapes_of(root, kit):
    settings = tomllib.loads((root / '.toolchain' / 'config' / 'artifacts.toml').read_text(encoding='utf-8'))
    sources = {'{build}/' + kit.place(one['name']): one for one in settings['source']}
    found = {'a project with parts' if 'parts' in settings else 'a project with no parts'}
    found |= {'a table of compose'} if settings['compose']['headers']['headers'] else set()
    for row in settings['artifact']:
        named = {one for one in kit.others if '{%s}' % one in row.get('include', [])}
        found |= {'a source of the tests' if row.get('test') else 'a source that an artifact names'} if named else set()
        within = {one for other in settings['artifact'] for one in kit.others if other['kind'] == 'archive'
                  and '{out}/%s.a' % other['name'] in row.get('link', []) and '{%s}' % one in other['include']}
        if within - named and row.get('part', row['name']) != kit.name and not row.get('test'):
            found.add('a source in an archive of another part')
        if any(place.startswith(folder + '/') for folder in row.get('include', []) for place in sources):
            found.add('a folder of include above a source')
    found |= {'a source in a step of a kind'} if any('{%s}' % one in settings['variables']['held']
                                                     for one in kit.others) else set()
    kept = {path.name for path in (root / 'third_party').iterdir()}
    found |= {'a license in the archive of a source' if '{' in one['license'][0] else 'a license in the project'
              for one in settings['source']}
    found |= {'2 licenses in the archive of a source' for one in settings['source'] if len(one['license']) == 2}
    *_, ran, cited = kit.others
    found |= {'a source that only runs'} if '{%s}' % ran in settings['tools']['writer'] else set()
    found |= {'a source that a tool copies'} if '{%s}' % cited in str(
        settings['kinds']['copied']['steps']) else set()
    return found | ({'a folder of third_party with no source'} if kept - {*kit.others} else set())


def told(world, root, said, rows):
    checked = refused(world, root, ['license'], CHECKED)
    lost = ['%s: %s, and not %s' % (why, said[-2000:], one) for why, one in rows if one not in said]
    lost += ['%s: %s, and not %s' % (CHECKED, checked[-2000:], one) for _, one in rows if one not in checked]
    claim(not lost, *lost)


def enough(world, kit, root, pack):
    header = '%s_value.h' % kit.name
    said = refused(world, root, [*pack, '--leave', 'include/%s/%s' % (kit.name, header)], LESS)
    claim(header in said, '%s: the proof does not name %s: %s' % (LESS, header, said[-2000:]))
    proof = root / 'tests' / kit.name / 'proof.c'
    right = proof.read_text(encoding='utf-8')
    proof.write_text(right.replace('!= %d' % kit.sum, '!= %d' % (kit.sum + 1)), encoding='utf-8')
    refused(world, root, pack, FAILED)
    proof.write_text(right, encoding='utf-8')


def packed_again(world, kit, root, target, pack):
    first = (root / kit.zipped(kit.name, target)).read_bytes()
    for path in (root / 'build' / target).rglob('*'):
        if path.is_file() and 'scratch' not in path.relative_to(root).parts:
            os.utime(path, (OLD, OLD))
    world.good(root, *pack)
    claim((root / kit.zipped(kit.name, target)).read_bytes() == first, AGAIN + ': the second one differs')


def lacking(world, kit):
    root = folder_of(world, kit, faulty=True)
    said = refused(world, root, ['pack', '--part', kit.tool], BARE)
    for why, file in ((BARE, kit.tool + '_lost.h'), (TWICE, 'start.sh')):
        claim(file in said, '%s: not %s: %s' % (why, file, said[-2000:]))
    claim('has the name of a file that pack writes' in said, '%s: %s' % (MINE, said[-2000:]))
    *four, idle, ran, cited = kit.others
    told(world, root, said, [(why, UNNAMED + one) for why, one in zip((MEMBER, SOURCE, ABOVE, STEP, COPIED),
                                                                      (*four, cited))])
    claim(UNNAMED + ran not in said, '%s: %s' % (RUN_ONLY, said[-2000:]))


def apart(world, kit, root):
    settings, fresh = root / '.toolchain' / 'config' / 'artifacts.toml', root / 'build' / 'apart'
    right = settings.read_text(encoding='utf-8')
    shutil.copytree(root / 'build' / 'third_party', fresh / 'third_party')
    settings.write_text(right.replace('"uses" = ["%s"]' % kit.name, '"uses" = []'), encoding='utf-8')
    claim(settings.read_text(encoding='utf-8') != right, '%s: the rule finds no uses to change' % APART)
    commands = [['pack', '--part', kit.tool, '--out', str(fresh)]] + [['standalone_parts']] * LINUX
    for words in commands:
        said = refused(world, root, words, APART)
        claim('%s.a is not there' % kit.name in said, '%s: %s' % (APART, said[-2000:]))
    settings.write_text(right, encoding='utf-8')


def reserved(world, kit, held):
    said = world.run(world.place, 'new', str(world.place / 'none'), '--repository', 'https://example.org/a/obj',
                     '--holder', 'A', '--license', 'AGPL-3.0-only', '--language', 'c')
    names, mine = set(said.text.rpartition(': ')[2].split()), ('include', 'start.sh', kit.name, kit.tool)
    made = {path.partition('/')[0] for path in held if not path.startswith(mine)}
    claim({'license', 'readme.md'} < made, '%s: only %s' % (OURS, made))
    claim(made <= names, '%s: pack makes %s' % (RESERVED, ' '.join(sorted(made - names))))


def judges(world, *claims):
    return not world.aimed or world.aimed in claims


def aided(world, kit, root, targets):
    name = kit.name + '_aid'
    texts = {'src/%s/%s.c' % (name, name): AID.format(name=kit.name),
             '.toolchain/project.toml': (root / '.toolchain' / 'project.toml').read_text(encoding='utf-8'),
             '.toolchain/config/artifacts.toml': toml_text({'artifact': [
                 {'name': name, 'kind': 'archive', 'sources': ['src/%s/*.c' % name]}]})}
    maker = world.folder('aid', Project(name, (), tuple(texts.items())))
    for target in targets:
        world.good(maker, 'build', '--target', target)
        shutil.copyfile(maker / 'build' / target / 'scratch' / (name + '.a'),
                        root / 'build' / kit.place(list(kit.others)[4]) / (target + '.a'))


def with_parts(world, kit):
    root, here, both = folder_of(world, kit), this_target(), (kit.name, kit.tool)
    shapes = shapes_of(root, kit)
    pack = ['pack', '--part', kit.name, '--part', kit.tool]
    targets = kit.targets if judges(world, JOINED, JOINED_MODE) else [here]
    aided(world, kit, root, targets)
    for target in [] if world.aimed in LATER else targets:
        said = world.run(root, *pack, '--target', target)
        for why, one in zip((TESTED, RUN_ONLY), list(kit.others)[4:6]):
            claim(UNNAMED + one not in said.text, '%s: %s' % (why, said.text[-2000:]))
        for one in (list(kit.others)[4] + '.h', kit.name + '_aid', 'undefined symbol'):
            claim(not said.status or one not in said.text, '%s: %s' % (GIVEN, said.text[-2000:]))
        claim(said.status == 0, 'a good project gives no error: pack ended with %d: %s' % (
            said.status, said.text[-3000:]))
        proof = 'package proof: %s_kit %s' % (kit.name, 'ran' if target == here else 'built')
        claim(proof in said.lines(), '%s: pack for %s does not say "%s"' % (FAILED, target, proof))
        for part in both:
            held, what = members(root / kit.zipped(part, target)), 'the package of %s for %s' % (part, target)
            noted(held, part, target, what)
            licensed(kit, held, (part,), what)
            exact(held, wanted_of(kit, root, target, (part,)), what)
    pack = ['pack', '--part', kit.name]
    for claims, part in (
            ((RESERVED, OURS), lambda: reserved(world, kit, held)),
            ((JOINED, JOINED_MODE), lambda: joined(world, kit, root)),
            ((ALONE,), lambda: started(world, kit, root, here)),
            ((AGAIN,), lambda: packed_again(world, kit, root, here, pack)),
            ((LESS, FAILED), lambda: enough(world, kit, root, pack)),
            ((APART,), lambda: apart(world, kit, root)),
            ((BARE, TWICE, MEMBER, SOURCE, ABOVE, STEP, COPIED, RUN_ONLY, CHECKED, MINE),
             lambda: lacking(world, kit))):
        if judges(world, *claims):
            part()
    return shapes


def alone(world, kit):
    root, here, both = folder_of(world, kit, parts=False), this_target(), (kit.name, kit.tool)
    shapes = shapes_of(root, kit)
    aided(world, kit, root, [here])
    world.good(root, 'pack')
    held, what = members(root / kit.zipped(kit.name, here)), 'the package of a project with no parts'
    noted(held, kit.name, here, what)
    licensed(kit, held, both, what)
    exact(held, wanted_of(kit, root, here, both), what)
    [near, *_] = kit.others
    for path in kit.licenses(near):
        text = (root / path).read_bytes()
        (root / path).unlink()
        said = refused(world, root, ['pack'], GONE)
        told(world, root, said, [(GONE, near + ' has no license at '), (GONE, path)])
        (root / path).write_bytes(text)
    settings = root / '.toolchain' / 'config' / 'artifacts.toml'
    table = tomllib.loads(settings.read_text(encoding='utf-8'))
    table['source'][0]['license'] = []
    settings.write_text(toml_text(table), encoding='utf-8')
    said = refused(world, root, ['pack'], EMPTY)
    told(world, root, said, [(EMPTY, near + ' names no file of a license')])
    return shapes


def holds(draw, world):
    kit = draw_kit(draw)
    if world.aimed:
        return repr(sorted((alone if world.aimed in (GONE, EMPTY) else with_parts)(world, kit)))
    missed = SHAPES - with_parts(world, kit) - alone(world, kit)
    claim(not missed, '%s: not %s' % (SHAPED, ', '.join(sorted(missed))))
    print('packed for %s on a machine for %s' % (' '.join(kit.targets), this_target()))
    return repr((kit.name, kit.tool, kit.sum, kit.listed, kit.targets))
