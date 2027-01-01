# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""c_runtime compiles the C runtime of each target into the cache of zig, and
the program of zig that runs a graph.

zig compiles it at the first link for a target, and for Windows that takes
minutes. The rules of my_toolchain start with a copy of the cache. So 1 fetch
compiles it, and not each rule.

runtimes_made  A build with --debug has another runtime. Only the target of
               this machine gets it, since a rule runs what it builds so.
               The cache itself says what is there. Its key has the version of
               zig, the target and the flags, so no file here says that a
               runtime is whole. If all are there, this takes some seconds.
               The first run compiles them, and a second one waits for it.
grapher_made   zig also compiles the program that runs a graph, 1 time for each
               cache, and that takes 90 to 120 s. Each rule would wait for it.
               So a graph with no steps runs here. zig asks for the bytes of
               its sources, so a new unpack of zig takes the same program.
linked         The commands are those of the kinds, so a build has the same
               flags.
"""
from argparse import Namespace

from core.folders import store_folder
from core.own_writes import cleared, text_written
from core.tool_commands import compiler_env, run
from core.variables import expand, expanded, this_target, variables
from core.zig_graph import run_graph
from fetching.unpack import one_run

KINDS = 'program.c', 'library.c'
PROGRAM = 'int main(void)\n{\n    return (0);\n}\n'
NONE = {name: [] for name in ('archives', 'defines', 'flags', 'include', 'inputs', 'link')}


def linked(row, values, folder):
    source, made = folder / 'runtime.c', folder / 'runtime.o'
    text_written(source, PROGRAM)
    mine = {**values, **NONE, 'name': 'runtime', 'source': source.as_posix(), 'object': made.as_posix(),
            'objects': [made.as_posix()], 'deps': (folder / 'runtime.d').as_posix(),
            'work': (folder / 'runtime').as_posix()}
    mine['output'] = (folder / expand(row['output'], mine)).as_posix()
    for argv in [expanded(step['run'], mine) for step in [row['each'], *row['steps']]]:
        if argv:
            run(argv, folder, {**compiler_env(), 'ZIG_LOCAL_CACHE_DIR': str(folder / 'zig-cache')})


def grapher_made(config, args, zig, folder):
    run_graph(variables(config, args, this_target(config['targets']), zig), [], folder)
    print('the program of zig that runs a graph is there', flush=True)


def runtimes_made(config, args, zig):
    place = store_folder() / 'c_runtime'
    with one_run(place):
        cleared(place)
        grapher_made(config, args, zig, place)
        for target in config['targets']:
            for debug in (False, True) if target == this_target(config['targets']) else (False,):
                values = variables(config, Namespace(**{**vars(args), 'debug': debug}), target, zig)
                for kind in KINDS:
                    cleared(place)
                    place.mkdir()
                    linked(config['kinds'][kind], values, place)
            print('the C runtime of %s is there' % target, flush=True)
        cleared(place)
