# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""compile_groups tells which files of C# compile together, from the artifacts of
the project.

csharp_groups_of  A check reads the code before a build. So a library that the
                  build makes is not there, and its sources take its place.
read_csharp       What a check asks for each group. The tests are not read.
"""
from pathlib import Path

from building.project_parts import artifacts
from building.step_inputs import output_of
from core.files import files
from core.report import die
from core.variables import expanded
from syntax.csharp.csharp_program import ask_csharp_all

END = '.cs'


def runtime_of(values):
    root, paths = Path(values['root']).resolve(), expanded(['{csharp_test_sources}'], values)
    found = [Path(path).resolve() for path in paths]
    return [path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix() for path in found]


def csharp_groups_of(config, values):
    root, made, found = Path(values['root']).resolve(), {}, []
    runtime = runtime_of(values)
    inside = [path for path in runtime if not Path(path).is_absolute()]
    for artifact in artifacts(config):
        mine, output = output_of(config, values, artifact)
        paths = [path for path in files(root, expanded(artifact['sources'], mine)) if path.endswith(END)]
        if not paths:
            continue
        others = list(values['csharp_usings'])
        if artifact.get('test') and artifact['kind'] == 'program.csharp':
            paths = paths + inside
            others += [path for path in runtime if path not in inside]
        references = list(values['system_libraries'] + values['libraries'])
        for link in expanded(artifact.get('link', []), mine):
            known = made.get(Path(root, link).resolve())
            others += known if known else []
            references += [] if known else [link]
            if not known and not Path(root, link).is_file():
                die('the artifact %s links %s, and no artifact before it makes that file' % (mine['name'], link))
        made[output.resolve()] = paths + others
        found.append({'artifact': artifact, 'files': paths, 'others': list(dict.fromkeys(others)),
                      'references': list(dict.fromkeys(references))})
    return found


def request_of(group, **more):
    return {'files': group['files'] + group['others'], 'references': group['references'],
            'program': group['artifact']['kind'] == 'program.csharp', **more}


def read_csharp(config, values):
    limits = {name: value for name, value in config['style']['csharp'].items() if isinstance(value, int)}
    given = {'limits': limits, 'constructs': config['style']['csharp']['constructs']}
    asked, seen = [], set()
    for group in csharp_groups_of(config, values):
        fresh = [path for path in group['files'] if path not in seen and not path.startswith('tests/')]
        seen.update(fresh)
        libraries = [Path(path).stem for path in group['references'] if path not in values['system_libraries']]
        asked += [request_of(group, mode='check', written=fresh, libraries=libraries, **given)] if fresh else []
    return ask_csharp_all(config, values, asked)
