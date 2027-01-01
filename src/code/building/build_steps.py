# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""build_steps does the steps of 1 artifact, in a process that zig build starts.

LONGEST         Windows starts no command of more than 32,767 characters.
object_paths    The paths of the objects, from the file that graph.zig wrote.
                It stops if it reads a different count than it was given.
UNQUOTED        An argument that the file for zig cannot hold as it is.
reads_file      The place of the last word that stays, for zig and for the
                compiler of C#. Both read more words from a file. The place of
                the store is a part of each reference of C#, so a long path
                alone can make its command too long.
shortened       Moves the longest row of arguments of a long command into a
                file.
do              The actions of a step, always in the order run, section,
                contains, copy, rename.
build_one       A step must write {output}, or the build stops.
"""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

from building.cxx.library_forms import check_information
from building.sanitizers import sanitized
from building.step_inputs import leb, rooted, searched, wrote
from core.own_writes import copied_file, opened_own, put_data, put_whole, text_written
from core.report import die
from core.tool_commands import compiler_env, run, whole_path
from core.variables import expand, expanded, located

LONGEST = 30000
PATH = re.compile(r'"((?:\\.|[^"\\])*)";')
UNQUOTED = re.compile(r'["\'\n]|\\\Z')


def object_paths(path, count):
    text = Path(path).read_text(encoding='utf-8')
    found = [ast.literal_eval('b"%s"' % one).decode('utf-8').replace('\\', '/') for one in PATH.findall(text)]
    return found if len(found) == count else die('%s names %d objects, and not %d' % (path, len(found), count))


def reads_file(argv, values):
    compiler = '%s/csc.dll' % values.get('csc')
    return 1 if argv[0] == values['zig'] else argv.index(compiler) if compiler in argv else None


def shortened(argv, values):
    first = reads_file(argv, values)
    if first is None or len(subprocess.list2cmdline(argv)) < LONGEST:
        return argv
    ends = [first] + [n for n, one in enumerate(argv) if n > first and UNQUOTED.search(one)] + [len(argv)]
    size, start = max((end - start, start + 1) for start, end in zip(ends, ends[1:]))
    file = Path(values['work'] + '.rsp')
    text_written(file, ''.join('"%s"\n' % one for one in argv[start:start + size - 1]))
    return argv[:start] + ['@' + file.as_posix()] + argv[start + size - 1:]


def env_of(argv, values):
    return compiler_env() if argv[:1] == [values['zig']] else None


def run_in(step, values):
    folder = located(step['cwd'], values)
    if not folder.is_dir():
        die('%s is not there, and a step of %s runs in it' % (folder.as_posix(), values['name']))
    argv = sanitized(expanded(step['run'], rooted(values)), values)
    run(shortened(argv, values), folder, env_of(argv, values))


def do(step, values, unstamped):
    root = Path(values['root'])
    if 'run' in step and 'cwd' in step:
        run_in(step, values)
    elif 'run' in step:
        argv = sanitized(expanded(step['run'], values), values)
        if argv:
            run(shortened(argv, values), values['root'], env_of(argv, values))
    if 'section' in step and not unstamped:
        name = step['section'].encode('utf-8')
        content = leb(len(name)) + name + expand(step['text'], values).encode('utf-8')
        with opened_own(values['output'], 'ab') as f:
            put_data(f, b'\0' + leb(len(content)) + content)
    if 'contains' in step and expand(step['contains'],
                                     values).encode('utf-8') not in Path(values['output']).read_bytes():
        die('%s does not hold %r' % (values['output'], expand(step['contains'], values)))
    if 'copy' in step:
        copied_file(*[root / path for path in expanded(step['copy'], values)])
    if 'rename' in step:
        put_whole(*[root / path for path in expanded(step['rename'], values)])


def build_one(spec, paths_of_spec):
    held = json.loads(Path(spec).read_text(encoding='utf-8'))
    kind, mine = held['kind'], held['values']
    whole_path()
    sys.stdout = opened_own(mine['work'] + '.said', 'w', encoding='utf-8')
    linked = len(mine['link']) + len(mine['archives'])
    count = len(paths_of_spec) - linked - held['inputs'] - 1
    made, sources = paths_of_spec[:count], len(mine['sources']) if 'each' in kind else 0
    folders = paths_of_spec[count + linked:count + linked + held['inputs']]
    joined = paths_of_spec[count:count + linked]
    mine.update(objects=made if count == sources else object_paths(made[0], sources),
                 link=joined[:len(mine['link'])], archives=joined[len(mine['link']):],
                linked=['-r:' + path for path in joined[:len(mine['link'])]], output=paths_of_spec[-1],
                inputs=searched(folders, held['kind_name']))
    check_information(mine)
    for step in kind['steps']:
        do(step, mine, held['unstamped'])
    wrote(mine['name'], mine['output'])
