# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import functools
import importlib.abc
import importlib.util
import os
import shutil
import subprocess
import sys
import tomllib
import types
from pathlib import Path

import digests
import guard

MASK = (1 << 64) - 1
LOCAL = '.toolchain/config/toolchain.local.toml'
WINDOWS = ". Write a path of Windows in '...', or with forward slashes"
OUTSIDE = 'which is the home folder or in a cache folder of the user: write a folder outside them'
ONLY = 'only .toolchain/config/toolchain.local.toml holds the settings of one machine'
NOHOME = 'the home folder of the user is not known (Could not determine home directory.): set HOME, or USERPROFILE ' \
         'on Windows'
TARGETS = '[project]\ntargets = ["x86_64-linux-gnu", "aarch64-linux-gnu", "aarch64-macos", ' \
          '"x86_64-windows-gnu", "aarch64-windows-gnu"]\n'
SH = '.toolchain/tools/shared.py'
CUTS = {'no-utf8': (SH, 'except UnicodeDecodeError as error:', 'except KeyError as error:'),
        'no-read': (SH, "    except OSError as error:\n        die('%s cannot be read",
                    "    except KeyError as error:\n        die('%s cannot be read"),
        'no-toml': (SH, '    except ValueError as error:\n        die("%s is no TOML',
                    '    except KeyError as error:\n        die("%s is no TOML'),
        'no-only': (SH, "if set(table) - {'build'} or not isinstance(build, dict) or set(build) - "
                    "{'zig_global_cache'}:", 'if False:'),
        'no-text': (SH, '    if not isinstance(given, str):', '    if False:'),
        'no-empty': (SH, '    if not given.strip():', '    if False:'),
        'no-relative': (SH, '    if not folder.is_absolute():', '    if False:'),
        'no-home': (SH, 'if mine == folded(home) or any(', 'if any('),
        'no-equal': (SH, 'any(mine == cache or mine.startswith', 'any(mine.startswith'),
        'no-cache-resolve': (SH, '[folded(cache.resolve()) for cache in', '[folded(cache) for cache in'),
        'no-home-resolve': (SH, 'home = home_folder().resolve()', 'home = home_folder()'),
        'localappdata-default': (SH, "Path(env.get('LOCALAPPDATA') or home / 'AppData' / 'Local')",
                                 "Path(env.get('LOCALAPPDATA', home / 'AppData' / 'Local'))"),
        'xdg-default': (SH, "Path(env.get('XDG_CACHE_HOME') or home / '.cache')",
                        "Path(env.get('XDG_CACHE_HOME', home / '.cache'))"),
        'no-caches': (SH, "any(mine == cache or mine.startswith(cache + '/') for cache in kept)", 'False'),
        'parents': (SH, "mine == cache or mine.startswith(cache + '/') for cache",
                    "mine == cache or mine.startswith(cache + '/') or cache.startswith(mine + '/') for cache"),
        'no-nested': (SH, "mine.startswith(cache + '/')", 'mine.startswith(cache)'),
        'no-localappdata': (SH, "env.get('LOCALAPPDATA') or ", ''),
        'no-xdg': (SH, "env.get('XDG_CACHE_HOME') or ", ''),
        'no-library': (SH, ", home / 'Library' / 'Caches']", ']'),
        'no-resolve': (SH, 'folder, kept = folder.resolve(), [', 'folder, kept = folder, ['),
        'home-first': (SH, '    if not path.is_file():\n        return None\n    try:\n        text = path.read_text(',
                       '    home_folder()\n    if not path.is_file():\n        return None\n    try:\n'
                       '        text = path.read_text('),
        'no-fold': (SH, 'return text.casefold() if FOLD else text', 'return text'),
        'always-fold': (SH, 'return text.casefold() if FOLD else text', 'return text.casefold()'),
        'no-rstrip': (SH, "text = path.as_posix().rstrip('/')", 'text = path.as_posix()'),
        'fold-system': (SH, "FOLD = os.name == 'nt' or sys.platform == 'darwin'",
                        "FOLD = not (os.name == 'nt' or sys.platform == 'darwin')"),
        'no-file': (SH, '    if folder.exists() and not folder.is_dir():', '    if False:'),
        'no-known': (SH, 'except RuntimeError as error:', 'except KeyError as error:'),
        'no-made': (SH, "    except OSError as error:\n        die('.toolchain/config/%s: zig_global",
                    "    except KeyError as error:\n        die('.toolchain/config/%s: zig_global"),
        'no-exist': (SH, 'folder.mkdir(parents=True, exist_ok=True)', 'folder.mkdir(parents=True)'),
        'no-given': ('.toolchain/tools/build.py', 'os.environ.update(caches_of(config, given))',
                     'os.environ.update(caches_of(config))'),
        'from-disk': ('.toolchain/tools/build.py', 'name: os.path.abspath(path) for', 'name: str(Path(path).resolve()) for'),
        'no-prepare': ('.toolchain/tools/build.py', '    if given:\n        shared.cache_made(given)\n', ''),
        'no-others': (SH, '        if path != where / LOCAL:\n            die(', '        if False:\n            die('),
        'reads-local': (SH, "for path in sorted(where.rglob('*.toml'))\n                if path != where / LOCAL]",
                        "for path in sorted(where.rglob('*.toml'))]"),
        'walks-local': (SH, "                      if Path(folder) / name != root / '.toolchain' / 'config' / LOCAL]",
                        '                      ]'),
        'git-names': (SH, "encoding='utf-8').stdout.split('\\0')", "encoding='latin-1').stdout.split('\\0')"),
        'walks-build': (SH, " and not (name == 'build' and Path(folder) == root)", ''),
        'every-targets': (SH, 'if own.is_file() and not every:', 'if own.is_file():'),
        'no-fault': ('.toolchain/tools/layout.py', '        if path.endswith(LOCAL):', '        if False:'),
        'no-ignore': ('.gitignore', '/.toolchain/config/*.local.toml\n', ''),
        'no-collide': (SH, '        elif key in into:', '        elif False:'),
        'no-deep': (SH, '        if isinstance(into.get(key), dict) and isinstance(value, dict):', '        if False:'),
        'no-join': (SH, '        elif isinstance(into.get(key), list) and isinstance(value, list)',
                    '        elif False and isinstance(into.get(key), list)'),
        'first-name': (SH, 'first = next(whence[at[:n]] for n in range(len(at), 0, -1) if at[:n] in whence)',
                       'first = name'),
        'loose-tag': (SH, 'TAG.fullmatch(args.tag)', 'TAG.match(args.tag)'),
        'no-part': (SH, 'args.part = (args.part or []) + [tag.group(1)]', 'pass'),
        'drop-part': (SH, 'args.part = (args.part or []) + [tag.group(1)]', 'args.part = [tag.group(1)]'),
        'no-depth': (SH, "        if c in '([{':\n            depth += 1",
                     "        if c in '([{':\n            depth += 0"),
        'no-which': (SH, "    if not shutil.which('git'):\n        return False",
                     '    if False:\n        return False'),
        'no-top': (SH, 'Path(top.stdout.strip()).resolve() == Path(root).resolve()', 'True')}


