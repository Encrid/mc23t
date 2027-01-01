# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""code_of_others finds the code of others that a package contains, and the
license of each. The settings of what is in the package decide, and no license
that happens to be there.

member_of       The place of a license in the package. A source with code of
                others in it has more than 1, and each one gets a number.
license_files   The files of each maker: a [[source]] or a folder of
                third_party. The key license of a source names them, so no copy
                of a license can differ from its source.
maker_places    The texts that name the files of each maker in a setting. The
                folder of a source differs for each target.
packed_in       The artifacts whose code is in the package. An archive goes
                into what links it. A library stays a file of its own, so a
                link with it adds nothing.
setting_texts   All that an artifact reads. The steps of a kind can read the
                files of a source too, also through a variable of the project.
                A tool of [tools] only runs, so its source is not in it.
contained       The makers whose code is in a package. A folder of include
                above the files of a maker counts, since a source can read each
                file below it.
unlisted        A source that is in the package of a part and that its settings
                do not name, or a name that nothing has.
licenses        The licenses that go into the package. A source that is only a
                tool of the build has none there.
ENDED           After the name of a maker. Else a longer name that starts with
                it counts as this maker.
"""
import json
import re
from pathlib import Path

from building.project_parts import artifacts, is_kind
from building.step_inputs import output_of, planned
from core.settings import project_name
from core.variables import NAME, expand, expanded, located, under
from fetching.fetch import license_paths

ENDED = r'(?![\w.-])'


def member_of(maker, number=1):
    return 'third_party/%s/license%s' % (maker, '_%d' % number if number > 1 else '')


def kept_folders(paths):
    return sorted({path.split('/')[1] for path in paths if path.startswith('third_party/') and path.count('/') > 1})


def license_files(config, values, paths):
    root, named = Path(values['root']), {one['name']: license_paths(one, values) for one in config.get('source', [])}
    found = {maker: [root / member_of(maker)] for maker in kept_folders(paths) if maker not in named}
    return {**found, **named}


def on_disk(root):
    return [path.relative_to(root).as_posix() for path in (root / 'third_party').rglob('*') if path.is_file()]


def maker_places(config, values):
    found = {maker: {'third_party/' + maker} for maker in kept_folders(on_disk(Path(values['root'])))}
    for source in config.get('source', []):
        places = found.setdefault(source['name'], set())
        places |= {'{%s}' % source['name'], source['into'], values[source['name']]}
        places |= {expand(source['into'], {**values, **row, 'target': target})
                   for target, row in config['targets'].items()}
    return found


def packed_in(config, view, values):
    root = Path(values['root'])
    made = {output_of(config, values, one)[1].resolve(): one for one in artifacts(config)}
    waiting, found = [one for one in artifacts(view) if not one.get('test')], []
    while waiting:
        artifact = waiting.pop()
        if artifact in [one for one, _, _ in found]:
            continue
        kind, mine = planned(config, values, artifact)
        found.append((artifact, kind, mine))
        taken = [path for key in ('inputs', 'beside') for path in expanded(artifact.get(key, []), mine)]
        whole = [made.get((root / path).resolve()) for path in taken + mine['sources'] + mine['archives']]
        linked = [made.get((root / path).resolve()) for path in mine['link']]
        waiting += [one for one in whole if one] + [one for one in linked if one and not is_kind(one, 'library')]
    return found


def own_values(whole, names, values):
    left, out = [(whole, 0, ())], []
    while left:
        text, at, above = left.pop()
        found = next((m for m in NAME.finditer(text, at) if m.group(1) in names), None)
        out.append(text[at:found.start() if found else len(text)])
        if found:
            value = values[found.group(1)]
            left += [(text, found.end(), above), (value if isinstance(value, str) else json.dumps(value), 0,
                                                  under(found.group(1), above))]
    return ''.join(out)


def setting_texts(config, artifact, kind, mine):
    stated = [text for key in ('inputs', 'beside') for text in expanded(artifact.get(key, []), mine)]
    read = [text for key in ('sources', 'link', 'archives', 'manifest', 'flags', 'defines') for text in mine[key]]
    steps = own_values(json.dumps(kind), {*config.get('variables', {})}, mine)
    return [steps, *stated, *read], expanded(artifact.get('include', []), mine)


def contained(config, view, values):
    texts, above = [], set()
    for artifact, kind, mine in packed_in(config, view, values):
        read, folders = setting_texts(config, artifact, kind, mine)
        texts += read + folders
        above |= {located(folder, values).resolve() for folder in folders}
    for table in view.get('compose', {}).values():
        start = expand(table.get('from', ''), values)
        texts += [start] + [(Path(start) / pattern).as_posix() for pattern in table.get('headers', [])]
    return [maker for maker, places in maker_places(config, values).items()
            if any(re.search(re.escape(place) + ENDED, text) for place in places for text in texts)
            or above.intersection(folder for place in places for folder in located(place, values).resolve().parents)]


def unlisted(config, view, values):
    listed, package = view.get('third_party'), project_name(view)
    if listed is None:
        return []
    known = license_files(config, values, on_disk(Path(values['root'])))
    found = ['%s has code of %s, and its third_party in [parts] does not name %s' % (package, name, name)
             for name in contained(config, view, values) if name not in listed]
    return found + ['third_party of %s in [parts] names %s, and no [[source]] and no folder has that name' % (
        package, name) for name in listed if name not in known]


def licenses(config, view, values):
    known = license_files(config, values, on_disk(Path(values['root'])))
    given = view.get('third_party')
    if given is None:
        sources = {source['name'] for source in config.get('source', [])}
        given = {*known} - sources | {*contained(config, view, values)}
    return {member_of(maker, number): path for maker in sorted(given) if maker in known
            for number, path in enumerate(known[maker], 1)}
