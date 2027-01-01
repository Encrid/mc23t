# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_copy gives 1 run its own version of the C sources.

BUILT         The calls that always can fail.
DROPPED       C has no kind of its own beside memory.
HOLD          A call can wait until another one runs.
FORMS         What C++ writes in a different way.
changed_copy  Gives the branches that it measures, those that it cannot
              measure, and the files that it counts.
"""
from pathlib import Path

from core.own_writes import data_written
from instrumenting.c import branch_probes, branch_writer, code_rewriter, counted_calls, measured_branches
from instrumenting.c import refused_calls
from instrumenting.c.language_forms import Forms
from instrumenting.copied_trees import new_tree
from instrumenting.unmeasured_files import CONDITION

BUILT = {'malloc': 'nullptr', 'calloc': 'nullptr', 'realloc': 'nullptr', 'aligned_alloc': 'nullptr',
         'strdup': 'nullptr', 'strndup': 'nullptr', 'GetProcAddress': 'nullptr', 'dlsym': 'nullptr'}
DROPPED = ()
HOLD = True
FORMS = Forms('c', ('.h',), 'mtc_h%d_', '', (), branch_probes.walked, code_rewriter.found,
              lambda layer, declared: layer, branch_writer.TOP, branch_writer.MAP, branch_writer.WRAPS,
              CONDITION)


def changed_copy(config, values, change, forms=FORMS):
    root, where = Path(values['root']), new_tree(values, change.run)
    layers = counted_calls.counting_layers(config, values, change, forms) if change.kinds else None
    counting = [path for path, layer in (layers or {}).items() if layer[1]]
    if change.measures:
        return (*measured_branches.probed(config, values, change, forms, layers), counting)
    layers = refused_calls.refusing_layers(config, values, change, forms) if layers is None else layers
    code_rewriter.copy_area(root, where, layers)
    for path, layer in layers.items():
        if layer[1]:
            data_written(where / path, code_rewriter.layered((root / path).read_bytes(), layer))
    return {}, {}, counting
