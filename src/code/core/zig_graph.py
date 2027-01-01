# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""zig_graph runs a graph of steps with zig build.

run_graph  Writes the graph only if its text changed, since zig reads the time
           of a file too. graph.zig reads it, and makes each step.
"""
import json

from core.folders import SOURCE
from core.own_writes import text_written
from core.tool_commands import compiler_env, run


def run_graph(values, steps, out):
    graph = out / 'obj' / 'graph.json'
    graph.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({'steps': steps}, sort_keys=True)
    if not graph.is_file() or graph.read_text(encoding='utf-8') != text:
        text_written(graph, text)
    run([values['zig'], 'build', '-j%d' % values['jobs'], '--build-file',
         (SOURCE / 'building' / 'graph.zig').as_posix(), '--prefix', out.as_posix(),
         '-Dgraph=' + graph.as_posix()], values['root'], compiler_env())
