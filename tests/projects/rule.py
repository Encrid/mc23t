# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""rule runs 1 rule: python rule.py <folder>/<rule> <seeds> <build> <case> [<fault>]

With the word faults, it runs the rule 1 time with each of its faults. It then
fails if the rule noticed each one. So the false variant of a case needs no list
of the faults.

A rule with long faults has them in parts, and each part is a false variant of
its own. `faults 1/2` runs each second fault from the first one, and `faults 2/2`
runs the rest. tools/planted_texts.py makes sure that the parts of a case file
have each fault 1 time.

The good form of a rule can be long too. `part 1/2` then runs each second thing of
its table IN_PARTS, and `part 2/2` runs the rest. The parts of its cases must have
each thing 1 time. A run with a fault has all of them.

The word claims runs the good form 1 time for each claim that a fault names, only
the part of the rule for that claim. Each one must hold. A claim that is red there
is red with each of its faults, so they prove nothing. No case has this word. It
runs before a release, for all rules.

Each seed must notice each fault. A fault that 1 seed misses is found only by
luck, and the next change of the draw can lose it. So a rule makes the shape that
a fault needs in each seed, and draws the rest.

A rule is a module in a folder beside this one. It has:

FAULTS   The faults that the rule must notice. Each has its change of a tool: a
         file, the text there, and the text in its place. Then comes the name
         of the claim that it breaks, whole. A fault that breaks another claim
         does not count as noticed.
stop     Optional, in the row of a fault, before its claim: the error with
         which the tool stops, from its kind on. If the systems give different
         kinds, the row has that of this system. A row has it only if the fault
         itself is that the tool stops. Each other error of a tool is an
         accident: each claim is red then, so the fault does not count as
         noticed. Nobody writes a stop to make an accident good. A stop that
         does not come is a fault too. An error in the good form is a fault of
         the rule.
FAULTS_OF
         Optional. More faults, for each system by its name in Python. A run
         does those of its own system, and names each other one as not run.
         It is for a rule that proves something on each system. If a whole rule
         is for 1 system, its case says so with the key systems.
CLAIMS   The name of each claim, 1 time. A rule with a name 2 times, with a fault
         that names no claim, or with a broken claim that has no name here, stops.
holds    Gets a stream of numbers and a World. It breaks off with Broken if the
         rule does not hold, and gives the text of what the tools answered.

IN_PARTS Optional. The things that a part of the good form can divide. The rule
         gives them and world.part to share_of. A rule without this table
         refuses the word part.
STORES   Optional. More stores, and which of the SHARED folders each one lacks.
         They exist before the guard, since Windows lets no program with a guard
         make a link to a folder outside. A rule that names zig-cache there makes
         its own cache in that store. A rule whose tool writes into the cache of
         zig has a store of its own. Else a fault leaves wrong lists for all.
cache_copied
         zig compiles its own programs 1 time for each cache, and that takes
         minutes. So the store of the rules starts with a copy of the cache. A
         tool with a fault can change only the copy.
put_cache
         Copies a cache that a build can use now. The lists in `h` come first,
         since each one names files of the others. zig locks a list, and also
         what it read of a source in `z`, and Windows then refuses the copy.
         zig makes both again, so such a file stays out. Who looks for
         something in a cache reads the copy, since nobody locks that one.
warmed   zig compiles the program that runs a graph 1 time for each cache, and
         that takes 8 seconds. So each folder starts with that program, and with
         nothing of its own project. Windows gives a folder no new name while a
         program reads a file of it, so that is tried again. zig does not look
         at the place of the tools, only at the bytes and the name of the file.
         So all tools with the same graph.zig share 1 program.
World    The folder and the tools of 1 seed. A rule that changes the tools
         takes a copy of its own. `aimed` is the claim that the fault of the
         run breaks, or an empty text. A rule with independent parts can then
         run only the part of that claim.
RECORDS  Files with the times and the results of this PC. They can differ.
told_whole
         A claim shows only a part of a text. So each command of a seed goes
         whole into a file of the store. If the seed is red, or misses its
         fault, the end of the run names the file, and no later run takes it
         away. A noticed fault has 1 file for each seed, and the next run
         writes it again.
need_... Does the same as the function with the rest of the name, and gives
         nothing. It is for a rule that needs only the good end.
put      Makes or changes a folder of the seed. `folder` also gives its path.
checked  Runs a check. A rule that reads only its text would not see that it
         stopped, so it claims first that the check ended by itself. `ends` is
         the name of that claim.
shown    The text of a tool gets 4 spaces, so an error of a tool with a fault does
         not look like an error of the rule. A case refuses the second one, also
         in its false variant. For the same reason, a word such as `runtime
         error:` or `can't open file` gets a space after its first letter.
