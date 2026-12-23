# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import functools
import importlib.abc
import importlib.util
import os
import subprocess
import sys
import tomllib
from pathlib import Path

MASK = (1 << 64) - 1
LOCAL = '.toolchain/config/toolchain.local.toml'
WINDOWS = ". Write a path of Windows in '...', or with forward slashes"
OUTSIDE = 'which is the home folder or in a cache folder of the user: write a folder outside them'
ONLY = 'only .toolchain/config/toolchain.local.toml holds the settings of one machine'
NOHOME = 'the home folder of the user is not known (Could not determine home directory.): set HOME, or USERPROFILE ' \
         'on Windows'
TARGETS = '[project]\ntargets = ["x86_64-linux-gnu", "aarch64-linux-gnu", "aarch64-macos", "x86_64-macos", ' \
          '"x86_64-windows-gnu", "aarch64-windows-gnu"]\n'
TOOLS = '.toolchain/tools/'
CUTS = {'no-utf8': (TOOLS + 'shared.py', 'except UnicodeDecodeError as error:', 'except KeyError as error:'),
        'no-read': (TOOLS + 'shared.py', "    except OSError as error:\n        die('%s cannot be read",
                    "    except KeyError as error:\n        die('%s cannot be read"),
        'no-toml': (TOOLS + 'shared.py', '    except ValueError as error:\n        die("%s is no TOML',
                    '    except KeyError as error:\n        die("%s is no TOML'),
        'no-only': (TOOLS + 'shared.py', "if set(table) - {'build'} or not isinstance(build, dict) or set(build) - "
                    "{'zig_global_cache'}:", 'if False:'),
        'no-text': (TOOLS + 'shared.py', '    if not isinstance(given, str):', '    if False:'),
        'no-empty': (TOOLS + 'shared.py', '    if not given.strip():', '    if False:'),
        'no-relative': (TOOLS + 'shared.py', '    if not folder.is_absolute():', '    if False:'),
        'no-home': (TOOLS + 'shared.py', 'if mine == folded(home) or any(', 'if any('),
        'no-caches': (TOOLS + 'shared.py', "any(mine == cache or mine.startswith(cache + '/') for cache in kept)",
                      'False'),
        'no-nested': (TOOLS + 'shared.py', "mine.startswith(cache + '/')", 'mine.startswith(cache)'),
        'no-localappdata': (TOOLS + 'shared.py', "os.environ.get('LOCALAPPDATA') or ", ''),
        'no-xdg': (TOOLS + 'shared.py', "os.environ.get('XDG_CACHE_HOME') or ", ''),
        'no-library': (TOOLS + 'shared.py', ", home / 'Library' / 'Caches']", ']'),
        'no-fold': (TOOLS + 'shared.py', 'return text.casefold() if FOLD else text', 'return text'),
        'always-fold': (TOOLS + 'shared.py', 'return text.casefold() if FOLD else text', 'return text.casefold()'),
        'fold-system': (TOOLS + 'shared.py', "FOLD = os.name == 'nt' or sys.platform == 'darwin'",
                        "FOLD = not (os.name == 'nt' or sys.platform == 'darwin')"),
        'no-file': (TOOLS + 'shared.py', '    if folder.exists() and not folder.is_dir():', '    if False:'),
        'no-known': (TOOLS + 'shared.py', 'except RuntimeError as error:', 'except KeyError as error:'),
        'no-made': (TOOLS + 'shared.py', "    except OSError as error:\n        die('.toolchain/config/%s: zig_global",
                    "    except KeyError as error:\n        die('.toolchain/config/%s: zig_global"),
        'no-given': (TOOLS + 'build.py', 'os.environ.update(caches_of(config, args.root, given))',
                     'os.environ.update(caches_of(config, args.root))'),
        'no-prepare': (TOOLS + 'build.py', '    if given:\n        shared.cache_made(given)\n', ''),
        'no-others': (TOOLS + 'shared.py', '        if path != where / LOCAL:\n            die(',
                      '        if False:\n            die('),
        'reads-local': (TOOLS + 'shared.py', "for path in sorted(where.rglob('*.toml'))\n"
                        "                if path != where / LOCAL]", "for path in sorted(where.rglob('*.toml'))]"),
        'walks-local': (TOOLS + 'shared.py', "                      if Path(folder) / name != root / '.toolchain' / "
                        "'config' / LOCAL]", '                      ]'),
        'walks-build': (TOOLS + 'shared.py', " and not (name == 'build' and Path(folder) == root)", ''),
        'no-fault': (TOOLS + 'layout.py', '        if path.endswith(LOCAL):', '        if False:'),
        'no-ignore': ('.gitignore', '/.toolchain/config/*.local.toml\n', ''),
        'no-collide': (TOOLS + 'shared.py', '        elif key in into:', '        elif False:'),
        'no-deep': (TOOLS + 'shared.py', '        if isinstance(into.get(key), dict) and isinstance(value, dict):',
                    '        if False:'),
        'no-join': (TOOLS + 'shared.py', '        elif isinstance(into.get(key), list) and isinstance(value, list)',
                    '        elif False and isinstance(into.get(key), list)'),
        'first-name': (TOOLS + 'shared.py', 'first = next(whence[at[:n]] for n in range(len(at), 0, -1) if at[:n] '
                       'in whence)', 'first = name'),
        'loose-tag': (TOOLS + 'shared.py', 'TAG.fullmatch(args.tag)', 'TAG.match(args.tag)'),
        'no-part': (TOOLS + 'shared.py', 'args.part = (args.part or []) + [tag.group(1)]', 'pass'),
        'no-depth': (TOOLS + 'shared.py', "        if c in '([{':\n            depth += 1",
                     "        if c in '([{':\n            depth += 0"),
        'no-which': (TOOLS + 'shared.py', "    if not shutil.which('git'):\n        return False",
                     '    if False:\n        return False'),
        'no-top': (TOOLS + 'shared.py', 'Path(top.stdout.strip()).resolve() == Path(root).resolve()', 'True')}


