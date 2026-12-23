# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import contextlib
import importlib
import io
import random
import sys
import types
from pathlib import Path

# The dump rule. Each seed draws a project of 2 parts: programs with sources from 1 pool, and 1 archive. It draws the
# programs that the picked cases run. changed of test.py, with the uses of the picked cases, gives the configuration
# to write, which gives it to dump_jobs of rewrite.py. The rule: the jobs dump each source of the picked programs and
# of each artifact that is not a program, and no other source. Each job has the parts of each artifact of the whole
# project that compiles its source. build.made and settled of rewrite.py are stubs, so nothing compiles.
# Each seed also forces 2 programs that no case runs: 1 with a source of its own, and 1 of the other part with a
# source of a picked program. The rule counts its reach: the sources that it drops, and the parts that come from a
# program that no case runs.
# Each line of the input names a mode. dumped runs the tools as they are. whole makes changed give write the whole
# configuration, as it did. parts makes dump_jobs take the parts from the narrower configuration only.
TARGETS = '["x86_64-linux-gnu", "aarch64-linux-gnu", "aarch64-macos", "x86_64-macos", "x86_64-windows-gnu", ' \
          '"aarch64-windows-gnu"]'
PARTS = '[parts.a]\nname = "A"\nfolder = "a"\nuses = []\nthird_party = []\n\n' \
        '[parts.b]\nname = "B"\nfolder = "b"\nuses = ["a"]\nthird_party = []\n'
CUTS = {
    'whole': ('test.py', '    written = write(dict(scoped, dumped=needed_only(scoped, values, uses)) if uses else '
                         'scoped, values)\n', '    written = write(scoped, values)\n'),
    'parts': ('rewrite.py', "dumped_rows(config, values, tests) if 'dumped' in config else []", '[]'),
}


def loaded(tools, mode):
    for name, module in list(sys.modules.items()):
        if Path(getattr(module, '__file__', None) or '-').parent == tools:
            del sys.modules[name]
    if mode in CUTS:
        name, old, new = CUTS[mode]
        text = (tools / name).read_text(encoding='utf-8')
        if old not in text:
            print('the cut text is not in %s: %s' % (name, old.strip()), flush=True)
        else:
            module = types.ModuleType(name[:-3])
            module.__file__ = str(tools / name)
            sys.modules[name[:-3]] = module
            exec(compile(text.replace(old, new), str(tools / name), 'exec'), module.__dict__)
    return importlib.import_module('test')


def drawn_project(draw, home):
    pool = ['src/s%d.c' % at for at in range(draw.randint(3, 7))]
    programs = []
    for at in range(draw.randint(2, 5)):
        programs.append(('p%d' % at, draw.choice('ab'), sorted(draw.sample(pool, draw.randint(1, min(3, len(pool)))))))
    picked = sorted(draw.sample([name for name, _, _ in programs], draw.randint(1, len(programs))))
    lead = next(one for one in programs if one[0] == picked[0])
    programs.append(('pd', draw.choice('ab'), ['src/d.c']))
    programs.append(('ps', 'b' if lead[1] == 'a' else 'a', [lead[2][0]]))
    archive = ('lib', 'a', [draw.choice(pool)])
    text = '[project]\nname = "picks"\ntargets = %s\n\n%s' % (TARGETS, PARTS)
    for name, part, sources in programs + [archive]:
        text += '\n[[artifact]]\nname = "%s"\nkind = "%s"\npart = "%s"\nsources = [%s]\n' % (
            name, 'archive' if name == 'lib' else 'program', part, ', '.join('"%s"' % one for one in sources))
    (home / '.toolchain').mkdir(parents=True)
    (home / 'src').mkdir()
    (home / 'tests' / 'cases').mkdir(parents=True)
    (home / '.toolchain' / 'project.toml').write_text(text, encoding='utf-8')
    for source in pool + ['src/d.c']:
        (home / source).write_text('int f_%s(void) { return 1; }\n' % Path(source).stem, encoding='utf-8')
    return programs + [archive], picked


def dumped_of(test, home, picked):
    saved = sys.argv
    sys.argv = ['test.py', '--root', str(home)]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            config, values = test.build.ready(test.shared.arguments(), True)
            test.build.made = lambda config, values, tree=None, tests=True: []
            test.rewrite.settled = lambda values, run: None
            args = types.SimpleNamespace(part=None, group=None, k=None)
            cases = [{'name': name, 'run': ['{out}/%s{exe}' % name]} for name in picked]
            jobs = test.changed(args, 'fail', lambda config, values: test.rewrite.dump_jobs(config, values),
                                (config, values), uses=cases)[2]
    finally:
        sys.argv = saved
    found = {}
    for (source, _), (_, parts) in jobs.items():
        found.setdefault(source, set()).update(parts)
    return found


def dump_checked(test, home, seed, reach):
    artifacts, picked = drawn_project(random.Random(seed), home)
    kept = [one for one in artifacts if one[0] in picked or one[0] == 'lib']
    sources = {source for _, _, mine in kept for source in mine}
    parts = {source: {part for _, part, mine in artifacts if source in mine} for source in sources}
    reach['dropped'] += len({source for _, _, mine in artifacts for source in mine} - sources)
    reach['parts'] += sum(parts[source] != {part for _, part, mine in kept if source in mine} for source in sources)
    found = dumped_of(test, home, picked)
    if found == parts:
        return False
    print('seed %d: the picks %s dump %s, and the rule gives %s' % (
        seed, ' '.join(picked), sorted((one, sorted(found[one])) for one in found),
        sorted((one, sorted(parts[one])) for one in parts)), flush=True)
    return True


def main():
    root, seeds, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    seeds = [int(one) for one in seeds.read_text(encoding='utf-8').split()]
    tools = root / '.toolchain' / 'tools'
    sys.path.insert(0, str(tools))
    for number, line in enumerate(sys.stdin):
        mode = line.strip()
        print('row %d:' % (number + 1), flush=True)
        test = loaded(tools, mode)
        reach, failed = {'dropped': 0, 'parts': 0}, 0
        for seed in seeds:
            failed += dump_checked(test, work / str(number) / str(seed), seed, reach)
        print('the dump rule: %d seeds, %d fail' % (len(seeds), failed))
        print('the reach of dropped sources: %d' % reach['dropped'])
        print('the reach of parts from programs that no case runs: %d' % reach['parts'])
        print('the dump rule fails: %s' % ('yes' if failed else 'no'))
        print('row %d done' % (number + 1))
        print('', flush=True)


if __name__ == '__main__':
    main()
