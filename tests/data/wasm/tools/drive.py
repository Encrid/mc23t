# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import shutil
import subprocess
import sys
from pathlib import Path

import area
import host

RUNS = {'build': [], 'debug': ['--debug'], 'branches': ['--branches'], 'leaks': ['--leaks'], 'fail': ['--branches']}


def ran(start, tool, project, more):
    done = subprocess.run([sys.executable, start, tool, '--root', project] + more,
                          capture_output=True, text=True)
    return [line for line in (done.stdout + done.stderr).splitlines() if line.strip()]


def built(start, project, out, run, picked):
    folder = Path(out) / run
    tool = 'build' if run in ('build', 'debug') else 'test'
    shutil.rmtree(folder, ignore_errors=True)
    said = ran(start, tool, project, ['--out', str(folder)] + RUNS[run] + (['-k'] + picked if picked else []))
    modules = sorted(folder.glob('**/probe.wasm'), key=lambda path: len(path.parts))
    return said, modules[0] if modules else None


def planned(start, project, out, words):
    module = Path(out) / 'fail' / 'module.wasm'
    if not module.is_file():
        said, found = built(start, project, out, 'fail', [])
        if not found:
            print('\n'.join(said))
            return
        shutil.copyfile(found, module)
        module.with_suffix('.txt').write_text(found.parent.name, encoding='utf-8')
    target = module.with_suffix('.txt').read_text(encoding='utf-8')
    part = ''.join(word[5:] for word in words if word.startswith('part:'))
    failed = ''.join(' ' + word for word in words if not word.startswith('part:'))
    host.run(next((Path(project) / 'build' / 'third_party' / 'wasmtime' / target).glob('*/lib')), module, failed, part)


def pathed(start, project, out, run):
    said, module = built(start, project, out, run, [])
    if not module:
        return print('\n'.join(said))
    data, root = module.read_bytes(), str(Path(project).resolve())
    print('paths of the machine: %d' % sum(data.count(form.encode()) for form in {root, root.replace('\\', '/')}))


def answered(start, project, out, words):
    run, picked = words[0], words[1:]
    if run == 'fail':
        return planned(start, project, out, picked)
    if run == 'paths':
        return pathed(start, project, out, 'debug' if picked == ['debug'] else 'build')
    said, module = built(start, project, out, run, picked)
    for line in said:
        if line.startswith('stand_in: ') or line is said[-1]:
            print(line)
    if module:
        area.shown(module.read_bytes())


def main():
    start, project, out = sys.argv[1:4]
    said = ran(start, 'fetch', project, [])
    if not said or not said[-1].endswith(('zig', 'zig.exe')):
        print('\n'.join(said), flush=True)
    for at, line in enumerate(sys.stdin, 1):
        print('row %d:' % at, flush=True)
        answered(start, project, out, line.split())
        print('row %d done' % at, flush=True)


if __name__ == '__main__':
    main()