def drawn(seed):
    state = seed or 1
    for _ in range(8):
        state ^= (state << 13) & MASK
        state ^= state >> 7
        state ^= (state << 17) & MASK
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
        module.__file__ = str(self.folder / (module.__name__ + '.py'))
        exec(compiled(self.text(module.__name__ + '.py'), module.__file__), module.__dict__)

    def text(self, name):
        # The text of a tool, with the cut of this mode.
        return self.texts.get(name) or (self.folder / name).read_text(encoding='utf-8')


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
        if text.count(old) != 1:
            print('the cut %s finds no text of %s to change' % (mode, where))
        texts[where] = text.replace(old, new)
        finder.texts[Path(where).name] = texts[where]
    return texts


def stopped(call, *args):
    try:
        return 'gives', digests.gave(call(*args))
    except SystemExit as stop:
        text, head = str(stop.code), Path(sys.argv[0]).name + ': '
        return 'stops', digests.gave(text[len(head):] if text.startswith(head) else text)
    except Exception as error:
        return 'crashes', '%s: %s' % (type(error).__name__, error)


def once(given, key, make):
    if key not in given:
        given[key] = make()
    return given[key]


def written(base, files):
    for name, data in files.items():
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode('utf-8'))
    return base


def counted(reach, kinds):
    for kind in kinds:
        reach[kind] = reach.get(kind, 0) + 1


class Raw:
    def __init__(self, text):
        self.text = text

    def as_posix(self):
        return self.text


class StandIn:
    def __init__(self, values):
        self.values, self.real = values, {name: Path.__dict__.get(name) for name in values}

    def __enter__(self):
        for name, value in self.values.items():
            setattr(Path, name, value)

    def __exit__(self, *failed):
        for name, real in self.real.items():
            if real is None:
                delattr(Path, name)
            else:
                setattr(Path, name, real)


REAL = {'is_file': Path.is_file, 'read_text': Path.read_text}


def home_of(home):
    return classmethod(lambda cls: home)


def no_home(cls):
    raise RuntimeError('Could not determine home directory.')


def no_write(path, *more, **named):
    raise PermissionError(13, 'a stand-in refuses each write: %s' % path)


def served(local, data, refused):
    def is_file(path):
        return data is not None if path == local else REAL['is_file'](path)

    def read_text(path, *more, **named):
        if path != local:
            return REAL['read_text'](path, *more, **named)
        if refused:
            raise PermissionError(13, 'Permission denied')
        return data.decode(named.get('encoding', 'utf-8'))
    return {'is_file': is_file, 'read_text': read_text, 'write_text': no_write, 'write_bytes': no_write}


CLASSES = {'utf8': ('utf8',), 'read': ('none', 'refused'), 'toml': ('toml',),
           'only': ('other-key', 'other-table', 'not-table', 'extra-key'), 'text': ('number', 'boolean', 'list'),
           'empty': ('empty', 'blank'), 'relative': ('relative',), 'home': ('home', 'home-slash'),
           'cache': ('cache', 'parent', 'inside', 'outside', 'none', 'nokey', 'under', 'exact'), 'near': ('near',),
           'file': ('file',), 'nohome': ('none', 'relative', 'absolute'),
           'localappdata': ('in', 'out', 'exact', 'dotted', 'empty-env'),
           'xdg': ('in', 'out', 'exact', 'dotted', 'empty-env'), 'library': ('library',), 'case': ('fold', 'kept'),
           'dots': ('dots-in', 'dots-out')}