def drawn(seed):
    state = seed or 1
    while True:
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
        yield state


def pick(draw, items):
    return items[next(draw) % len(items)]


class Tools(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, folder):
        self.folder, self.texts = folder, {}

    def find_spec(self, name, path, target=None):
        file = self.folder / (name + '.py')
        return importlib.util.spec_from_loader(name, self, origin=str(file)) if file.is_file() else None

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        file = self.folder / (module.__name__ + '.py')
        module.__file__ = str(file)
        text = self.texts.get(file.name) or file.read_text(encoding='utf-8')
        exec(compiled(text, str(file)), module.__dict__)


@functools.cache
def compiled(text, name):
    return compile(text, name, 'exec')


def loaded(root, finder, mode):
    for name in [name for name in sys.modules if (finder.folder / (name + '.py')).is_file()]:
        del sys.modules[name]
    finder.texts, texts = {}, {}
    if mode in CUTS:
        where, old, new = CUTS[mode]
        text = (root / where).read_text(encoding='utf-8')
        if old not in text:
            print('the cut %s finds no text of %s to change' % (mode, where))
        texts[where] = text.replace(old, new)
        finder.texts[Path(where).name] = texts[where]
    return texts


def stopped(call, *args):
    try:
        return 'gives', call(*args)
    except SystemExit as stop:
        text = str(stop.code)
        return 'stops', text.split(': ', 1)[1] if text.startswith(('rules.py: ', 'build.py: ')) else text
    except Exception as error:
        return 'crashes', '%s: %s' % (type(error).__name__, error)


def fold_of(path, fold):
    text = path.as_posix().rstrip('/')
    return text.casefold() if fold else text


def flipped(draw, text):
    return ''.join(char.upper() if next(draw) % 2 else char.lower() for char in text)


CLASSES = {'utf8': ('utf8',), 'toml': ('toml',), 'only': ('only',), 'text': ('text',), 'empty': ('empty',),
           'relative': ('relative',), 'home': ('home',), 'file': ('file',), 'near': ('near',),
           'cache': ('cache', 'inside', 'outside', 'none', 'nokey', 'under'), 'library': ('library',),
           'localappdata': ('env',), 'xdg': ('env',), 'case': ('case',),
           'read': ('home', 'cache', 'inside', 'outside', 'file'), 'nohome': ('home', 'cache', 'inside', 'outside')}
PATCHES = {'read': 'unreadable', 'nohome': 'nohome'}
ENVS = {'localappdata': 'LOCALAPPDATA', 'xdg': 'XDG_CACHE_HOME'}