STOPPED  A rule with an error of its own proves nothing, so it ends with 2.
shared_out
         On Linux, the guard starts this program again with the same variables. So
         the processors are divided after it, and only 1 time.
WIDTH    So many seeds run at the same time. They share the processors, and use no
         more than MOST of them. Each one can link a program, and that takes 0.9 GB
         on Windows. So the memory of a rule is the same on each machine, and
         memory_limit can state a number.
emptied  A run that was stopped leaves its projects, so the next one removes them.
         A project goes as soon as its seed has its answer, since the seed makes
         the same one again. Only an error of the rule keeps it. So no run needs
         more than LEAST, and with less it does not start.
"""
import ast
import concurrent.futures
import contextlib
import dataclasses
import hashlib
import importlib
import os
import platform
import re
import shutil
import sys
import time
import traceback
from pathlib import Path

import tool_paths
from core.files import own_name
from core.folders import store_folder
from core.own_writes import cleared, own_word
from core.shares import share_of
from fetching.unpack import given_name, one_run
from projects.claims import ENDED, Broken, claim
from projects.draw import Draw
from projects.guard import guarded
from projects.own_errors import wrong_end
from projects.put_files import put_copy, put_folder, put_text
from projects.small_projects import draw_project, files_of, write
from projects.tools import FOR_ALL, SHARED, Tools, stopped, store_named
from testing.claims import REFUSED, UNSTARTED

WIDTH, MOST, LEAST = 4, 4, 5 << 30
RECORDS = ('times.json', 'times_broken.json', 'passed.json')
STOPPED, PARTED, PART, SINGLE = 'the rule itself stopped:\n', 'faults', 'part', 'claims'
GOOD = 'a good project gives no error'
SHARED_CLAIMS = GOOD, ENDED
WHOLE, WHOLE_RULE = [], '1/1'


def need_end(said, check, ends=ENDED):
    claim(said.by_itself(), '%s: %s ended with %d: %s' % (ends, check, said.status, said.text[-3000:]))


def ended(said, check, ends=ENDED):
    need_end(said, check, ends)
    return said


def need_zero(said, words):
    claim(said.status == 0, '%s: %s ended with %d: %s' % (GOOD, ' '.join(words), said.status, said.text[-3000:]))


class World:
    def __init__(self, folder, tools, warm, aimed='', part=WHOLE_RULE):
        self.place, self.tools, self.warm, self.spent = folder, tools, warm, {}
        self.aimed, self.part = aimed, part

    def put(self, name, project=None):
        path = self.place / name
        if not path.is_dir():
            put_folder(self.warm, path / 'build' / 'zig-cache')
        if project:
            write(path, files_of(project))

    def folder(self, name, project=None):
        self.put(name, project)
        return self.place / name

    def outputs(self, root):
        paths = [path for form in ('*-*/*', '*-*/scratch/*', '*.zip') for path in (root / 'build').glob(form)]
        return {path.relative_to(root).as_posix(): path.read_bytes() for path in paths
                if path.is_file() and not path.name.startswith(RECORDS)}

    def own_tools(self):
        self.tools = self.tools.copied(self.place / 'tools')
        self.warm = warmed(self.tools)
        return self.tools

    def run(self, root, *words, **how):
        start = time.monotonic()
        said = self.tools.end(self.tools.begin(root, *words, **how))
        self.spent[words[0]] = self.spent.get(words[0], 0) + time.monotonic() - start
        return said

    def good(self, root, *words, **how):
        said = self.run(root, *words, **how)
        need_zero(said, words)
        return said

    def need_good(self, root, *words, **how):
        need_zero(self.run(root, *words, **how), words)

    def checked(self, root, *words, ends=ENDED, **how):
        return ended(self.run(root, *words, **how), ' '.join(words), ends)


def warmed(tools):
    graph = tools.home / 'src' / 'code' / 'building' / 'graph.zig'
    warm = tools.store / 'warm' / hashlib.sha256(graph.read_bytes()).hexdigest()[:16]
    with one_run(warm):
        if not warm.is_dir():
            root = own_name(warm)
            root.mkdir(parents=True)
            write(root, files_of(draw_project(Draw(0, 'warm'), languages=('c',))))
            made = tools.run(root, 'build')
            if made.status:
                stopped('the first build of these tools fails: %s' % made.text)
            given_name(root / 'build' / 'zig-cache', warm)
            cleared(root)
    return warm


def told_whole(name, seed, store, texts, aim, noticed):
    words = [name.replace('/', '_'), 'seed%s' % seed]
    if noticed:
        fault = hashlib.sha256(aim.fault.encode()).hexdigest()[:16]
        path = store / 'noticed' / words[0] / ('%s_%s.txt' % (fault, words[1]))
    else:
        path = store / 'red' / ('%s.txt' % '_'.join([time.strftime('%Y%m%d_%H%M%S'), *words, own_word()]))
        WHOLE.append(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    put_text(path, '\n'.join(['the fault: %s' % (aim.fault or 'none'), 'its claim: %s' % (aim.breaks or 'none'),
                              *texts]))


@dataclasses.dataclass(frozen=True)
class Aim:
    breaks: str = ''
    fault: str = ''
    stop: str = ''


def aim_of(rule, fault):
    *change, claim_name = faults_here(rule)[fault]
    return change[:3], Aim(claim_name, fault, *change[3:])


def judged(rule, name, seed, case, tools, warm, aim, part):
    place = case / ('seed%s' % seed)
    cleared(place)
    world = World(place, tools.of_seed(), warm, aim.breaks, part)
    try:
        answer, names = rule.holds(Draw(seed, name), world), ()
        fault = ''
    except Broken as broken:
        answer = fault = '\n'.join(broken.args)
        names = {text.partition(': ')[0] for text in broken.args}
        if not names <= {*SHARED_CLAIMS, *rule.CLAIMS}:
            fault = '%sno claim has the name %s' % (STOPPED, sorted(names - {*SHARED_CLAIMS, *rule.CLAIMS}))
    except Exception:
        answer, fault, names = '', STOPPED + traceback.format_exc(), ()
    finally:
        world.tools.all_over()
    wrong = wrong_end([*world.tools.told, fault], aim.stop)
    if wrong:
        names, fault = (), fault if fault.startswith(STOPPED) else '%s\n%s' % (wrong, fault)
    if aim.fault or fault:
        told_whole(name, seed, tools.store, [*world.tools.told, fault or 'the seed holds'], aim,
                   aim.breaks in names and bool(aim.fault) and not fault.startswith(STOPPED))
    if not fault.startswith(STOPPED):
        cleared(place, sure=False)
    return seed, hashlib.sha256(answer.encode()).hexdigest()[:16], names, fault, world.spent


def faults_here(rule):
    return {**rule.FAULTS, **getattr(rule, 'FAULTS_OF', {}).get(platform.system(), {})}


def named(rule):
    text = Path(rule.__file__).read_text(encoding='utf-8')
    words = [one.value for one in ast.walk(ast.parse(text)) if isinstance(one, ast.Constant)]
    for name in rule.CLAIMS:
        if rule.CLAIMS.count(name) > 1 or sum(str(one).startswith(name + ': ') for one in words) > 1:
            stopped('2 claims have the name "%s"' % name)
    for fault, (*_, name) in faults_here(rule).items():
        if name not in (*SHARED_CLAIMS, *rule.CLAIMS):
            stopped('the fault "%s" names no claim: "%s"' % (fault, name))


def asked(name, rule, case, store, numbers, fault, place, part=WHOLE_RULE, aim=Aim()):
    start, own = time.monotonic(), Tools(store, tool_paths.HOME)
    if fault:
        change, aim = aim_of(rule, fault)
        tools = own.copied(place).changed(*change)
    else:
        tools = own.shared_copy()
    warm = warmed(tools)
    with concurrent.futures.ThreadPoolExecutor(WIDTH) as pool:
        rows = list(pool.map(lambda seed: judged(
            rule, name, seed, case, tools, warm, aim, part), numbers))
    ends = [broken for *_, broken, _ in rows]
    for seed, _, _, broken, spent in rows:
        print('seed %s: %s' % (seed, shown(broken)) if broken else 'seed %s holds: %s' % (
            seed, ' '.join('%s %.1f s' % one for one in spent.items())))
    print('inputs: ' + ' '.join(digest for _, digest, *_ in rows))
    print('%d seeds in %.1f s' % (len(rows), time.monotonic() - start), flush=True)
    changed = [] if fault else own.changed_in(tools.home)
    if changed:
        print('%s changed the tools of all rules: %s' % (name, ' '.join(changed)))
        cleared(tools.home)
    if changed or any(one.startswith(STOPPED) for one in ends):
        return 2
    missed = [seed for seed, _, names, *_ in rows if aim.breaks not in names]
    if fault and missed:
        print('not noticed, since the seeds %s do not break "%s": %s' % (' '.join(missed), aim.breaks, fault))
        return 0
    return int(any(ends))


def copied_or_left(source, place):
    try:
        put_copy(source, place)
    except OSError:
        Path(place).unlink(missing_ok=True)


def put_cache(real, cache):
    for name in ('h', 'b', 'o', 'z'):
        if (real / name).is_dir():
            put_folder(real / name, cache / name, copy_function=copied_or_left if name in 'hz' else put_copy)


def cache_copied(cache):
    if cache.is_dir():
        return
    fresh, real = own_name(cache), store_folder() / 'zig-cache'
    fresh.mkdir(parents=True)
    try:
        put_cache(real, fresh)
        with contextlib.suppress(OSError):
            os.rename(fresh, cache)
    finally:
        shutil.rmtree(fresh, ignore_errors=True)


def stores_of(rule, store):
    cache_copied(store / 'zig-cache')
    links = {one: store_folder() / one for one in SHARED}
    return {store: links} | {
        store_named(store, name): {
            one: folder for one, folder in ({'zig-cache': store / 'zig-cache'} | links).items() if one not in without}
        for name, without in getattr(rule, 'STORES', {}).items()}


def shown(broken):
    if broken.startswith(STOPPED):
        return broken
    told = re.sub('%s|%s' % (REFUSED, UNSTARTED.pattern), lambda found: found[0][:1] + ' ' + found[0][1:], broken)
    return told.replace('\n', '\n    ')


def each_fault(name, rule, case, store, numbers, part):
    ends, every = [], faults_here(rule)
    here = share_of(every, part)
    if not here:
        stopped('%s has no fault in the part %s' % (name, part))
    for at, fault in enumerate(here):
        print('the fault: %s' % fault)
        ends.append(asked(name, rule, case / str(at), store, numbers, fault, case / 'tools'))
        if ends[-1] != 2:
            cleared(case / str(at), sure=False)
    left = [fault for fault, end in zip(here, ends) if end != 1]
    for system, faults in getattr(rule, 'FAULTS_OF', {}).items():
        if system != platform.system():
            print('%d faults did not run, since they are for %s: %s' % (len(faults), system, ' / '.join(faults)))
    print(('%d of %d faults NOT NOTICED: %s' % (len(left), len(ends), ' / '.join(left)) if left else
           'each fault is noticed: %d' % len(ends)) + (
        '; this is the part %s of the %d faults of the rule' % (part, len(every)) if part != WHOLE_RULE else ''))
    return 2 if 2 in ends else min(ends)


def each_claim(name, rule, case, store, numbers):
    claims = list(dict.fromkeys(row[-1] for row in faults_here(rule).values()))
    ends = []
    for at, one in enumerate(claims):
        print('the claim: %s' % one)
        ends.append(asked(name, rule, case / str(at), store, numbers, '', case / 'tools', aim=Aim(one)))
    red = [one for one, end in zip(claims, ends) if end]
    print('%d of %d claims RED WITH NO FAULT: %s' % (len(red), len(ends), ' / '.join(red)) if red else
          'each claim of a fault holds with no fault: %d' % len(ends))
    return max(ends)


def emptied(case):
    case.mkdir(parents=True, exist_ok=True)
    for old in case.iterdir():
        cleared(old)
    free = shutil.disk_usage(case).free
    if free < LEAST:
        stopped('%s has %.1f GB free, and a rule needs %d' % (case.as_posix(), free / (1 << 30), LEAST >> 30))


def shared_out(seeds):
    whole = min(MOST, os.cpu_count() or 1)
    FOR_ALL.update(PYTHON_CPU_COUNT=str(whole))
    os.environ['PYTHON_CPU_COUNT'] = str(max(1, whole // max(1, min(WIDTH, seeds))))


def main():
    name, seeds, build, case, *fault = sys.argv[1:]
    rule = importlib.import_module(name.replace('/', '.'))
    named(rule)
    if fault[:1] == [PART]:
        part, fault = fault[1:], []
        if len(part) != 1 or not share_of(getattr(rule, 'IN_PARTS', ()), *part):
            stopped('%s has nothing in the part %s' % (name, ' '.join(part)))
    else:
        part = [WHOLE_RULE]
    if fault and fault[0] not in (*faults_here(rule), PARTED, SINGLE):
        print('no fault %s of %s' % (fault[0], name))
        return 2
    case, store = Path(case).resolve(), Path(build) / 'rule_store'
    numbers = Path(seeds).read_text(encoding='utf-8').split()
    emptied(case)
    guarded(case, stores_of(rule, store))
    shared_out(len(numbers))
    if fault == [SINGLE]:
        end = each_claim(name, rule, case, store, numbers)
    elif PARTED in fault:
        end = each_fault(name, rule, case, store, numbers, *(fault[1:] or [WHOLE_RULE]))
    else:
        end = asked(name, rule, case, store, numbers, *(fault or ['']), case / 'tools', *part)
    if end != 2:
        cleared(case / 'tools', sure=False)
    for path in WHOLE:
        print('the whole text of a red seed: %s' % path)
    return end


if __name__ == '__main__':
    sys.exit(main())
