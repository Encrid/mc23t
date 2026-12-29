# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import functools
import io
import json
import os
import re
import sys
import tomllib
import urllib.error
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'shared'))

import rules
import toolset

# refusals.py <root> <folder of the case> <tool> [<zig>]: each line of the standard input names an entry of <tool>.toml,
# or the entry with the word right after it. The entry states a small project and the arguments that the tool refuses. right
# states what is different in a project that the tool takes. Each run has a new folder and new modules, in 1 process.


def answers(code, methods=('GET', 'POST', 'PUT')):
    # A server that has an empty record, and that answers the code to each request of the methods.
    def answer(request):
        if request.method in methods:
            raise urllib.error.HTTPError('a', code, 'b', None, io.BytesIO(b'broken'))
        return io.BytesIO(b'{"content": "W10=", "sha": "a"}')
    return answer


FAILS = {'refused': PermissionError, '500': answers(500), '404': answers(404), 'taken': answers(409, ['PUT']),
         'free': answers(500, [])}


def filled(text, values):
    for name, value in values.items():
        text = text.replace('{%s}' % name, value)
    return text


def placed(entry, values):
    # The files that the entry copies into a folder, and then the files that it writes. A later entry takes the place.
    for folder, names in entry.get('folders', {}).items():
        at = Path(filled(folder, values))
        at.mkdir(parents=True, exist_ok=True)
        for name in names:
            source = Path(values['root']) / name
            (at / source.name).write_bytes(source.read_bytes())
    for name, text in entry.get('files', {}).items():
        path = Path(filled(name, values))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(filled(text, values), encoding='utf-8', newline='\n')


def entry_of(table, line):
    name, _, right = line.partition(' right')
    entry = {**table.get('all', {}), **table[name]}
    given = entry.pop('right')
    if line.endswith(' right'):
        for key, value in given.items():
            entry[key] = {**entry.get(key, {}), **value} if isinstance(value, dict) else value
    return entry


def stands(finder, entry, values):
    # stand gives the answer of a function that this run does not need, or the value of a constant. toolchain gives the
    # lines of toolchain.toml that are different here.
    for name, answer in entry.get('stand', {}).items():
        module, _, function = name.partition('.')
        setattr(finder.view(module), function, answer if function.isupper() else lambda *_, answer=answer, **__: answer)
    if 'toolchain' in entry:
        text = (Path(values['root']) / '.toolchain' / 'toolchain.toml').read_text(encoding='utf-8')
        for key, value in entry['toolchain'].items():
            text = re.sub(r'(?m)^%s = .*$' % key, lambda _, line='%s = %s' % (key, value): line, text)
        at = Path(values['case']) / '.toolchain' / 'toolchain.toml'
        at.parent.mkdir(parents=True, exist_ok=True)
        at.write_text(text, encoding='utf-8', newline='\n')
        finder.view('shared').HERE = Path(values['case'])


def failing(finder, entry):
    # fails names a function, as <module>.<name>, and the error that it ends with.
    every = contextlib.ExitStack()
    for name, error in entry.get('fails', {}).items():
        module, *path, last = name.split('.')
        holder = functools.reduce(getattr, path, finder.view(module) if finder.knows(module) else sys.modules[module])
        if error:
            every.enter_context(mock.patch.object(holder, last, side_effect=FAILS[error]))
    return every


def given(value, values):
    # An argument of a function. A text that starts with the folder of the case is a path.
    if isinstance(value, list):
        return [given(one, values) if isinstance(one, list) else filled(one, values) for one in value]
    if not isinstance(value, str):
        return value
    return Path(filled(value, values)) if value.startswith('{case}') else filled(value, values)


def called(tool, module, entry, values):
    # The main of the tool, or with call a function that main reaches only with a network or a compiler.
    if 'call' in entry:
        return lambda: getattr(module, entry['call'])(*(given(one, values) for one in entry['args']))
    sys.argv = [tool + '.py', *(filled(one, values) for one in entry['args'])]
    return module.main


def ran(finder, tool, entry, values):
    finder.fresh()
    module, out = finder.view(tool), io.TextIOWrapper(io.BytesIO(), encoding='utf-8', newline='')
    stands(finder, entry, values)
    # The settings of the user change what git gives.
    env = {'GIT_CONFIG_GLOBAL': '{case}/none', 'GIT_CONFIG_NOSYSTEM': '1', **entry.get('env', {})}
    env = {key: filled(value, values) for key, value in env.items()}
    with contextlib.redirect_stdout(out), mock.patch.dict(os.environ, env), failing(finder, entry):
        verdict, said = rules.stopped(called(tool, module, entry, values))
    out.flush()
    return '%s%s: %s' % (out.buffer.getvalue().decode('utf-8'), verdict, said)


def main():
    # A run that crashes is no answer of the tool, so it ends the program with status 1.
    root, case, tool = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3]
    table = tomllib.loads((HERE / (tool + '.toml')).read_text(encoding='utf-8'))
    finder = toolset.Tools(root)
    told = {}
    for number, line in enumerate(sys.stdin, 1):
        entry, values = entry_of(table, line.strip()), {'case': (case / str(number)).as_posix(), 'root': root.as_posix()}
        values.update(python=Path(sys.executable).as_posix(), zig=''.join(sys.argv[4:]))
        # Many refusals have the same project that the tool takes, so it runs 1 time.
        key = json.dumps(entry, sort_keys=True)
        if key not in told:
            placed(entry, values)
            told[key] = ran(finder, tool, entry, values)
        print('row %d:\n%s\nrow %d done' % (number, told[key], number), flush=True)
    return int(any(re.search(r'^crashes: ', one, re.M) for one in told.values()))


if __name__ == '__main__':
    sys.exit(main())