def setting(draw, base, index, seed, group):
    home, sets, env, patch = base / 'user', (base / 'set').as_posix(), {}, PATCHES.get(group)
    kind = CLASSES[group][(seed + index) % len(CLASSES[group])]
    tail = pick(draw, ('zig', 'z/c', 'cache'))
    if kind == 'utf8':
        return kind, '[build]\nzig_global_cache = "/caf\u00e9"\n'.encode('latin-1'), env, patch, None
    texts = {'none': None, 'toml': '[build]\nzig_global_cache = "C:\\%s"\n' % pick(draw, 'zqkjgy'),
             'only': pick(draw, ('[build]\nother = 1\n', '[other]\nx = 1\n', 'build = 1\n',
                                 '[build]\nzig_global_cache = "/x"\nmore = 2\n')),
             'nokey': pick(draw, ('', '[build]\n')), 'text': 'zig_global_cache = %s' % pick(draw, ('5', 'true', '[1]')),
             'empty': 'zig_global_cache = "%s"' % pick(draw, ('', '  ')),
             'relative': 'zig_global_cache = "%s"' % pick(draw, ('cache', 'a/b', './x'))}
    if kind in texts:
        text = texts[kind]
        if kind in ('text', 'empty', 'relative'):
            text = '[build]\n%s\n' % text
        return kind, None if text is None else text.encode('utf-8'), env, patch, None
    if kind == 'home':
        given = home.as_posix() + pick(draw, ('', '/'))
    elif kind in ('cache', 'case', 'library'):
        folder = 'Library/Caches' if kind == 'library' else pick(draw, ('AppData/Local', '.cache', 'Library/Caches'))
        given = '%s/%s/%s' % (home.as_posix(), flipped(draw, folder) if kind == 'case' else folder, tail)
    elif kind == 'env':
        env[ENVS[group]] = sets
        given = '%s/%s' % (sets if next(draw) % 4 else (base / 'elsewhere').as_posix(), tail)
    elif kind == 'inside':
        given = '%s/%s' % (home.as_posix(), pick(draw, ('zig', 'Library/zig', 'AppData/zig')))
    elif kind == 'near':
        given = '%s/%s/%s' % (home.as_posix(), pick(draw, ('.cachex', 'AppData/Localx', 'Library/Caches2')), tail)
    elif kind == 'outside':
        given = '%s/out%d/%s' % (base.as_posix(), index, tail)
    else:
        given = (base / 'afile').as_posix() + ('/zig' if kind == 'under' else '')
    if next(draw) % 2:
        text = "[build]\nzig_global_cache = '%s'\n" % given
    else:
        text = '[build]\nzig_global_cache = "%s"\n' % given
    return kind, text.encode('utf-8'), env, patch, given


def wanted(data, env, patch, home, fold):
    if data is None:
        return 'gives', None
    if patch == 'unreadable':
        return 'stops', LOCAL + ' cannot be read: Permission denied'
    try:
        text = data.decode('utf-8')
    except UnicodeDecodeError as error:
        return 'stops', '%s is not UTF-8: %s' % (LOCAL, error)
    try:
        table = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        return 'stops', '%s is no TOML: %s%s' % (LOCAL, error, WINDOWS)
    build = table.get('build', {})
    if set(table) - {'build'} or not isinstance(build, dict) or set(build) - {'zig_global_cache'}:
        return 'stops', LOCAL + ' holds only [build] zig_global_cache'
    if 'zig_global_cache' not in build:
        return 'gives', None
    given = build['zig_global_cache']
    if not isinstance(given, str):
        return 'stops', LOCAL + ': zig_global_cache is a text, the path of a folder'
    if not given.strip():
        return 'stops', LOCAL + ': zig_global_cache is empty: write the path of a folder, or remove the key'
    if not Path(given).is_absolute():
        return 'stops', '%s: zig_global_cache is %s, a relative path: write the absolute path of a folder' % (LOCAL,
                                                                                                             given)
    if patch == 'nohome':
        return 'stops', NOHOME
    home, caches = resolved(home, tuple(sorted(env.items())))
    folder = Path(given).resolve()
    mine, kept = fold_of(folder, fold), [fold_of(cache, fold) for cache in caches]
    if mine == fold_of(home, fold) or any(mine == one or mine.startswith(one + '/') for one in kept):
        return 'stops', '%s: zig_global_cache names %s, %s' % (LOCAL, folder.as_posix(), OUTSIDE)
    if folder.exists() and not folder.is_dir():
        return 'stops', '%s: zig_global_cache names %s, which is a file and not a folder' % (LOCAL, folder.as_posix())
    return 'gives', folder


@functools.cache
def resolved(home, env):
    home, env = home.resolve(), dict(env)
    caches = [Path(env.get('LOCALAPPDATA') or home / 'AppData' / 'Local'),
              Path(env.get('XDG_CACHE_HOME') or home / '.cache'), home / 'Library' / 'Caches']
    return home, [cache.resolve() for cache in caches]


def patched(patch):
    real_read, real_home = Path.read_text, Path.home

    def refused(path, *more, **named):
        if path.name == 'toolchain.local.toml':
            raise PermissionError(13, 'Permission denied')
        return real_read(path, *more, **named)

    def unknown():
        raise RuntimeError('Could not determine home directory.')

    if patch == 'unreadable':
        Path.read_text = refused
    if patch == 'nohome':
        Path.home = staticmethod(unknown)
    return real_read, real_home