DEFAULTS = {'localappdata': 'AppData/Local', 'xdg': '.cache'}
ENVS = {'localappdata': 'LOCALAPPDATA', 'xdg': 'XDG_CACHE_HOME'}
CACHES = ('AppData/Local', '.cache', 'Library/Caches')


def quoted(draw, value):
    return "'%s'" % value if next(draw) % 2 else '"%s"' % value


def texts_of(draw, line):
    return {'none': None, 'toml': line % ('"C:\\%s"' % pick(draw, 'zqkjgy')), 'other-key': '[build]\nother = 1\n',
            'other-table': '[other]\nx = 1\n', 'not-table': 'build = 1\n',
            'extra-key': line % quoted(draw, '/x') + 'more = 2\n', 'nokey': pick(draw, ('', '[build]\n')),
            'number': line % (next(draw) % 99), 'boolean': line % pick(draw, ('true', 'false')),
            'list': line % '["/x"]', 'empty': line % '""', 'blank': line % quoted(draw, ' ' * (1 + next(draw) % 3)),
            'relative': line % quoted(draw, pick(draw, ('cache', 'a/b', './x', 'x/../y')))}


def setting(draw, base, index, seed, group):
    home, sets, env = (base / 'user').as_posix(), (base / 'set').as_posix(), {}
    kind = CLASSES[group][(seed + index) % len(CLASSES[group])]
    tail = pick(draw, ('zig', 'z/c', 'cache'))
    line = '[build]\nzig_global_cache = %s\n'
    texts = texts_of(draw, line)
    if kind == 'utf8':
        text = (line % quoted(draw, '/%s/%s' % (pick(draw, ('caf', 'x', 'dir')), tail))).encode('ascii')
        at = next(draw) % len(text)
        return kind, text[:at] + bytes([0x80 + next(draw) % 0x80]) + text[at:], env, None
    if kind in texts:
        return kind, None if texts[kind] is None else texts[kind].encode('utf-8'), env, None
    if kind in ('refused', 'absolute'):
        value = pick(draw, (home, '%s/%s' % (base.as_posix(), tail), '%s/.cache/%s' % (home, tail)))
    elif kind in ('home', 'home-slash'):
        value = home + ('/' if kind == 'home-slash' else '')
    elif kind == 'exact' and group == 'cache':
        value = '%s/%s%s' % (home, pick(draw, CACHES), pick(draw, ('', '/')))
    elif kind in ('cache', 'library', 'fold', 'kept'):
        folder = 'Library/Caches' if kind == 'library' else pick(draw, CACHES)
        if kind in ('fold', 'kept'):
            other = ''.join(char.upper() if next(draw) % 2 else char.lower() for char in folder)
            folder = other if other != folder else folder.swapcase()
        value = '%s/%s/%s' % (home, folder, tail)
    elif kind == 'parent':
        value = '%s/%s' % (home, pick(draw, ('AppData', 'Library')))
    elif kind in ('in', 'out', 'exact', 'dotted'):
        env[ENVS[group]] = '%s/x/../set' % base.as_posix() if kind == 'dotted' else sets
        value = (sets + pick(draw, ('', '/')) if kind == 'exact' else
                 '%s/%s' % ((base / 'elsewhere').as_posix() if kind == 'out' else sets, tail))
    elif kind == 'empty-env':
        env[ENVS[group]] = ''
        value = '%s/%s/%s' % (home, DEFAULTS[group], tail)
    elif kind == 'inside':
        value = '%s/%s' % (home, pick(draw, ('zig', 'Library/zig', 'AppData/zig')))
    elif kind == 'near':
        value = '%s/%s/%s' % (home, pick(draw, ('.cachex', 'AppData/Localx', 'Library/Caches2')), tail)
    elif kind == 'outside':
        value = '%s/out%d/%s' % (base.as_posix(), index, tail)
    elif kind in ('dots-in', 'dots-out'):
        value = ('%s/x/../%s/%s' if kind == 'dots-in' else '%s/%s/../%s') % (home, pick(draw, CACHES), tail)
    else:
        value = (base / 'afile').as_posix() + ('/zig' if kind == 'under' else '')
    return kind, (line % quoted(draw, value)).encode('utf-8'), env, value


def lexical(path):
    return Path(os.path.normpath(path))


def folded_parts(path, fold):
    return [part.casefold() if fold else part for part in path.parts]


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
    if not (table.keys() <= {'build'} and isinstance(build, dict) and build.keys() <= {'zig_global_cache'}):
        return 'stops', LOCAL + ' holds only [build] zig_global_cache'
    value = build.get('zig_global_cache')
    if value is None:
        return 'gives', None
    if type(value) is not str:
        return 'stops', LOCAL + ': zig_global_cache is a text, the path of a folder'
    if value.isspace() or value == '':
        return 'stops', LOCAL + ': zig_global_cache is empty: write the path of a folder, or remove the key'
    if not Path(value).is_absolute():
        return 'stops', '%s: zig_global_cache is %s, a relative path: write the absolute path of a folder' % (LOCAL,
                                                                                                             value)
    if patch == 'nohome':
        return 'stops', NOHOME
    place = lexical(value)
    roots = [Path(env['LOCALAPPDATA']) if env.get('LOCALAPPDATA') else home.joinpath('AppData', 'Local'),
             Path(env['XDG_CACHE_HOME']) if env.get('XDG_CACHE_HOME') else home.joinpath('.cache'),
             home.joinpath('Library', 'Caches')]
    mine = folded_parts(place, fold)
    if mine == folded_parts(home, fold) or any(
            mine[:len(one)] == one for one in (folded_parts(lexical(root), fold) for root in roots)):
        return 'stops', '%s: zig_global_cache names %s, %s' % (LOCAL, place.as_posix(), OUTSIDE)
    if place.is_file():
        return 'stops', '%s: zig_global_cache names %s, which is a file and not a folder' % (LOCAL, place.as_posix())
    return 'gives', place


