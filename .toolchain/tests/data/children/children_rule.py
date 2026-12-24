# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import concurrent.futures
import contextlib
import io
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'shared'))

import rules
import digests
import guard

SHARED, LOCKS = '.toolchain/tools/shared.py', '.toolchain/tools/locks.py'
NAMES = ('TMP', 'TEMP', 'TMPDIR', 'ZIG_GLOBAL_CACHE_DIR', 'ZIG_LOCAL_CACHE_DIR')
PLACES = ('MC23T_LOCKS', 'MC23T_MACHINE')
CHILD = 'import json, os, sys, tempfile\n' \
        'found = {name: os.environ.get(name) for name in %r}\n' \
        "print('CHILD ' + json.dumps([found, tempfile.gettempdir()]))\n" % (NAMES,)
PROBE = '''import json
import subprocess
import sys

import locks
import shared

given = json.loads(sys.argv[1])
if given['unstated'] and locks.os.name == 'nt':
    locks.winreg.HKEY_CURRENT_USER = -1
subprocess.run([sys.executable, '-c', given['child']])
print('LOCKS ' + json.dumps(locks.folder().as_posix()), flush=True)
if given['take']:
    handle = locks.opened('gpu')
    print('TOOK ' + json.dumps(locks.took(handle)), flush=True)
if given['next']:
    subprocess.run(given['next'], env=given['env'])
'''
TOOL = {'project': ('cla.py', 'cla'), 'alone': ('cla.py', None), 'clean': ('clean.py', 'clean')}
CUTS = {'no-tmp': (SHARED, "TEMPS = ('TMP', 'TEMP', 'TMPDIR')", "TEMPS = ('TEMP', 'TMPDIR')"),
        'no-temp': (SHARED, "TEMPS = ('TMP', 'TEMP', 'TMPDIR')", "TEMPS = ('TMP', 'TMPDIR')"),
        'no-tmpdir': (SHARED, "TEMPS = ('TMP', 'TEMP', 'TMPDIR')", "TEMPS = ('TMP', 'TEMP')"),
        'no-caches': (SHARED, 'os.environ.update({name: str(one)', 'dict({name: str(one)'),
        'no-local-file': (SHARED, "caches(root, build['cache'], local(root))", "caches(root, build['cache'])"),
        'no-folder': (SHARED, '    temp.mkdir(parents=True, exist_ok=True)\n', ''),
        'one-build': (SHARED, "root / build['folder'] / 'tmp'", "root / 'build' / 'tmp'"),
        'one-cache': (SHARED, "caches(root, build['cache'], ", "caches(root, 'build/zig-cache', "),
        'not-alone': (SHARED, 'INSIDE = Path(sys.argv[0]).name not in OUTSIDE and', 'INSIDE = False and'),
        'clean-too': (SHARED, "OUTSIDE = ('clean.py',)", 'OUTSIDE = ()'),
        'locks-of-the-run': (LOCKS, "or machine())", "or Path(os.environ.get('TMP', '.')) / 'mc23t-locks')"),
        'temp-of-the-run': (LOCKS, '    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, SYSTEM) as key:\n',
                            "    return os.environ['TMP']\n    with winreg.OpenKey(0, '') as key:\n"),
        'no-stated-place': (LOCKS, "os.environ.get('MC23T_LOCKS') or machine()", 'machine()')}
rules.CUTS = CUTS


def tree(draw, base, name, user, reached):
    build = rules.pick(draw, ('build', 'out', 'made/here'))
    cache = rules.pick(draw, ('build/zig-cache', 'out/cache'))
    files = {'.toolchain/toolchain.toml': '[build]\nfolder = "%s"\ncache = "%s"\n' % (build, cache)}
    root, want = base / name, {}
    want.update(dict.fromkeys(NAMES[:3], str(root / build / 'tmp')))
    want.update({'ZIG_GLOBAL_CACHE_DIR': str(root / cache / 'global'), 'ZIG_LOCAL_CACHE_DIR': str(root / cache / 'local')})
    if next(draw) % 2:
        apart = base / 'apart' / name
        files['.toolchain/config/toolchain.local.toml'] = "[build]\nzig_global_cache = '%s'\n" % apart
        want['ZIG_GLOBAL_CACHE_DIR'] = str(apart)
        reached.append('a global cache of the local file')
    env = {}
    for one in NAMES:
        kind = rules.pick(draw, ('unset', 'the folder of the user', 'a folder that is not there'))
        reached.append('%s: %s' % (one, kind))
        if kind != 'unset':
            env[one] = str(user if kind == 'the folder of the user' else user / 'gone')
    way = rules.pick(draw, ('project', 'project', 'alone', 'clean'))
    reached.append('the way ' + way)
    return {'files': files, 'root': root, 'want': want, 'env': env, 'way': way, 'build': build}


def world(draw, base):
    reached, user = [], base / 'user'
    trees = [tree(draw, base, name, user, reached) for name in ('one', 'two')]
    place = rules.pick(draw, ('none', 'MC23T_LOCKS', 'MC23T_MACHINE', 'both'))
    reached.append('the places %s' % place)
    places = {one: str(base / one) for one in PLACES if place in (one, 'both')}
    unstated = next(draw) % 2 == 0
    if unstated and place == 'none':
        reached.append('no TEMP of the user')
    folder = base / 'MC23T_LOCKS' if 'MC23T_LOCKS' in places else base / 'MC23T_MACHINE' / 'mc23t-locks'
    return {'base': base, 'user': user, 'trees': trees, 'places': places, 'folder': folder.as_posix() if places else None,
            'reached': reached, 'unstated': unstated}