def homed(base):
    (base / 'user').mkdir(parents=True, exist_ok=True)
    (base / 'afile').write_text('x', encoding='utf-8')
    return base


def placed(here, data):
    (here / '.toolchain' / 'config').mkdir(parents=True, exist_ok=True)
    if data is not None:
        (here / LOCAL).write_bytes(data)
    return here


def settings_made(seeds, work, group):
    made, base = [], homed((work / group).resolve())
    for seed in seeds:
        draw, inputs = drawn(seed), []
        for index in range(2 if len(CLASSES[group]) > 1 else 1):
            kind, data, env, patch, given = setting(draw, base, index, seed, group)
            fold = group == 'case' and next(draw) % 2 == 0 or group != 'case'
            inputs.append((kind, data, env, patch, given, placed(base / ('s%d_%d' % (seed, index)), data), fold))
        made.append((seed, base, inputs))
    return made


def forced_settings(work, group):
    base = homed((work / group / 'forced').resolve())
    home, sets, out = (base / 'user').as_posix(), (base / 'set').as_posix(), (base / 'out').as_posix()
    line = '[build]\nzig_global_cache = "%s"\n'
    rows = {'utf8': [('[build]\nzig_global_cache = "/caf\u00e9"\n'.encode('latin-1'), {})],
            'read': [(line % out, {})], 'nohome': [(line % out, {})], 'toml': [(line % 'C:\\zig', {})],
            'only': [('[build]\nother = 1\n', {}), ('build = 1\n', {})],
            'text': [('[build]\nzig_global_cache = 5\n', {})],
            'empty': [(line % '', {})], 'relative': [(line % 'cache', {})], 'home': [(line % home, {})],
            'cache': [(line % (home + '/' + one + '/zig'), {}) for one in ('.cache', 'AppData/Local')]
            + [(line % (home + '/zig'), {}), (line % out, {})],
            'library': [(line % (home + '/Library/Caches/zig'), {})],
            'case': [(line % (home + '/' + one + '/zig'), {}) for one in ('.CACHE', 'library/caches')],
            'localappdata': [(line % (sets + '/zig'), {'LOCALAPPDATA': sets})],
            'xdg': [(line % (sets + '/zig'), {'XDG_CACHE_HOME': sets})],
            'near': [(line % (home + '/.cachex/zig'), {})], 'file': [(line % (base / 'afile').as_posix(), {})]}
    inputs = []
    for index, (text, env) in enumerate(rows[group]):
        data = text if isinstance(text, bytes) else text.encode('utf-8')
        here = placed(base / ('h%d' % index), data)
        for fold in (True, False) if group == 'case' else (True,):
            inputs.append((group, data, env, PATCHES.get(group), None, here, fold))
    return base, inputs


def one_setting(shared, base, item):
    kind, data, env, patch, given, here, fold = item
    home = base / 'user'
    os.environ['HOME'] = os.environ['USERPROFILE'] = str(home)
    for name in ('LOCALAPPDATA', 'XDG_CACHE_HOME'):
        os.environ.pop(name, None)
    os.environ.update(env)
    shared.FOLD = fold
    target = Path(given).resolve() if given else None
    before = target.exists() if target else None
    real_read, real_home = patched(patch)
    try:
        got = stopped(shared.local, here)
    finally:
        Path.read_text, Path.home = real_read, real_home
    want = wanted(data, env, patch, home, fold)
    faults = []
    if got != want:
        faults.append('%s %r with %s, %s and FOLD %s %s %r, not %s %r' % (kind, data, env, patch, fold, got[0], got[1],
                                                                          want[0], want[1]))
    if (here / LOCAL).is_file() and (here / LOCAL).read_bytes() != data:
        faults.append('%s: the file of the setting changed' % kind)
    if target and target.exists() != before:
        faults.append('%s: the folder %s is made, and local makes no folder' % (kind, target.as_posix()))
    return faults, {kind, 'stop' if want[0] == 'stops' else 'taken', 'fold' if fold else 'kept'}


def settings(shared, group, given, seeds, work, number):
    if group not in given:
        given[group] = settings_made(seeds, work, group), forced_settings(work, group)
    bases, (forced_base, forced) = given[group]
    reach, failed, faults = {}, 0, []
    old_env = dict(os.environ)
    try:
        for seed, base, inputs in bases:
            lines = []
            for item in inputs:
                found, kinds = one_setting(shared, base, item)
                lines += found
                for kind in kinds:
                    reach[kind] = reach.get(kind, 0) + 1
            failed += 1 if lines else 0
            for line in lines:
                print('seed %d: the setting %s: %s' % (seed, group, line))
        for item in forced:
            faults += one_setting(shared, forced_base, item)[0]
    finally:
        os.environ.clear()
        os.environ.update(old_env)
    return reach, failed, faults