def settings_made(seeds, work, group):
    made, base = [], written(work / group, {'user/x': '', 'x/x': '', 'cwd/x': '', 'afile': 'x'})
    for seed in seeds:
        draw, inputs = drawn(seed), []
        for index in range(max(2, len(CLASSES[group]))):
            kind, data, env, value = setting(draw, base, index, seed, group)
            inputs.append((kind, data, env, value, base / 'root', kind != 'kept'))
        made.append((seed, inputs))
    return base, made


def one_setting(shared, base, item, group):
    kind, data, env, value, here, fold = item
    patch = {'read': 'unreadable', 'nohome': 'nohome'}.get(group)
    shared.FOLD = fold
    target = lexical(value) if value else None
    before = target.exists() if target else None
    stand = served(here / LOCAL, data, patch == 'unreadable')
    stand['home'] = classmethod(no_home) if patch == 'nohome' else home_of(base / 'x' / '..' / 'user')
    old = os.getcwd()
    os.chdir(base / 'cwd')
    try:
        with StandIn(stand):
            got = stopped(shared.local, here, dict(env))
    finally:
        os.chdir(old)
    want = wanted(data, env, patch, base / 'user', fold)
    faults = []
    if got != want:
        faults.append('%s %r with %s and FOLD %s gives %s %r, not %s %r' % (kind, data, env, fold, got[0], got[1],
                                                                          want[0], want[1]))
    if target and target.exists() != before:
        faults.append('%s: the folder %s is made, and local makes no folder' % (kind, target.as_posix()))
    return faults


def settings(mods, group, given, seeds, work, texts):
    base, made = once(given, group, lambda: settings_made(seeds, work, group))
    given['drawn'] = [(seed,) + item[:4] for seed, inputs in made for item in inputs]
    reach, failed = {}, set()
    try:
        for seed, inputs in made:
            digests.at(seed)
            for item in inputs:
                for line in one_setting(mods[0], base, item, group):
                    failed.add(seed)
                    print('seed %d: the %s: %s' % (seed, group, line))
                counted(reach, [item[0]])
    finally:
        mods[0].FOLD = given['fold']
    return reach, len(failed), None


def made_class(mods, group, given, seeds, work, texts):
    shared, number = mods[0], given['number']
    base = once(given, 'made', lambda: written(work / 'made', {'afile': 'x'}))
    reach, failed, given['drawn'] = {}, set(), []
    for seed in seeds:
        digests.at(seed)
        draw, found = drawn(seed), []
        deep = 1 + next(draw) % 3
        folder = base.joinpath('r%d_%d' % (number, seed), *['d%d' % one for one in range(deep)])
        got = stopped(shared.cache_made, folder)
        if got != ('gives', None) or not folder.is_dir():
            found.append('cache_made of %s gives %r, and the folder is there: %s' % (folder, got, folder.is_dir()))
        again = stopped(shared.cache_made, folder)
        if again != ('gives', None):
            found.append('cache_made of %s, which is there, gives %r' % (folder, again))
        under = base.joinpath('afile', *['u%d' % one for one in range(1 + next(draw) % 2)])
        given['drawn'].append((seed, deep, under.as_posix()))
        got = stopped(shared.cache_made, under)
        head = '%s: zig_global_cache names %s, and the folder cannot be made: ' % (LOCAL, under.as_posix())
        if got[0] != 'stops' or not got[1].startswith(head) or under.exists():
            found.append('cache_made of %s gives %r, not a stop that starts with %r' % (under, got, head))
        counted(reach, ['depth-%d' % min(deep, 2), 'again'])
        for line in found:
            failed.add(seed)
            print('seed %d: the made: %s' % (seed, line))
    return reach, len(failed), None


def from_text(build, config):
    real, want = os.path.realpath, build.caches_of(config)
    os.path.realpath = lambda path, **more: real(path, **more) + '-moved'
    try:
        return build.caches_of(config) == want
    finally:
        os.path.realpath = real


