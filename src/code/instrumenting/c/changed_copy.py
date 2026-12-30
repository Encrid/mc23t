# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_copy gives 1 run its own version of the C sources.

BUILT         The calls that always can fail.
DROPPED       C has no kind of its own beside memory.
HOLD          A call can wait until another one runs.
changed_copy  Gives the branches that it measures, those that it cannot
              measure, and the files that it counts.
"""
from pathlib import Path

from instrumenting.c import code_rewriter, counted_calls, measured_branches, refused_calls
from instrumenting.copied_trees import new_tree

BUILT = {'malloc': 'nullptr', 'calloc': 'nullptr', 'realloc': 'nullptr', 'aligned_alloc': 'nullptr',
         'strdup': 'nullptr', 'strndup': 'nullptr', 'GetProcAddress': 'nullptr', 'dlsym': 'nullptr'}
DROPPED = ()
HOLD = True


def changed_copy(config, values, change):
    root, where = Path(values['root']), new_tree(values, change.run)
    layers = counted_calls.counting_layers(config, values, change) if change.kinds else None
    counting = [path for path, layer in (layers or {}).items() if layer[1]]
    if change.measures:
        return (*measured_branches.probed(config, values, change, layers), counting)
    layers = refused_calls.refusing_layers(config, values, change.calls) if layers is None else layers
    code_rewriter.copy_area(root, where, layers)
    for path, layer in layers.items():
        if layer[1]:
            (where / path).write_bytes(code_rewriter.layered((root / path).read_bytes(), layer))
    return {}, {}, counting