def cached(shared, base, number):
    faults, folder = [], (base / ('made%d' % number) / 'zig').resolve()
    got = stopped(shared.cache_made, folder)
    if got != ('gives', None) or not folder.is_dir():
        faults.append('cache_made of %s gives %r, and the folder is there: %s' % (folder, got, folder.is_dir()))
    under = (base / 'afile' / 'zig').resolve()
    got = stopped(shared.cache_made, under)
    head = '.toolchain/config/toolchain.local.toml: zig_global_cache names %s, and the folder cannot be made: ' % (
        under.as_posix())
    if got[0] != 'stops' or not got[1].startswith(head) or under.exists():
        faults.append('cache_made of %s gives %r, not a stop that starts with %r' % (under, got, head))
    return faults


def prepared(shared, build, base, number):
    faults, folder = [], (base / ('prepared%d' % number) / 'zig').resolve()
    old_argv, old_env, real = sys.argv, dict(os.environ), shared.local
    target = next(iter(shared.config_of(shared.HERE, False)['targets']))
    shared.this_target = lambda targets: None
    build.fetch.zig_found = lambda zig: 'zig'
    try:
        for given in (folder, None):
            shared.local = lambda root=None, given=given: given
            sys.argv = ['build.py', '--root', str(shared.HERE), '--target', target]
            got = stopped(build.prepared, shared.arguments('--leave', pack='--pack', join='--join'))
            cache = Path(shared.HERE, os.environ.get('ZIG_GLOBAL_CACHE_DIR', '-')).resolve()
            want = folder if given else (shared.HERE / 'build' / 'zig-cache' / 'global').resolve()
            if got[0] != 'gives' or cache != want or (given and not folder.is_dir()):
                faults.append('prepared with %s gives %s, the global cache %s, not %s' % (given, got[0], cache, want))
            os.environ.clear()
            os.environ.update(old_env)
    finally:
        sys.argv, shared.local = old_argv, real
    return faults


TREE = ['kept.txt', 'build/out.o', 'sub/build/x.c', 'tests/t.c', '.toolchain/tests/u.toml', '__pycache__/a.pyc',
        '.toolchain/config/a.toml', LOCAL, '.toolchain/config/other.local.toml',
        '.toolchain/config/sub/toolchain.local.toml', '.toolchain/toolchain.local.toml', 'x.local.toml']
FORCED_TREES = (['kept.txt', '.toolchain/config/other.local.toml'],
                ['kept.txt', '.toolchain/config/sub/toolchain.local.toml'],
                ['kept.txt', LOCAL, '.toolchain/config/a.toml', 'build/out.o', 'tests/t.c',
                 '.toolchain/toolchain.local.toml'])


def tree_made(base, chosen):
    for name in chosen:
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('[x]\nkey = 1\n' if name.endswith('.toml') else 'x\n', encoding='utf-8')
    (base / '.toolchain').mkdir(parents=True, exist_ok=True)
    (base / '.toolchain' / 'project.toml').write_text(TARGETS, encoding='utf-8')
    if LOCAL in chosen:
        (base / LOCAL).write_text('[build]\nzig_global_cache = "/x"\n', encoding='utf-8')
    return base, chosen + ['.toolchain/project.toml']


def trees_made(seeds, work):
    made = []
    for seed in seeds:
        draw = drawn(seed)
        for index in range(2):
            chosen = ['kept.txt'] + [name for name in TREE[1:] if next(draw) % 3 == 0]
            made.append((seed,) + tree_made((work / 'trees' / ('s%d' % seed) / str(index)).resolve(), chosen))
    for index, chosen in enumerate(FORCED_TREES):
        made.append(('forced',) + tree_made((work / 'trees' / 'forced' / str(index)).resolve(), chosen))
    return made


def tree_wanted(chosen):
    config = '.toolchain/config/'
    others = sorted(Path(name[len(config):]) for name in chosen
                    if name.startswith(config) and name.endswith('.local.toml') and name != LOCAL)
    if others:
        return 'stops', '.toolchain/config/%s: %s' % (others[0].as_posix(), ONLY)
    walked = sorted(name for name in chosen if not name.startswith(('tests/', '.toolchain/tests/', 'build/'))
                    and '__pycache__/' not in name and name != LOCAL)
    return 'gives', walked