def prepared(mods, group, given, seeds, work, texts):
    shared, build, number = mods[0], __import__('build'), given['number']
    old_argv, old_env, old_unset = sys.argv, dict(os.environ), dict(shared.UNSET)
    reals = shared.local, shared.this_target, shared.macos_sdk, build.fetch.zig_found
    config = shared.config_of(shared.HERE, False)
    target = next(iter(config['targets']))
    shared.this_target = lambda targets: None
    shared.macos_sdk = lambda: (None, 'a stand-in')
    build.fetch.zig_found = lambda zig: 'zig'
    reach, failed, given['drawn'] = {}, set(), []
    try:
        for seed in seeds:
            digests.at(seed)
            draw = drawn(seed)
            names = [pick(draw, ('d', 'a b', 'zig-cache', 'c.1')) for _ in range(1 + next(draw) % 2)]
            folder = (work / 'prepared' / ('r%d_%d' % (number, seed))).joinpath(*names)
            given_folder = folder if next(draw) % 3 else None
            place = pick(draw, ('build/zig-cache', 'build/c', '../c/d', 'c'))
            given['drawn'].append((seed, names, bool(given_folder), place))
            shared.local = lambda root=None, env=None, folder=given_folder: folder
            sys.argv = ['build.py', '--root', str(shared.HERE), '--target', target]
            try:
                got = stopped(build.prepared, shared.arguments('--leave', pack='--pack', join='--join'))
                cache = Path(shared.HERE, os.environ.get('ZIG_GLOBAL_CACHE_DIR', '-')).resolve()
            finally:
                os.environ.clear()
                os.environ.update(old_env)
            want = given_folder or (shared.HERE / 'build' / 'zig-cache' / 'global').resolve()
            if got[0] != 'gives' or cache != want or (given_folder and not folder.is_dir()):
                failed.add(seed)
                print('seed %d: the prepared: %s gives %s, the global cache %s, not %s' % (seed, given_folder, got[0],
                                                                                           cache, want))
            counted(reach, ['setting' if given_folder else 'default'])
            if not from_text(build, dict(config, build=dict(config['build'], cache=place))):
                failed.add(seed)
                print('seed %d: the prepared: a disk that gives another path for %s changes the caches' % (seed, place))
    finally:
        sys.argv, (shared.local, shared.this_target, shared.macos_sdk, build.fetch.zig_found) = old_argv, reals
        shared.UNSET.clear()
        shared.UNSET.update(old_unset)
    return reach, len(failed), None


TREE = ['kept.txt', 'build/out.o', 'sub/build/x.c', 'tests/t.c', '.toolchain/tests/u.toml', '__pycache__/a.pyc',
        '.toolchain/config/a.toml', LOCAL, '.toolchain/config/other.local.toml',
        '.toolchain/config/sub/toolchain.local.toml', '.toolchain/toolchain.local.toml', 'x.local.toml']


NAMED = 'src/\xe9 \u4e2d.txt'


def machine_only(name):
    return name.startswith('.toolchain/config/') and name.endswith('.local.toml')


def tree_made(base, chosen, names):
    files = {name: '[x]\nkey = 1\n' if name.endswith('.toml') else 'x\n' for name in chosen}
    files['.toolchain/project.toml'] = '[project]\ntargets = %s\n' % names
    if LOCAL in chosen:
        files[LOCAL] = '[build]\nzig_global_cache = "/x"\n'
    return written(base, files), chosen + ['.toolchain/project.toml']


def trees_made(seeds, work, every):
    made = []
    for seed in seeds:
        draw = drawn(seed)
        for index in range(3):
            chosen = ['kept.txt'] + [name for name in TREE[1:] if next(draw) % 3 == 0]
            if index == 2:
                chosen = [name for name in chosen if not machine_only(name)] + [LOCAL]
            names = [name for name in every if next(draw) % 2][:len(every) - 1] or every[:1]
            chosen += [NAMED] * (index == 0)
            made.append((seed,) + tree_made(work / 'trees' / ('s%d' % seed) / str(index), chosen, names))
    return made


def tree_wanted(chosen):
    others = sorted(Path(name).relative_to('.toolchain/config') for name in chosen
                    if machine_only(name) and name != LOCAL)
    if others:
        return 'stops', '.toolchain/config/%s: %s' % (others[0].as_posix(), ONLY)
    walked = sorted(name for name in chosen if Path(name).parts[0] not in ('tests', 'build', '__pycache__')
                    and Path(name).parts[:2] != ('.toolchain', 'tests') and name != LOCAL)
    return 'gives', walked


def walks(mods, group, given, seeds, work, texts):
    shared = mods[0]
    every = once(given, 'every', lambda: sorted(tomllib.loads((shared.HERE / '.toolchain' / 'toolchain.toml').read_text(
        encoding='utf-8'))['targets']))
    made = once(given, 'trees', lambda: trees_made(seeds, work, every))
    given['drawn'] = [(seed, chosen) for seed, _, chosen in made]
    reach, failed = {}, set()
    for seed, base, chosen in made:
        digests.at(seed)
        want, found = tree_wanted(chosen), []
        config = stopped(shared.config_of, base, True)
        if want[0] == 'stops' and config != want:
            found.append('config_of %s gives %r, not %r' % (sorted(chosen), config, want))
        if want[0] == 'gives':
            read = config[0] == 'gives' and config[1].get('x', {}).get('key') == 1
            if config[0] != 'gives' or 'zig_global_cache' in config[1].get('build', {}) or (
                    '.toolchain/config/a.toml' in chosen) != read or sorted(config[1].get('targets', {})) != every:
                found.append('config_of %s gives %r' % (sorted(chosen), config))
        real, shared.repository = shared.repository, lambda folder: False
        got = stopped(lambda: sorted(shared.ours(base)))
        shared.repository = real
        if got != want:
            found.append('ours %s gives %r, not %r' % (sorted(chosen), got, want))
        if want[0] == 'gives' and NAMED in chosen:
            listed = sorted(name for name in chosen if not name.startswith(('tests/', '.toolchain/tests/')))
            repository_made(base)
            got = stopped(lambda: sorted(shared.ours(base)))
            shutil.rmtree(base / '.git')
            counted(reach, {'git'})
            if got != ('gives', listed):
                found.append('ours of git %s gives %r, not %r' % (sorted(chosen), got, listed))
        kinds = {'other'} if want[0] == 'stops' else {'walk', 'every'} | ({'machine'} if LOCAL in chosen else set())
        counted(reach, kinds | ({'build'} if want[0] == 'gives' and 'build/out.o' in chosen else set()))
        for line in found:
            failed.add(seed)
            print('seed %d: the walk: %s' % (seed, line))
    return reach, len(failed), None


