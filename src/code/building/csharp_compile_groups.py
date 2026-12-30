# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""csharp_compile_groups tells which files of C# compile together, from the
artifacts of the project.

csharp_groups_of  A check reads the code before a build. So a library that the
                  build makes is not there, and its sources take its place.
read_csharp       What a check asks for each group. The tests are not read.
games_of          The code that a user gets or that an engine runs, also
                  through a link. No setting names it: such a statement could
                  be false, and nobody would see it.
unused            A file that no artifact compiles has no types, so no check
                  reads it.
"""
from pathlib import Path

from building.project_parts import artifacts
from building.step_inputs import output_of
from core.files import files, ours
from core.report import die
from core.variables import expanded
from syntax.csharp.csharp_program import ask_csharp_all

END = '.cs'


def csharp_groups_of(config, values):
    root, made, found = Path(values['root']).resolve(), {}, []
    runtime = [Path(path).resolve() for path in expanded(['{csharp_test_sources}'], values)]
    inside = [path.relative_to(root).as_posix() for path in runtime if path.is_relative_to(root)]
    runtime = [path.relative_to(root).as_posix() if path.is_relative_to(root) else path.as_posix() for path in runtime]
    for artifact in artifacts(config):
        mine, output = output_of(config, values, artifact)
        paths = [path for path in files(root, expanded(artifact['sources'], mine)) if path.endswith(END)]
        if not paths:
            continue
        others = list(values['csharp_usings'])
        if artifact.get('test') and artifact['kind'] == 'csharp_program':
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
            'program': group['artifact']['kind'] == 'csharp_program', **more}


def outside_of(config, values):
    layer = config.get('csharp', {}).get('outside', '')
    if not isinstance(layer, str) or values['libraries'] and not layer:
        die('[csharp] references names libraries of the outside: write the layer that uses them, outside = '
            '"src/<folder>"')
    return {'wrapper': layer, 'libraries': [Path(path).stem for path in values['libraries']]}


def read_csharp(config, values):
    limits = {name: value for name, value in config['style']['csharp'].items() if isinstance(value, int)}
    given = dict(outside_of(config, values), limits=limits, constructs=config['style']['csharp']['constructs'],
                 framework=config.get('csharp', {}).get('framework', ''))
    asked, seen = [], set()
    for group in csharp_groups_of(config, values):
        fresh = [path for path in group['files'] if path not in seen and not path.startswith('tests/')]
        seen.update(fresh)
        asked += [request_of(group, mode='check', written=fresh, **given)] if fresh else []
    return ask_csharp_all(config, values, asked)


def games_of(config, values):
    engine = {path for answer in read_csharp(config, values) for path in answer['engine']}
    wholes = [(group, {*group['files'], *group['others']}) for group in csharp_groups_of(config, values)]
    return {path for group, whole in wholes if not group['artifact'].get('test') or whole & engine for path in whole}


def unused(config, values):
    known = {path for group in csharp_groups_of(config, values) for path in group['files']}
    known.update(files(Path(values['root']), config.get('csharp', {}).get('rules', [])))
    return ['%s: no artifact compiles this file, so no check reads it' % path for path in ours(Path(values['root']))
            if path.endswith(END) and path not in known]