def walks(shared, made):
    faults, reach, failed = [], {}, set()
    for seed, base, chosen in made:
        want, found = tree_wanted(chosen), []
        config = stopped(shared.config_of, base, True)
        kinds = {'other' if want[0] == 'stops' else 'walk'} | ({'machine'} if LOCAL in chosen else set())
        if want[0] == 'stops' and config != want:
            found.append('config_of %s gives %r, not %r' % (sorted(chosen), config, want))
        if want[0] == 'gives':
            read = config[0] == 'gives' and config[1].get('x', {}).get('key') == 1
            if config[0] != 'gives' or 'zig_global_cache' in config[1].get('build', {}) or (
                    '.toolchain/config/a.toml' in chosen) != read:
                found.append('config_of %s gives %r' % (sorted(chosen), config))
        real, shared.repository = shared.repository, lambda folder: False
        got = stopped(lambda: sorted(shared.ours(base)))
        shared.repository = real
        if got != want:
            found.append('ours %s gives %r, not %r' % (sorted(chosen), got, want))
        for kind in kinds:
            reach[kind] = reach.get(kind, 0) + 1
        if seed == 'forced':
            faults += found
        else:
            failed |= {seed} if found else set()
            for line in found:
                print('seed %d: the walk: %s' % (seed, line))
    return reach, len(failed), faults


PATHS = [LOCAL, '.toolchain/config/other.local.toml', 'x.local.toml', '.toolchain/config/sub/toolchain.local.toml',
         '.toolchain/config/machine.toml', 'src/a.local.c']


def faulted(shared, layout):
    got = stopped(lambda: sorted(fault for fault in layout.faults(shared.HERE, PATHS) if 'one machine' in fault))
    want = sorted('%s: the settings of one machine: git must ignore this file' % path for path in PATHS
                  if path.endswith('.local.toml'))
    return [] if got == ('gives', want) else ['the faults of the layout of %s: %r, not %r' % (PATHS, got, want)]


def ignores(gitignore, repo):
    (repo / '.gitignore').write_text(gitignore, encoding='utf-8', newline='\n')
    done = subprocess.run(['git', '-C', str(repo), 'check-ignore', '--stdin'], capture_output=True,
                          input=('\n'.join(PATHS) + '\n').encode('utf-8'))
    want = sorted(path for path in PATHS if path.startswith('.toolchain/config/') and path.count('/') == 2
                  and path.endswith('.local.toml'))
    ignored = sorted(done.stdout.decode('utf-8').split())
    return [] if ignored == want else ['git ignores %s, not %s' % (ignored, want)]


def merged_wanted(files):
    whole, whence = {}, {}

    def join(into, more, name, above):
        for key, value in more.items():
            at = above + (key,)
            if isinstance(into.get(key), dict) and isinstance(value, dict):
                stop = join(into[key], value, name, at)
                if stop:
                    return stop
            elif isinstance(into.get(key), list) and isinstance(value, list) and all(
                    isinstance(item, dict) for item in into[key] + value):
                into[key] = into[key] + value
            elif key in into:
                first = next(whence[at[:n]] for n in range(len(at), 0, -1) if at[:n] in whence)
                return '%s states %s, and %s states it too' % (name, '.'.join(at), first)
            else:
                into[key], whence[at] = value, name
        return None

    for name, table in files:
        stop = join(whole, table, name, ())
        if stop:
            return 'stops', stop
    return 'gives', whole


def table_drawn(draw, depth):
    table = {}
    for _ in range(1 + next(draw) % 2):
        key = pick(draw, ('a', 'b', 'c', 'd', 'e', 'f'))
        shape = next(draw) % (5 if depth < 2 else 2)
        values = (lambda: next(draw) % 9, lambda: [{'n': next(draw) % 9}], lambda: table_drawn(draw, depth + 1),
                  lambda: table_drawn(draw, depth + 1), lambda: [next(draw) % 9])
        table[key] = values[shape]()
    return table


def copied(value):
    if isinstance(value, dict):
        return {key: copied(item) for key, item in value.items()}
    return [copied(item) for item in value] if isinstance(value, (list, tuple)) else value


def merges(shared, seeds):
    reach, failed = {}, 0
    for seed in seeds:
        draw, lines = drawn(seed), []
        for _ in range(48):
            files = [(name, table_drawn(draw, 0)) for name in ('toolchain.toml', 'project.toml', 'config/a.toml')]
            want = merged_wanted(copied(files))
            got = stopped(shared_merge, shared, copied(files))
            if got != want:
                lines.append('%r gives %r, not %r' % (files, got, want))
            kind = 'collide' if want[0] == 'stops' else 'join'
            kind = 'collide-first' if kind == 'collide' and 'toolchain' not in want[1].split(', and ')[1] else kind
            kinds = {kind} | ({'lists'} if want[0] == 'gives' and lists_in(want[1]) else set())
            shared_keys = [key for key in 'abcdef' if sum(isinstance(table.get(key), dict) for _, table in files) > 1]
            kinds |= {'deep'} if want[0] == 'gives' and shared_keys else set()
            for one in kinds:
                reach[one] = reach.get(one, 0) + 1
        failed += 1 if lines else 0
        for line in lines:
            print('seed %d: the merge: %s' % (seed, line))
    return reach, failed


