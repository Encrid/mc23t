# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""cxx_constructs reads the syntax trees of the sources of C++, and checks what
no text shows: each construct, and the calls of the whole project.

[style.cxx] of toolchain.toml lists the constructs that the guide allows, by
the names of clang. So a construct that nobody thought of is a fault too.

own_calls   Only the library calls a function of a class of an adapter.
"""
from pathlib import Path

from building.build_setup import ready
from building.c.code_trees import code_of
from checks.c.call_graph import faults, graph_of, line_of, name_untold
from checks.cxx.files_of_artifacts import library_headers, marked_types
from core.arguments import OF_BUILD, arguments
from core.file_classes import CODE, none_of, taken
from core.report import report
from syntax.cxx.constructs import DERIVED

READS = ((CODE,), ('cxx',))


def own_calls(trees, demanded):
    owned = {row[1] for _, called, _ in trees for row in called['functions']}
    return [(path, at, 'V2', "'%s' is for the library: call the function of ours that it calls" % name)
            for _, _, calls in trees for path, at, name, owner in calls if name in owned and owner in demanded]


def main():
    args = arguments(*OF_BUILD)
    paths = taken(args.root, *READS)
    if not paths:
        return report([], 0, absent=none_of(READS[1]))
    config, values = ready(args)
    root, texts = Path(values['root']), {}
    code = code_of(args, config, values, 'calls')
    trees, paths = code.found['cxx'], sorted(code.files['cxx'])
    nodes, edges, untold = graph_of([called for _, called, _ in trees] + code.found['c'])
    name_untold(root, [one for one in untold if one[0] in paths])
    demanded = marked_types(root, paths)[1] | {DERIVED}
    placed = [(path, at, 'X1', 'the construct %s is not in the list of the guide' % kind)
              for one, *_ in trees for path, at, kind, owner in one if not owner or owner not in demanded]
    placed += own_calls(trees, demanded)
    placed += library_headers(config, values, paths)
    found = {(path, line_of(root, path, at, texts), rule, what) for path, at, rule, what in placed}
    found |= {fault[:4] for fault in faults(root, nodes, edges) if fault[0] in paths}
    return report(['%s:%d: %s %s' % fault for fault in sorted(found)] + code.said(), len(code.seen & code.files['cxx']))