def command(one, given):
    tool, name = TOOL[one['way']]
    program = [str(one['root'] / 'project.py'), name] if name else [str(one['root'] / '.toolchain' / 'tools' / tool)]
    return [sys.executable] + program + [json.dumps(given)]


def environment_of(one, item):
    kept = {name: value for name, value in item['kept'].items() if name not in NAMES + PLACES}
    home = str(item['base'] / 'home')
    return dict(kept, HOME=home, USERPROFILE=home, **item['places'], **one['env'])


def installed(root, item, texts):
    # Python takes the last folder when no variable names a folder that is there. Without it, it writes into Windows.
    for name in ('user', 'home', 'home/AppData/Local/Temp'):
        (item['base'] / name).mkdir(parents=True, exist_ok=True)
    for one in item['trees']:
        files = {name: texts.get(name) or (root / name).read_text(encoding='utf-8')
                 for name in ('project.py', SHARED, LOCKS)}
        tools = {'.toolchain/tools/%s' % tool: PROBE for tool, _ in TOOL.values()}
        rules.written(one['root'], {**files, **tools, **one['files']})


def answers(item):
    one, two = item['trees']
    take = bool(item['places'])
    given = {'child': CHILD, 'take': take, 'unstated': item['unstated'], 'next': None, 'env': None}
    more = dict(given, next=command(two, given), env=environment_of(two, item))
    done = subprocess.run(command(one, more), env=environment_of(one, item), capture_output=True, text=True)
    found = {'CHILD': [], 'LOCKS': [], 'TOOK': []}
    for line in done.stdout.splitlines():
        name, _, value = line.partition(' ')
        if name in found:
            found[name].append(json.loads(value))
    return found, done.stderr


def judged(item):
    found, errors = answers(item)
    item['answer'] = found['TOOK'] + [len(found['CHILD']), len(found['LOCKS'])]
    if len(found['CHILD']) != 2 or len(found['LOCKS']) != 2:
        return ['no answer: %s' % errors[-300:]]
    faults = []
    for one, (got, temp) in zip(item['trees'], found['CHILD']):
        if one['way'] == 'clean':
            want = {name: one['env'].get(name) for name in NAMES}
            faults += ['clean makes the build folder'] * (one['root'] / one['build']).exists()
        else:
            want = one['want']
            faults += ['the temporary folder is %s' % temp] * (Path(temp) != Path(want['TMP']))
        faults += ['%s of a grandchild by %s is %s, not %s' % (name, one['way'], got[name], want[name])
                   for name in NAMES if got[name] != want[name]]
    first, second = found['LOCKS']
    if first != second:
        faults.append('the locks of 2 worktrees are in %s and %s' % (first, second))
    if item['folder'] and first != item['folder']:
        faults.append('the locks are in %s, not %s' % (first, item['folder']))
    own = [one['root'] for one in item['trees']] + [item['user']]
    if any(Path(first).is_relative_to(folder) for folder in own):
        faults.append('the locks are in a folder of the run: %s' % first)
    if item['places'] and found['TOOK'] != [True, False]:
        faults.append('2 worktrees take 1 lock: %s' % found['TOOK'])
    return faults


def run_mode(made, root, texts, folder):
    reach, failed = {}, 0
    items = [(seed, item) for seed, worlds in made(folder) for item in worlds]
    for _, item in items:
        installed(root, item, texts)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        found = list(pool.map(judged, [item for _, item in items]))
    for (seed, item), faults in zip(items, found):
        digests.at(seed)
        digests.gave(item['answer']) if any(item['answer']) else None
        rules.counted(reach, item['reached'])
        for fault in faults[:3]:
            print('seed %d: %s' % (seed, fault))
    failed = {seed for (seed, _), faults in zip(items, found) if faults}
    seeds = {}
    for seed, item in items:
        digests.at(seed)
        seeds.setdefault(seed, []).append(item['reached'])
    print(digests.by_seed(list(seeds), [(seed, item['reached']) for seed, item in items]))
    for name in sorted(reach):
        print('the reach of %s: %d' % (name, reach[name]))
    print('the environment of the children: %d seeds, %d fail' % (len(seeds), len(failed)))


def main():
    root, work = Path(sys.argv[1]).resolve(), Path(sys.argv[3])
    work.mkdir(parents=True, exist_ok=True)
    work, kept = work.resolve(), dict(os.environ)
    seeds = [int(one) for one in Path(sys.argv[2]).read_text(encoding='utf-8').split()]

    def made(folder):
        for seed in seeds:
            draw = rules.drawn(seed)
            yield seed, [dict(world(draw, folder / ('%d-%d' % (seed, number))), kept=kept) for number in range(6)]

    told = {}
    for number, line in enumerate(sys.stdin, 1):
        mode, out = line.strip(), io.StringIO()
        print('row %d:' % number)
        if mode not in told:
            texts = {}
            with contextlib.redirect_stdout(out):
                if mode in CUTS:
                    where, old, new = CUTS[mode]
                    text = (root / where).read_text(encoding='utf-8')
                    if text.count(old) != 1:
                        print('the cut %s finds no text of %s to change' % (mode, where))
                    texts[where] = text.replace(old, new)
                run_mode(made, root, texts, work / ('m%d' % len(told)))
            told[mode] = out.getvalue()
        print('%srow %d done' % (told[mode], number), flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