def lists_in(table):
    return any(isinstance(value, list) and len(value) > 1 and isinstance(value[0], dict) or isinstance(value, dict)
               and lists_in(value) for value in table.values())


def shared_merge(shared, files):
    whole, whence = {}, {}
    for name, table in files:
        shared.merged(whole, table, name, whence)
    return whole


def tag_wanted(tag):
    if tag.startswith('v'):
        part, version = None, tag[1:]
    elif '-v' in tag:
        part, version = tag.rsplit('-v', 1)
        if not part or any(not (char.isdigit() or 'a' <= char <= 'z' or char == '_') for char in part):
            return 'stops', None
    else:
        return 'stops', None
    numbers = version.split('.')
    if len(numbers) != 3 or not all(one.isdigit() and one.isascii() for one in numbers):
        return 'stops', None
    return 'gives', [part] if part else ['none']


def tag_drawn(draw):
    part = pick(draw, ('', 'alpha-', 'a_b-', 'x9-', 'Alpha-', 'a.b-', '-'))
    version = pick(draw, ('1.2.3', '10.0.07', '1.2', '1.2.3.4', '1.2.x', '1.2.3-rc'))
    return part + pick(draw, ('v', 'v', 'v', 'V', '')) + version


def tags(shared, seeds):
    reach, failed = {}, 0
    old = sys.argv
    for seed in seeds:
        draw, lines = drawn(seed), []
        for _ in range(24):
            tag = tag_drawn(draw)
            want = tag_wanted(tag)
            sys.argv = ['rules.py', '--tag=' + tag]
            got = stopped(shared.arguments)
            got = (got[0], got[1].part or ['none']) if got[0] == 'gives' else got
            text = 'the tag %s is not v<major>.<minor>.<patch> or <part>-v<major>.<minor>.<patch>' % tag
            want = (want[0], want[1] if want[0] == 'gives' else text)
            if got != want:
                lines.append('%s gives %r, not %r' % (tag, got, want))
            kind = 'bad-tag' if want[0] == 'stops' else 'part' if want[1] != ['none'] else 'project'
            reach[kind] = reach.get(kind, 0) + 1
        sys.argv = old
        failed += 1 if lines else 0
        for line in lines:
            print('seed %d: the tags: %s' % (seed, line))
    return reach, failed


def split_drawn(draw, depth):
    parts = []
    for _ in range(1 + next(draw) % 3):
        word = pick(draw, ('a', 'bc', ''))
        if depth < 2 and next(draw) % 2:
            shut = pick(draw, ('()', '[]', '{}'))
            word += shut[0] + split_drawn(draw, depth + 1)[0] + shut[1]
        parts.append(word)
    return ','.join(parts), len(parts)


def splits(shared, seeds):
    reach, failed = {}, 0
    for seed in seeds:
        draw, lines = drawn(seed), []
        for _ in range(48):
            text, count = split_drawn(draw, 0)
            got = stopped(shared.split_top, text, ',')
            want, depth, last, inner = ('gives', []), 0, 0, False
            for index, char in enumerate(text):
                depth += 1 if char in '([{' else -1 if char in ')]}' else 0
                inner = inner or char == ',' and depth > 0
                if char == ',' and not depth:
                    want[1].append(text[last:index])
                    last = index + 1
            want[1].append(text[last:])
            if got != want or len(want[1]) != count:
                lines.append('%r gives %r, not %r' % (text, got, want))
            kind = 'nested' if inner else 'flat'
            reach[kind] = reach.get(kind, 0) + 1
        failed += 1 if lines else 0
        for line in lines:
            print('seed %d: the splits: %s' % (seed, line))
    return reach, failed


