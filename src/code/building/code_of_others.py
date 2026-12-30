# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""code_of_others finds the code of others that a package contains, and the
license of each. The settings of what is in the package decide, and no license
that happens to be there.

makers          The name of each [[source]] and of each folder of third_party.
maker_places    The texts that name the files of each maker in a setting. The
                folder of a source differs for each target.
packed_in       The artifacts whose code is in the package. An archive goes
                into what links it. A library stays a file of its own, so a
                link with it adds nothing.
setting_texts   All that an artifact reads. The steps of a kind can read the
                files of a source too, so their text counts.
contained       The makers whose code is in a package. A folder of include
                above the files of a maker counts, since a source can read each
                file below it.
unlisted        A license that a part does not state, or that its settings
                state and that is not there.
licenses        The licenses that go into the package, and each fault.
ENDED           After the name of a maker. Else a longer name that starts with
                it counts as this maker.
"""
import json
import re
from pathlib import Path

from building.project_parts import artifacts, is_kind
from building.step_inputs import output_of, planned
from core.files import files
from core.settings import project_name
from core.variables import expand, expanded, located

ENDED = r'(?![\w.-])'


def license_of(maker):
    return 'third_party/%s/license' % maker


def makers(config, paths):
    folders = {path.split('/')[1] for path in paths if path.startswith('third_party/') and path.count('/') > 1}
    return sorted(folders | {source['name'] for source in config.get('source', [])})


def maker_places(config, values):
    root = Path(values['root'])
    kept = [path.relative_to(root).as_posix() for path in (root / 'third_party').rglob('*') if path.is_file()]
    found = {maker: {'third_party/' + maker} for maker in makers(config, kept)}
    for source in config.get('source', []):
        found[source['name']] |= {'{%s}' % source['name'], source['into'], values[source['name']]}
        found[source['name']] |= {expand(source['into'], {**values, **row, 'target': target})
                                  for target, row in config['targets'].items()}
    return found


def packed_in(config, view, values):
    root, out = Path(values['root']), Path(values['out'])
    made = {output_of(config, values, one)[1].resolve(): one for one in artifacts(config)}
    waiting, found = [one for one in artifacts(view) if not one.get('test')], []
    assets = [out / asset for table in view.get('compose', {}).values() for asset in table.get('assets', [])]
    waiting += [made[path.resolve()] for path in assets if path.resolve() in made]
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


def setting_texts(artifact, kind, mine):
    stated = [text for key in ('inputs', 'beside') for text in expanded(artifact.get(key, []), mine)]
    read = [text for key in ('sources', 'link', 'archives', 'manifest', 'flags', 'defines') for text in mine[key]]
    return [json.dumps(kind), *stated, *read], expanded(artifact.get('include', []), mine)


def contained(config, view, values):
    texts, above = [], set()
    for artifact, kind, mine in packed_in(config, view, values):
        read, folders = setting_texts(artifact, kind, mine)
        texts += read + folders
        above |= {located(folder, values).resolve() for folder in folders}
    for table in view.get('compose', {}).values():
        start = expand(table.get('from', ''), values)
        texts += [start] + [(Path(start) / pattern).as_posix() for pattern in table.get('headers', [])]
    return [maker for maker, places in maker_places(config, values).items()
            if any(re.search(re.escape(place) + ENDED, text) for place in places for text in texts)
            or above.intersection(folder for place in places for folder in located(place, values).resolve().parents)]


def unlicensed(names, given):
    return ['%s is not there: write the license of %s in it' % (license_of(name), name)
            for name in names if license_of(name) not in given]


def unlisted(config, view, values):
    root, listed, package = Path(values['root']), view.get('third_party'), project_name(view)
    if listed is None:
        return []
    given = files(root, map(license_of, listed))
    found = ['%s has code of %s, and its third_party in [parts] does not name %s' % (package, name, name)
             for name in contained(config, view, values) if license_of(name) not in given]
    return found + unlicensed([name for name in listed if not files(root, [license_of(name)])], given)


def licenses(config, view, values):
    root, needed = Path(values['root']), contained(config, view, values)
    wrong = unlicensed(needed, files(root, map(license_of, needed))) + unlisted(config, view, values)
    return files(root, map(license_of, view.get('third_party', ['*']))), list(dict.fromkeys(wrong))
