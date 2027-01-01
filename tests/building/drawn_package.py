# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_package gives packages and package_licenses the project that they pack.
Both rules draw it in the same way.

Kit       2 parts. The tool links the archive of the library, so its package
          has the code of near too, and only the settings of the library name
          near. The tool names far, and a folder above over. A kind of the
          project names held through a variable. Each target has a folder of its
          own for held, and the license there has its own text. No package has
          the code of idle, since only a program of the tests reads it. That
          kind also starts a program of ran, which only runs, and writes a text
          of cited.
IN        Where the licenses of each source are: in its archive, or in the
          project if the archive has none. An archive can hold code of others
          with a license of its own.
SPARE     A project also has files that a package must not have: a header that
          no pattern names, and a program of the tests.
shapes_of  What the settings of the project have, read back from its files. A
          rule breaks if a shape that it needs is not there, since a good result
          would then say less than its claims.
targets   This machine and 1 more.
judges    A run with a planted fault needs only the parts with its claim. Those
          of LATER in packages read no good package.
refused   A pack that cannot hold what it must stops, and names it. A rule has
          all such faults in 1 pack, since that must tell each one.
summed    A zip as pack ends it: its comment is the digest of all bytes before.
"""
import dataclasses
import hashlib
import io
import json
import platform
import tomllib
import zipfile

from projects.claims import need_refusal
from projects.put_files import put_text
from projects.small_projects import SETTINGS, Project
from projects.toml_text import toml_text, written

UNNAMED = 'its third_party in [parts] does not name '
IN = (['{%s}/NOTICE', '{%s}/inner/COPYING'], ['third_party/%s/license'], *[['{%s}/NOTICE']] * 5)
TARGETS = {'x86_64-windows-gnu': ('.exe', '.dll'), 'aarch64-windows-gnu': ('.exe', '.dll'),
           'x86_64-linux-gnu': ('', '.so'), 'aarch64-linux-gnu': ('', '.so')}
WRITES = ('import pathlib, sys; _, output, tool, *texts = map(pathlib.Path, sys.argv); '
          'assert tool.is_file(); output.write_bytes(b"".join(one.read_bytes() for one in texts))')
NOTE = 'package.txt'
PROCESSORS = {'AMD64': 'x86_64', 'ARM64': 'aarch64'}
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
        _, _, over, held, *_ = self.others
        return 'third_party/%s%s' % ({over: 'outer/', held: '{target}/'}.get(one, ''), one)

    def licenses(self, one):
        paths = IN[list(self.others).index(one)] if one in self.others else IN[1]
        return [(path % one).replace('{%s}' % one, 'build/' + self.place(one)) for path in paths]

    def packed_licenses(self, part, target):
        return {'third_party/%s/license%s' % (one, '_%d' % at if at > 1 else ''): path.replace('{target}', target)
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
    return '\n[%s]\n%s' % (name, ''.join('%s = %s\n' % (json.dumps(key), written(one)) for key, one in table.items()))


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
    said = '%s %d' % (kit.name, kit.sum + sum(list(kit.others.values())[1:3]))
    starts = {'run': [{'run': ['{package}/%s{exe}' % kit.tool], 'claims': {'status': 0, 'line': [said]}}]}
    if not parts:
        return text + table_text('package', {**proof, **starts})
    if faulty:
        text += table_text('compose.lost', {'headers': ['include/*/%s_lost.h' % kit.tool], 'part': kit.tool})
    for part, uses in ((kit.name, []), (kit.tool, [kit.name])):
        text += table_text('parts.' + part, {'name': part + '_kit', 'folder': part, 'uses': uses,
                                             'third_party': listed[part]})
    return text + table_text('parts.%s.package' % kit.name, proof) + table_text(
        'parts.%s.package' % kit.tool, {**starts, **(proof if faulty else {})})


def draw_kit(draw):
    name, tool, near, far, over, held, idle, ran, cited = (draw.word() for _ in range(9))
    number, extra = 1 + draw.below(1000), [draw.word() for _ in range(1 + draw.below(2))]
    others = {one: draw.below(1000) for one in (near, far, over, held, idle, ran, cited)}
    words = {'name': name, 'upper': name.upper(), 'number': number, 'near': near, 'far': far, 'over': over,
             'idle': idle, 'upper_idle': idle.upper(), 'idle_number': others[idle],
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
    for one, target in ((one, target) for one in kit.others for target in kit.targets):
        fetched = root / 'build' / kit.place(one).replace('{target}', target)
        fetched.mkdir(parents=True, exist_ok=True)
        put_text(fetched / (one + '.h'), 'enum { %s = %d };\n' % (one.upper(), kit.others[one]))
        put_text(fetched / 'fetched.txt', 'a' * 64)
        for name in ('', '.exe'):
            put_text(fetched / (one + name), 'a program')
            (fetched / (one + name)).chmod(0o755)
        for path in [path.replace('{target}', target) for path in kit.licenses(one) if path.startswith('build/')]:
            (root / path).parent.mkdir(exist_ok=True)
            put_text(root / path, notice(path))
    (root / 'src' / kit.tool / 'start.sh').chmod(0o755)
    return root


def refused(world, root, words, why, *texts):
    said = world.run(root, *words)
    need_refusal(said, why, *texts)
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
    found |= {'a source with a folder for each target' for one in settings['source'] if '{target}' in one['into']}
    found |= {'2 licenses in the archive of a source' for one in settings['source'] if len(one['license']) == 2}
    *_, ran, cited = kit.others
    found |= {'a source that only runs'} if '{%s}' % ran in settings['tools']['writer'] else set()
    found |= {'a source that a tool copies'} if '{%s}' % cited in str(
        settings['kinds']['copied']['steps']) else set()
    return found | ({'a folder of third_party with no source'} if kept - {*kit.others} else set())


def judges(world, *claims):
    return not world.aimed or world.aimed in claims


def written_zip(rows):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as packing:
        for name, data, mode in rows:
            member = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            member.external_attr = mode << 16
            packing.writestr(member, data, zipfile.ZIP_DEFLATED)
    return out.getvalue()


def summed(data):
    return data[:-2] + b'\x40\0' + hashlib.sha256(data[:-2]).hexdigest().encode()