def folds(shared, seeds):
    reach, failed = {}, 0
    for seed in seeds:
        draw, lines = drawn(seed), []
        for _ in range(48):
            text = '/'.join(flipped(draw, pick(draw, ('ab', 'Src', 'X.c', 'nAme'))) for _ in range(1 + next(draw) % 3))
            text += pick(draw, ('', '/'))
            fold = next(draw) % 2 == 0
            shared.FOLD = fold
            got = stopped(shared.folded, Path(text))
            want = ('gives', fold_of(Path(text), fold))
            if got != want:
                lines.append('%r with FOLD %s gives %r, not %r' % (text, fold, got, want))
            kind = 'fold' if fold and text.casefold() != text else 'kept' if not fold else 'lower'
            reach[kind] = reach.get(kind, 0) + 1
        failed += 1 if lines else 0
        for line in lines:
            print('seed %d: the folds: %s' % (seed, line))
    return reach, failed


def repositories(shared, made):
    faults, (repo, inner, plain) = [], made
    for folder, want in ((repo, True), (inner, False)):
        got = stopped(shared.repository, folder)
        if got != ('gives', want):
            faults.append('repository of %s gives %r, not %s' % (folder.name, got, want))
    old = os.environ.get('PATH', '')
    os.environ['PATH'] = str(plain)
    try:
        got = stopped(shared.repository, repo)
    finally:
        os.environ['PATH'] = old
    if got != ('gives', False):
        faults.append('repository with no git on the path gives %r, not False' % (got,))
    return faults


def config_forced(shared, work):
    faults = []
    for index, (more, want) in enumerate((('[commits]\nwords = 9\n', ('stops', 'project.toml states commits.words, '
                                                                       'and toolchain.toml states it too')),
                                          ('[commits]\nadded_verbs = ["tidy"]\n', ('gives', 20)))):
        base = (work / 'config' / str(index)).resolve()
        (base / '.toolchain').mkdir(parents=True, exist_ok=True)
        (base / '.toolchain' / 'project.toml').write_text(TARGETS + '\n' + more, encoding='utf-8')
        got = stopped(shared.config_of, base)
        got = (got[0], got[1]['commits']['words']) if got[0] == 'gives' else got
        if got != want:
            faults.append('config_of with %r gives %r, not %r' % (more, got, want))
    return faults


def repository_made(work):
    repo, plain = (work / 'git').resolve(), (work / 'plain').resolve()
    (repo / 'inner').mkdir(parents=True, exist_ok=True)
    plain.mkdir(parents=True, exist_ok=True)
    subprocess.run(['git', 'init', '-q', str(repo)], check=True)
    return repo, repo / 'inner', plain


def folds_forced(shared):
    system = os.name == 'nt' or sys.platform == 'darwin'
    return [] if shared.FOLD_FIRST == system else ['FOLD is %s on this system, not %s' % (shared.FOLD_FIRST, system)]


def answered(root, texts, mods, group, given, seeds, work, number):
    shared, build, layout = mods
    if group in CLASSES:
        return settings(shared, group, given, seeds, work, number)
    if group == 'walk':
        given.setdefault('trees', trees_made(seeds, work))
        return walks(shared, given['trees'])
    if group in ('ignore', 'repository'):
        repo, inner, plain = given.setdefault('repos', repository_made(work))
        if group == 'repository':
            return {}, None, repositories(shared, (repo, inner, plain))
        return {}, None, ignores(texts.get('.gitignore') or (root / '.gitignore').read_text(encoding='utf-8'), repo)
    rules = {'merge': merges, 'tags': tags, 'splits': splits, 'folds': folds}
    if group in rules:
        reach, failed = rules[group](shared, seeds)
        more = {'merge': lambda: config_forced(shared, work / ('row%d' % number)), 'folds': lambda: folds_forced(
            shared)}.get(group, list)()
        return reach, failed, more
    base = given.setdefault('made', homed((work / 'made').resolve()))
    forced = {'layout': lambda: faulted(shared, layout), 'made': lambda: cached(shared, base, number),
              'prepared': lambda: prepared(shared, build, base, number)}[group]()
    return {}, None, forced


def main():
    root, work = Path(sys.argv[1]).resolve(), Path(sys.argv[3])
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    finder, given = Tools(root / '.toolchain' / 'tools'), {}
    sys.meta_path.insert(0, finder)
    for number, line in enumerate(sys.stdin, 1):
        group, _, mode = line.strip().partition(' ')
        print('row %d:' % number)
        texts = loaded(root, finder, mode)
        shared = __import__('shared')
        shared.FOLD_FIRST = shared.FOLD
        mods = shared, __import__('build'), __import__('layout')
        reach, failed, faults = answered(root, texts, mods, group, given, seeds, work, number)
        for fault in faults:
            print('the forced %s: %s' % (group, fault))
        for kind in sorted(reach):
            print('the reach of %s: %d' % (kind, reach[kind]))
        print('the forced %s: %d faults' % (group, len(faults)))
        if failed is not None:
            print('the %s: %d seeds, %d fail' % (group, len(seeds), failed))
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    main()
