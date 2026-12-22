# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import os
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[3] / 'tools'
sys.path.insert(0, str(TOOLS))
import build
import layout
import shared


def setting(here, name, text):
    if text == '-':
        return
    path = here / '.toolchain' / 'config' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if text == '<latin-1>':
        path.write_bytes('[build]\nzig_global_cache = "/caf\u00e9"\n'.encode('latin-1'))
        return
    path.write_text(text, encoding='utf-8', newline='\n')


def shown(text, case):
    return text.replace('\\', '/').replace(case.as_posix(), '<case>').replace(shared.HERE.as_posix(), '<root>')


def prepared(case, here):
    real = shared.local
    shared.local = lambda root=None: real(here)
    # each host acts as one that runs no target of the project, such as aarch64, so the run names a target
    shared.this_target = lambda targets: None
    target = next(iter(shared.config_of(shared.HERE, False)['targets']))
    sys.argv = ['build.py', '--root', str(shared.HERE), '--target', target]
    build.prepared(shared.arguments('--leave', pack='--pack', join='--join'))
    given = os.environ['ZIG_GLOBAL_CACHE_DIR']
    print('global: %s' % shown(str(Path(shared.HERE, given).resolve()), case))
    print('made: %s' % Path(shared.HERE, given).is_dir())


def ignored(case, path):
    repo = case / 'repo'
    repo.mkdir(parents=True, exist_ok=True)
    subprocess.run(['git', 'init', '-q', str(repo)], check=True)
    (repo / '.gitignore').write_text((shared.HERE / '.gitignore').read_text(encoding='utf-8'), encoding='utf-8')
    done = subprocess.run(['git', '-C', str(repo), 'check-ignore', '-q', path])
    print('ignored: %s' % (done.returncode == 0))


def main():
    mode, case, name, text = sys.argv[1], Path(sys.argv[2]).resolve(), sys.argv[3], sys.argv[4]
    user = case / 'user'
    user.mkdir(parents=True, exist_ok=True)
    os.environ['HOME'] = os.environ['USERPROFILE'] = str(user)
    for variable in ('LOCALAPPDATA', 'XDG_CACHE_HOME'):
        os.environ.pop(variable, None)
    if mode == 'nohome':
        for variable in ('HOME', 'USERPROFILE', 'HOMEDRIVE', 'HOMEPATH'):
            os.environ.pop(variable, None)

        def unknown():
            raise RuntimeError('Could not determine home directory.')

        Path.home = staticmethod(unknown)
        mode = 'local'
    if mode in ('local-case', 'local-case-flipped'):
        shared.FOLD = shared.FOLD if mode == 'local-case' else not shared.FOLD
        wanted = os.name == 'nt' or sys.platform == 'darwin'
        here = case / 'here'
        setting(here, name, text)
        cache = Path(text.split('"')[1]).resolve().as_posix()
        meant = ('localed.py: .toolchain/config/%s: zig_global_cache names %s, which is the home folder or in a cache '
                 'folder of the user: write a folder outside them' % (name, cache))
        try:
            shared.local(here)
            said = None
        except SystemExit as error:
            said = str(error.code)
            print(said)
        right = said == meant if wanted else said is None
        print('another case: %s, as this system wants: %s' % ('refused' if said else 'taken', right))
        return
    if mode == 'local-unreadable':
        real = Path.read_text

        def refused(path, *more, **named):
            if path.name == shared.LOCAL:
                raise PermissionError(13, 'Permission denied')
            return real(path, *more, **named)

        Path.read_text = refused
        mode = 'local'
    if mode in ('local-appdata', 'local-xdg'):
        variable = 'LOCALAPPDATA' if mode == 'local-appdata' else 'XDG_CACHE_HOME'
        os.environ[variable] = str(case / 'set')
        mode = 'local'
    here = case / 'here'
    setting(here, name, text)
    if mode == 'local':
        print('local: %s' % shown(str(shared.local(here)), case))
    elif mode == 'prepared':
        prepared(case, here)
    elif mode == 'config':
        (here / '.toolchain' / 'project.toml').write_text('[project]\nname = "here"\n', encoding='utf-8')
        print('in the configuration: %s' % ('zig_global_cache' in shared.config_of(here, True).get('build', {})))
    elif mode == 'ours':
        (here / 'kept.txt').write_text('kept\n', encoding='utf-8')
        print('\n'.join(sorted(shared.ours(here))))
    elif mode == 'layout':
        print('\n'.join(fault for fault in layout.faults(shared.HERE, [name]) if fault.startswith(name)) or 'no fault')
    else:
        ignored(case, name)


main()