def paths_drawn(draw):
    paths = []
    for _ in range(12):
        top = pick(draw, (('.toolchain', 'config'), ('.toolchain', 'config'), ('.toolchain',), ('src',), ()))
        middle = tuple(pick(draw, ('sub', 'a_b', 'x')) for _ in range(next(draw) % 3 if top else 0))
        name = pick(draw, ('toolchain', 'other', 'machine', 'a_b')) + pick(draw, ('.local.toml', '.local.toml',
                                                                                  '.toml', '.local.c'))
        paths.append('/'.join(top + middle + (name,)))
    return paths


def repository_made(work):
    repo = written(work, {'.git/HEAD': 'ref: refs/heads/main\n'})
    for folder in ('objects', 'refs'):
        (repo / '.git' / folder).mkdir(exist_ok=True)
    return repo


def lines_of(mods, group, given, seeds, work, texts, root):
    shared = mods[0]
    drawn_paths = once(given, 'paths', lambda: [(seed, paths_drawn(drawn(seed))) for seed in seeds])
    given['drawn'] = drawn_paths
    reach, failed = {}, set()
    if group == 'ignore':
        repo = once(given, 'git', lambda: repository_made(work / 'git'))
        gitignore = texts.get('.gitignore') or (root / '.gitignore').read_text(encoding='utf-8')
        (repo / '.gitignore').write_text(gitignore, encoding='utf-8', newline='\n')
        every = sorted({path for _, paths in drawn_paths for path in paths})
        done = subprocess.run(['git', '-C', str(repo), 'check-ignore', '--stdin'], capture_output=True,
                              input=('\n'.join(every) + '\n').encode('utf-8'))
        ignored = set(done.stdout.decode('utf-8').split()) if done.returncode < 2 else None
    else:
        every = sorted({path for _, paths in drawn_paths for path in paths})
        layout = __import__('layout')
        found = stopped(lambda: [fault for fault in layout.faults(shared.HERE, every) if 'one machine' in fault])
    for seed, paths in drawn_paths:
        digests.at(seed)
        for path in paths:
            parts = Path(path).parts
            machine = parts[-1].endswith('.local.toml')
            if group == 'layout':
                got = found if found[0] != 'gives' else ('gives', [fault for fault in found[1]
                                                                   if fault.startswith(path + ': ')])
                want = ('gives', ['%s: the settings of one machine: git must ignore this file' % path] if machine
                        else [])
                kind = 'fault' if machine else 'clean'
            else:
                hit = machine and len(parts) == 3 and parts[:2] == ('.toolchain', 'config')
                got, want = None if ignored is None else path in ignored, hit
                kind = 'ignored' if hit else 'deep' if machine and parts[:2] == ('.toolchain', 'config') else 'kept'
            if got is not None and (group == 'ignore' or got[0] != 'crashes'):
                digests.gave(got)
            if got != want:
                failed.add(seed)
                print('seed %d: the %s: %s gives %r, not %r' % (seed, group, path, got, want))
            counted(reach, [kind])
    return reach, len(failed), None


def holder(files, at, before):
    for size in range(len(at), 0, -1):
        for name, table in files[:before]:
            node = table
            for key in at[:size]:
                node = node.get(key) if isinstance(node, dict) else None
            if node is not None:
                return name
    return None


def merged_wanted(files):
    raw, result = copied(files), {}

    def joined(into, more, above, index):
        for key, value in more.items():
            at, old = above + (key,), into.get(key)
            if isinstance(old, dict) and isinstance(value, dict):
                stop = joined(old, value, at, index)
                if stop:
                    return stop
            elif isinstance(old, list) and isinstance(value, list) and all(type(one) is dict for one in old + value):
                into[key] = old + value
            elif key in into:
                return '%s states %s, and %s states it too' % (raw[index][0], '.'.join(at), holder(raw, at, index))
            else:
                into[key] = value
        return None

    for index, (name, table) in enumerate(copied(files)):
        stop = joined(result, table, (), index)
        if stop:
            return 'stops', stop
    return 'gives', result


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


def shared_merge(shared, files):
    whole, whence = {}, {}
    for name, table in files:
        shared.merged(whole, table, name, whence)
    return whole


def lists_in(table):
    return any(isinstance(value, list) and len(value) > 1 and isinstance(value[0], dict) or isinstance(value, dict)
               and lists_in(value) for value in table.values())


