# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""branch_coverage writes a copy of the code that records which branches the cases
reach.

gets_probes     A file gets probes only if each group that tests it runs. Else
                the report would blame the groups that run.
headers_probed  A public header that no source includes gets its probes from
                the tests that read it.
csharp_probed   The rows and the copies of the files of C#. They have no layer.
probed          Takes the layers of the leaks if 1 run shall count both.
                2 builds can compile 1 file with different flags. The file then
                gets the probes of both.
"""
from pathlib import Path

from building.syntax_tree_steps import EVERY, each
from core.file_classes import CODE, taken
from core.report import die
from core.settings import part_of
from instrumenting import code_rewriter, csharp_rewriter, failing_calls, fault_switches, unmeasured_files
from instrumenting.branch_probes import walked
from instrumenting.branch_writer import parts, written


def gets_probes(config, path, named, claimed=None):
    top, _, inner = path.partition('/')
    if named and not (top in ('src', 'include') and part_of(config, inner) in named):
        return False
    return not claimed or claimed(path)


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


def probed(config, values, named=(), claimed=None, layers=None, kinds=()):
    calls, root, ships = failing_calls.failing_calls(config, values), Path(values['root']), []
    found, failing, cut_files = {'edits': {}, 'skips': {}, 'decided': {}}, {}, cut_files_of(config, root)
    trees = each(config, values, lambda top, path, tree: (walked(top, path, tree, cut_files),
                                                             code_rewriter.found(top, path, tree, calls)), ships=ships)
    _, left = fault_switches.left_out([(probing.cuts, one) for ((probing, _), _), one in zip(trees, ships)]) \
        if cut_files else ({}, {})
    gathered(found, [probing for (probing, _), _ in trees])
    found['unprobed'] = headers_probed(config, values, found, cut_files)
    for (name, used, declared, _), named_parts in code_rewriter.united([(one, named_parts) for (_, one),
                                                                        named_parts in trees]):
        failing[name] = failing_calls.layer((root / name).read_bytes(), used, declared, calls, named_parts,
                                           Path(name).as_posix())
    edits, skips, decided, missing = [{path: table for path, table in tables.items()
                                       if gets_probes(config, path, named, claimed)} for tables in found.values()]
    probes, gaps = written(root, code_rewriter.new_tree(values, 'branches'), edits, skips,
                           failing if layers is None else layers, decided)
    more, copies = csharp_probed(config, values, (calls, kinds, probes),
                                 lambda path: gets_probes(config, path, named, claimed))
    for path, rows in probes.items():
        mark_cuts(rows, edits[path], left.get(path, {}))
    return {**probes, **more}, {**gaps, **missing}, copies


def csharp_probed(config, values, given, claimed):
    calls, kinds, probes = given
    results = failing_calls.results_of_calls(calls)
    measured = [path for path in taken(Path(values['root']), (CODE,), ('csharp',)) if claimed(path)]
    rows, paths = csharp_rewriter.copied_csharp(config, values, 'branches', results, measured, kinds)
    csharp_rewriter.finished(config, values, 'branches', results, kinds, parts({**probes, **rows}))
    return rows, paths


def mark_cuts(rows, edits, left):
    keys = sorted((key for key, one in edits.items() if one[0] != 'macro'), key=lambda key: (edits[key][1], key[0]))
    for key, row in zip(keys, rows):
        if key in left:
            row['cut'] = sorted(left[key])
