# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""dependencies copies the files of a different project into this one, after a
check of the sha256 of each against the list of that project.

list_digests    A line of the list is a digest and a file, or a key and a
                value, for example the version of the project.
copies          Checks all the files before take writes 1 of them, so a
                refusal changes nothing.
take            The keys of [[agree]] must be the same in the lists, for
                example when 2 projects hold the same third project.
"""
import re

from core.files import sha256
from core.report import die
from core.tool_commands import run
from core.variables import expand, expanded, located

DIGEST = re.compile(r'[0-9a-f]{64}')


def list_digests(path):
    keys, digests = {}, {}
    for line in path.read_text(encoding='utf-8').splitlines():
        head, _, rest = line.partition(' ')
        if DIGEST.fullmatch(head):
            digests[rest.strip()] = head
        elif head:
            keys[head] = rest.strip()
    return keys, digests


def copies(found):
    out = []
    for taken in found.values():
        for file, digest in taken['digests'].items():
            source, copy = taken['source'] / file, taken['into'] / file
            if copy.is_file() and sha256(copy.read_bytes()) == digest:
                continue
            if not source.is_file():
                die('%s is not there' % source.as_posix())
            if sha256(source.read_bytes()) != digest:
                die('refused: %s is not what %s states' % (source.as_posix(), taken['listing'].as_posix()))
            out.append((copy, source.read_bytes()))
    return out


def take(config, values):
    found = {}
    for dependency in config.get('dependency', []):
        if 'make' in dependency:
            run(expanded(dependency['make'], values), values['root'])
        source, into = located(dependency['from'], values), located(dependency['into'], values)
        listing = source / expand(dependency['list'], values)
        values[dependency['name']] = into.as_posix()
        if dependency.get('optional') and not source.is_dir():
            print('not taken: %s is not there' % source.as_posix())
            continue
        if not listing.is_file() and not dependency.get('optional'):
            die('%s is not there' % listing.as_posix())
        if not listing.is_file():
            print('not taken: %s is not there' % listing.as_posix())
            continue
        keys, digests = list_digests(listing)
        found[dependency['name']] = {'source': source, 'listing': listing, 'into': into, 'keys': keys,
                                     'digests': digests}
    for rule in config.get('agree', []):
        said = {key: found[key.split('.')[0]]['keys'].get(key.split('.')[1], '')[:rule['length']]
                for key in rule['keys'] if key.split('.')[0] in found}
        if len(set(said.values())) > 1:
            die('refused: the dependencies do not agree: ' + ', '.join('%s %s' % pair for pair in said.items()))
    for path, data in copies(found):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    for name, taken in found.items():
        print('taken: %s, %s' % (name, ', '.join('%s %s' % pair for pair in taken['keys'].items())))