NAMES = ('toolchain.toml', 'project.toml', 'config/a.toml')
MERGES = [list(zip(NAMES, tables)) for tables in (
    ({'a': [{'n': 1}]}, {'a': [{'n': 2}]}, {}), ({'a': {'b': 1}}, {'a': {'c': 2}}, {'a': {'c': 3}}),
    ({'a': 1}, {'b': {'c': 1}}, {'b': {'c': 2}}))]


def merges(mods, group, given, seeds, work, texts):
    shared, given['drawn'] = mods[0], []
    reach, failed, faults = {}, set(), []
    for seed in seeds:
        digests.at(seed)
        draw = drawn(seed)
        for _ in range(48):
            files = [(name, table_drawn(draw, 0)) for name in NAMES]
            given['drawn'].append((seed, copied(files)))
            want = merged_wanted(files)
            got = stopped(shared_merge, shared, copied(files))
            if got != want:
                failed.add(seed)
                print('seed %d: the merge: %r gives %r, not %r' % (seed, files, got, want))
            kinds = {'collide' if want[0] == 'stops' else 'join'}
            later = want[0] == 'stops' and 'toolchain' not in want[1].split(', and ')[1]
            kinds |= {'collide-first'} if later else set()
            kinds |= {'lists'} if want[0] == 'gives' and lists_in(want[1]) else set()
            shares = [key for key in 'abcdef' if sum(isinstance(table.get(key), dict) for _, table in files) > 1]
            counted(reach, kinds | ({'deep'} if want[0] == 'gives' and shares else set()))
    digests.at(None)
    for files in MERGES:
        want, got = merged_wanted(files), stopped(shared_merge, shared, copied(files))
        faults += [] if got == want else ['%r gives %r, not %r' % (files, got, want)]
    for index, (more, want) in enumerate((('[commits]\nwords = 9\n', ('stops', 'project.toml states commits.words, '
                                                                       'and toolchain.toml states it too')),
                                          ('[commits]\nadded_verbs = ["tidy"]\n', ('gives', 20)))):
        base = written(work / 'config' / ('r%d_%d' % (given['number'], index)),
                       {'.toolchain/project.toml': TARGETS + '\n' + more})
        got = stopped(shared.config_of, base)
        got = (got[0], got[1]['commits']['words']) if got[0] == 'gives' else got
        faults += [] if got == want else ['config_of with %r gives %r, not %r' % (more, got, want)]
    return reach, len(failed), faults


def tag_wanted(tag, parts):
    head, mark, version = tag.rpartition('v')
    numbers = version.split('.')
    good = mark and len(numbers) == 3 and all(one.isascii() and one.isdigit() for one in numbers)
    if head == '' and good:
        return 'gives', parts or ['none']
    if head.endswith('-') and len(head) > 1 and good and all(char in 'abcdefghijklmnopqrstuvwxyz0123456789_'
                                                             for char in head[:-1]):
        return 'gives', parts + [head[:-1]]
    return 'stops', 'the tag %s is not v<major>.<minor>.<patch> or <part>-v<major>.<minor>.<patch>' % tag


def tag_drawn(draw):
    part = pick(draw, ('', 'alpha-', 'a_b-', 'x9-', 'Alpha-', 'a.b-', '-'))
    version = pick(draw, ('1.2.3', '10.0.07', '1.2.3', '1.2', '1.2.3.4', '1.2.x', '1.2.3-rc'))
    return part + pick(draw, ('v', 'v', 'v', 'v', 'V', '')) + version


TAGS = [('v1.2.3', []), ('alpha-v1.2.3', []), ('v1.2.3.4', []), ('alpha-v1.2.3', ['beta'])]


def tags(mods, group, given, seeds, work, texts):
    shared = mods[0]
    reach, failed, faults, old = {}, set(), [], sys.argv
    drawn_tags = [(seed, tag_drawn(draw), ['p%d' % (next(draw) % 3)] if next(draw) % 3 == 0 else [])
                  for seed in seeds for draw in [drawn(seed)] for _ in range(12)]
    given['drawn'] = drawn_tags
    try:
        for seed, tag, parts in drawn_tags + [('forced', tag, parts) for tag, parts in TAGS]:
            digests.at(seed)
            sys.argv = ['rules.py'] + [item for part in parts for item in ('--part', part)] + ['--tag=' + tag]
            got = stopped(shared.arguments)
            got = (got[0], got[1].part or ['none']) if got[0] == 'gives' else got
            want = tag_wanted(tag, parts)
            if got != want:
                line = '%s with the parts %s gives %r, not %r' % (tag, parts, got, want)
                if seed == 'forced':
                    faults.append(line)
                else:
                    failed.add(seed)
                    print('seed %d: the tags: %s' % (seed, line))
            if seed != 'forced':
                kind = 'bad-tag' if want[0] == 'stops' else 'project' if want[1] == (parts or ['none']) else 'part'
                counted(reach, {kind} | ({'with-part'} if parts and kind == 'part' else set()))
    finally:
        sys.argv = old
    return reach, len(failed), faults


def split_drawn(draw, depth):
    parts = []
    for _ in range(1 + next(draw) % 3):
        word = pick(draw, ('a', 'bc', ''))
        if depth < 2 and next(draw) % 2:
            shut = pick(draw, ('()', '[]', '{}'))
            word += shut[0] + split_drawn(draw, depth + 1)[0] + shut[1]
        parts.append(word)
    return ','.join(parts), parts


