# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""project_parts divides a project into the parts that it releases apart.

ranked          The parts in the order of their uses, so a part can link a
                library of a part that it uses.
needed          The named parts, and each part that they use.
parts_config    The configuration with only these parts. Each variant keeps
                the part of its own row.
viewed          The configuration of 1 part as the configuration of a project,
                so the package of a part and of a project have 1 code.
"""
import graphlib

from core.report import die, known


def artifacts(config):
    defaults, found = config.get('module', {}), []
    for row in [dict(defaults, **module) for module in config.get('modules', [])] + config.get('artifact', []):
        found += [row] + [dict(row, **variant) for variant in row.get('variants', [])]
    rank = ranked(config)
    return sorted(found, key=lambda artifact: rank.get(artifact.get('part'), 0))


def ranked(config):
    uses = {part: table.get('uses', []) for part, table in config.get('parts', {}).items()}
    try:
        return {part: rank for rank, part in enumerate(graphlib.TopologicalSorter(uses).static_order())}
    except graphlib.CycleError as cycle:
        die('the uses of the parts make a cycle: %s' % ' '.join(cycle.args[1]))


def part_table(config, part):
    parts = config.get('parts', {})
    for name in [part] + parts.get(part, {}).get('uses', []):
        if name not in parts:
            die('no part %s; the parts: %s' % (name, ' '.join(parts)))
    table = known(parts[part], 'part', '[parts.%s]' % part)
    missing = [key for key in ('name', 'folder', 'uses', 'third_party') if key not in table]
    if missing:
        die('[parts.%s] states no %s' % (part, missing[0]))
    return table


def check_parts(config):
    parts = config.get('parts', {})
    for part in parts:
        part_table(config, part)
    tables = [(artifact['name'], artifact) for artifact in artifacts(config)]
    tables += [('[compose.%s]' % name, table) for name, table in config.get('compose', {}).items()
               if isinstance(table, dict)]
    for name, table in tables:
        if parts and 'part' not in table:
            die('%s states no part, and the project has parts' % name)
        if 'part' in table and table['part'] not in parts:
            die('%s states the part %s, and [parts] does not have it' % (name, table['part']))


def needed(config, parts):
    found, waiting = set(), list(parts)
    while waiting:
        part = waiting.pop()
        if part not in found:
            found.add(part)
            waiting += part_table(config, part)['uses']
    return found


def parts_config(config, parts):
    return dict(config, module={}, modules=[],
                artifact=[dict(artifact,
                               variants=[]) for artifact in artifacts(config) if artifact.get('part') in parts],
                compose={name: table for name, table in config.get('compose', {}).items()
                         if isinstance(table, dict) and table.get('part') in parts})


def viewed(config, part):
    table = part_table(config, part)
    return dict(parts_config(config, {part}), project={'name': table['name']}, package=table.get('package', {}),
                third_party=table['third_party'], readme='docs/usage/%s.md' % table['folder'])


def views(config, parts):
    return [viewed(config, part) for part in parts or config.get('parts', {})] or [config]
