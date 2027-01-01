# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""measured_branches writes the copy of the code that records which branches
the cases reach.

headers_probed  A public header that no source includes gets its probes from
                the tests that read it.
TABLES          What a probing finds in each file. A file with a table is seen,
                so nobody tells that it has no probe.
owned_once      The probes of C and C++ differ, so 1 header cannot have both. A
                file whose ending is of no language can have neither.
probed          Takes the layers of the leaks if 1 run shall count both.
                2 builds can compile 1 file with different flags. The file then
                gets the probes of both.
"""
from pathlib import Path

from building.c.syntax_tree_steps import EVERY, each
from core.file_classes import CODE, taken
from core.languages import language_named
from core.report import die
from instrumenting import unmeasured_files
from instrumenting.c import code_rewriter, fault_switches, refused_calls
from instrumenting.c.branch_writer import written
from instrumenting.copied_trees import copied_ones, new_tree

TABLES = ('edits', 'around', 'skips', 'decided', 'constant')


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


def owned_once(edits, root, forms):
    shared = sorted(set(edits).difference(taken(root, (CODE,), (forms.language,))))
    unnamed = [path for path in shared if not language_named(path)]
    if unnamed:
        die('the ending of these files names no language, and a source includes their code: %s. Give them the ending '
            'of a header' % ', '.join(unnamed))
    if shared:
        die('C and C++ both read a header with a function that has a body: %s. Keep only the declaration in the header'
            % ', '.join(shared))


def headers_probed(config, values, found, cut_files, forms):
    root = Path(values['root'])
    files = copied_ones(root, forms.language)
    missing = unmeasured_files.conditioned(root, files, forms.condition).difference(*found.values())
    headers = {path for path in missing if path.endswith(forms.headers)}
    if headers:
        gathered(found, [probing for probing, _ in each(
            config, values, lambda top, path, tree: forms.walked(top, path, tree, cut_files), tests=EVERY,
            picked=unmeasured_files.tests_reading(root, headers), language=forms.language)], headers)
    return unmeasured_files.told_rows(config, values, missing.difference(*found.values()))


def probed(config, values, change, forms, layers=None):
    calls, root, ships = change.calls, Path(values['root']), []
    found, failing, cut_files = {name: {} for name in TABLES}, {}, cut_files_of(config, root)
    trees = each(config, values, lambda top, path, tree: (
        forms.walked(top, path, tree, cut_files), forms.found(top, path, tree, calls)), ships=ships,
                 language=forms.language)
    _, left = fault_switches.left_out([(probing.cuts, one) for ((probing, _), _), one in zip(trees, ships)]) \
        if cut_files else ({}, {})
    gathered(found, [probing for (probing, _), _ in trees])
    found['unprobed'] = headers_probed(config, values, found, cut_files, forms)
    for file, named_parts in code_rewriter.united(root, [(one, named_parts) for (_, one), named_parts in trees]):
        failing[file[0]] = refused_calls.refused_of(values, change, file, named_parts, forms)
    owned_once(found['edits'], root, forms)
    mine = {name: {path: table for path, table in tables.items() if change.claimed(path)}
            for name, tables in found.items()}
    probes, gaps = written(root, new_tree(values, change.run), mine, failing if layers is None else layers,
                           change.first, forms)
    for path, rows in probes.items():
        mark_cuts(rows, mine['edits'][path], left.get(path, {}))
    return probes, {**gaps, **mine['unprobed']}


def mark_cuts(rows, edits, left):
    keys = sorted((key for key, one in edits.items() if one[0] != 'macro'), key=lambda key: (edits[key][1], key[0]))
    for key, row in zip(keys, rows):
        if key in left:
            row['cut'] = sorted(left[key])