def splits(mods, group, given, seeds, work, texts):
    shared, given['drawn'] = mods[0], []
    reach, failed = {}, set()
    for seed in seeds:
        digests.at(seed)
        draw = drawn(seed)
        for _ in range(48):
            text, parts = split_drawn(draw, 0)
            given['drawn'].append((seed, text))
            got = stopped(shared.split_top, text, ',')
            if got != ('gives', parts):
                failed.add(seed)
                print('seed %d: the splits: %r gives %r, not %r' % (seed, text, got, parts))
            counted(reach, ['nested' if any(',' in part for part in parts) else 'flat'])
    digests.at(None)
    got = stopped(shared.split_top, 'a(b,c),d', ',')
    return reach, len(failed), [] if got == ('gives', ['a(b,c)', 'd']) else ['a(b,c),d gives %r' % (got,)]


def folds(mods, group, given, seeds, work, texts):
    shared = mods[0]
    reach, failed, faults = {}, set(), []
    system = os.name == 'nt' or sys.platform == 'darwin'
    drawn_paths = []
    for seed in seeds:
        digests.at(seed)
        draw = drawn(seed)
        for _ in range(48):
            words = [''.join(char.upper() if next(draw) % 2 else char for char in pick(draw, ('ab', 'src', 'x.c')))
                     for _ in range(1 + next(draw) % 3)]
            drawn_paths.append((seed, '/'.join(words) + pick(draw, ('', '', '/')), pick(draw, (True, False, None))))
    given['drawn'] = drawn_paths
    for seed, text, fold in drawn_paths + [('forced', 'A/B/', True), ('forced', 'A/B/', False)]:
        digests.at(seed)
        shared.FOLD = given['fold'] if fold is None else fold
        got = stopped(shared.folded, Raw(text))
        bare = text[:-1] if text.endswith('/') else text
        want = ('gives', bare.casefold() if (system if fold is None else fold) else bare)
        if got != want:
            line = '%r with FOLD %s gives %r, not %r' % (text, fold, got, want)
            if seed == 'forced':
                faults.append(line)
            else:
                failed.add(seed)
                print('seed %d: the folds: %s' % (seed, line))
        if seed != 'forced':
            kinds = {'system' if fold is None else ('fold' if bare != bare.lower() else 'lower') if fold else 'kept'}
            counted(reach, kinds | ({'slash'} if text.endswith('/') else set()))
    shared.FOLD = given['fold']
    return reach, len(failed), faults


def repositories(mods, group, given, seeds, work, texts):
    shared = mods[0]
    repo = once(given, 'git', lambda: repository_made(work / 'git'))
    reach, failed, asked, given['drawn'] = {}, set(), {}, []
    for seed in seeds:
        digests.at(None)
        deep = next(drawn(seed)) % 2
        given['drawn'].append((seed, deep))
        folder = repo.joinpath(*['d%d' % one for one in range(deep)])
        folder.mkdir(parents=True, exist_ok=True)
        got = once(asked, deep, lambda: stopped(shared.repository, folder))
        digests.at(seed)
        if got[0] != 'crashes':
            digests.gave(got)
        real, shared.shutil = shared.shutil, types.SimpleNamespace(which=lambda name: None)
        nogit = stopped(shared.repository, folder)
        shared.shutil = real
        if got != ('gives', deep == 0) or nogit != ('gives', False):
            failed.add(seed)
            print('seed %d: the repository: %s gives %r, and with no git %r' % (seed, folder, got, nogit))
        counted(reach, ['root' if deep == 0 else 'inner'])
    return reach, len(failed), None


def answered(root, texts, mods, group, given, seeds, work):
    if group in CLASSES:
        return settings(mods, group, given, seeds, work, texts)
    if group in ('layout', 'ignore'):
        return lines_of(mods, group, given, seeds, work, texts, root)
    return {'made': made_class, 'prepared': prepared, 'walk': walks, 'merge': merges, 'tags': tags,
            'splits': splits, 'folds': folds, 'repository': repositories}[group](mods, group, given, seeds, work,
                                                                                  texts)


def main():
    root, work = Path(sys.argv[1]).resolve(), Path(sys.argv[3])
    work.mkdir(parents=True, exist_ok=True)
    work = work.resolve()
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]
    finder, given, kept, cut = Tools(root / '.toolchain' / 'tools'), {}, {}, None
    sys.meta_path.insert(0, finder)
    for number, line in enumerate(sys.stdin, 1):
        group, _, mode = line.strip().partition(' ')
        print('row %d:' % number)
        key = (group, mode if mode in CUTS else '')
        if key not in kept:
            if key[1] != cut:
                texts, cut = loaded(root, finder, key[1]), key[1]
                shared = __import__('shared')
                given['fold'] = shared.FOLD
                mods = shared,
            given['number'] = number
            reach, failed, faults = answered(root, texts, mods, group, given, seeds, work)
            lines = ['the forced %s: %s' % (group, fault) for fault in faults or []]
            lines += ['the reach of %s: %d' % (kind, reach[kind]) for kind in sorted(reach)]
            lines += [] if faults is None else ['the forced %s: %d faults' % (group, len(faults))]
            lines.append(digests.by_seed(seeds, given['drawn'], work))
            kept[key] = lines + ['the %s: %d seeds, %d fail' % (group, len(seeds), failed)]
        print('\n'.join(kept[key]))
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
