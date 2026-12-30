# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""measured_branches writes the copy of the code of C that records which branches
the cases reach.

headers_probed  A public header that no source includes gets its probes from
                the tests that read it.
probed          Takes the layers of the leaks if 1 run shall count both.
                2 builds can compile 1 file with different flags. The file then
                gets the probes of both.
"""
from pathlib import Path

from building.c.syntax_tree_steps import EVERY, each
from core.report import die
from instrumenting.c import code_rewriter, fault_switches, refused_calls, unmeasured_files
from instrumenting.c.branch_probes import walked
from instrumenting.c.branch_writer import written
from instrumenting.copied_trees import new_tree


def cut_files_of(config, root):
    cuts = config.get('branch_coverage', {}).get('cuts', [])
    for file in cuts:
        if not (root / file).is_file():
            die('.toolchain/project.toml: [branch_coverage] cuts names no file: %s' % file)
    return cuts


def gathered(found, probings, only=None):
    for probing in probings:
        for name, tables in found.items():
            for path, table in getattr(probing, name).items():
                if only is None or path in only:
                    tables.setdefault(path, type(table)()).update(table)


def headers_probed(config, values, found, cut_files):
    root = Path(values['root'])
    missing = unmeasured_files.conditioned(root).difference(*found.values())
    headers = {path for path in missing if path.endswith('.h')}
    if headers:
        gathered(found, [probing for probing, _ in each(
            config, values, lambda top, path, tree: walked(top, path, tree, cut_files), tests=EVERY,
            picked=unmeasured_files.tests_reading(root, headers))], headers)
    return unmeasured_files.rows_of(config, values, missing.difference(*found.values()))


def probed(config, values, change, layers=None):
    calls, root, ships = change.calls, Path(values['root']), []
    found, failing, cut_files = {'edits': {}, 'skips': {}, 'decided': {}}, {}, cut_files_of(config, root)
    trees = each(config, values, lambda top, path, tree: (walked(top, path, tree, cut_files),
                                                             code_rewriter.found(top, path, tree, calls)), ships=ships)
    _, left = fault_switches.left_out([(probing.cuts, one) for ((probing, _), _), one in zip(trees, ships)]) \
        if cut_files else ({}, {})
    gathered(found, [probing for (probing, _), _ in trees])
    found['unprobed'] = headers_probed(config, values, found, cut_files)
    for (name, used, declared, _), named_parts in code_rewriter.united([(one, named_parts) for (_, one),
                                                                        named_parts in trees]):
        failing[name] = refused_calls.layer((root / name).read_bytes(), used, declared, calls, named_parts,
                                           Path(name).as_posix())
    edits, skips, decided, missing = [{path: table for path, table in tables.items()
                                       if change.claimed(path)} for tables in found.values()]
    probes, gaps = written(root, new_tree(values, change.run), edits, skips,
                           failing if layers is None else layers, decided, change.first)
    for path, rows in probes.items():
        mark_cuts(rows, edits[path], left.get(path, {}))
    return probes, {**gaps, **missing}


def mark_cuts(rows, edits, left):
    keys = sorted((key for key, one in edits.items() if one[0] != 'macro'), key=lambda key: (edits[key][1], key[0]))
    for key, row in zip(keys, rows):
        if key in left:
            row['cut'] = sorted(left[key])
