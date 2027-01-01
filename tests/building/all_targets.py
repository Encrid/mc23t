# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""all_targets: each of the 4 machines can build for each of the 4 targets.

The rule builds 1 project for each target. It has each kind of output, in each
language of the kind. Then it reads the head of each file: the form and the
processor must be those of the target, and the name too.

A run proves this only for the machine that it runs on, so it says which one
that is. CI runs it on each of the 4.

TARGETS  The endings, and what the head of a file says, as the systems define
         them. They come from no setting of the tools, which can be wrong.
shown    A run with a planted fault starts with a target that shows it, and ends
         there. In another order it would build for targets that say nothing.
FREE     A program of C# and a shader hold no code of a processor, so only the
         first bytes tell what they are.
kinds_of  Each kind that the settings of the tools have. A kind that the rule
         did not judge breaks the rule, so a new one cannot stay untested.
OWN      1 library states a target of its own. It stays for that target in each
         build.
packed_sources
         The source of each target has an archive of its own, and the text in it
         names the target. The archives are files, so nothing asks the network. The
         store of the rule has a folder of its own for them.
long_words
         More words than a command of Windows can have. The compiler of C# gets
         such a command, and so does zig, in a kind of the project. A build
         also has one if its store has a long path or if it has many sources.
copied_cache
         The folder o of the cache of zig has what zig compiled for each
         project, so the C runtimes. The rule gives 1 target a processor that
         no other run has, so the first cache has no runtime for it. The cache
         is a copy, so no other rule gets this runtime from here. zig locks a
         file of the folder h while it reads it, for each rule that runs now.
         Windows then refuses the copy. That file stays out, and fetch makes
         again what it names. The seeds
         share the store of this copy, so 1 of them waits. The fault of
         --debug changes the processor of this machine in place of it. It is on
         Linux only, since that runtime takes minutes for Windows.
without_grapher
         The cache of this machine has the program that runs a graph, so a fetch
         that makes none would stay hidden. The fault of that claim gets a copy
         without it: each list that names its source, and each folder that has
         it. Only that fault needs such a copy, since fetch makes the program
         again in 90 to 120 s.
new_objects
         The runtime of 1 build with --debug takes minutes on 1 processor. The
         first new file of it breaks the claim, so the rule stops the build
         there.
head_of  An archive has a head for each member. The first one with code counts.
"""
import dataclasses
import hashlib
import os
import platform
import time
import tomllib
import zipfile
from pathlib import Path

from core.own_writes import cleared
from fetching.unpack import one_run
from projects.claims import claim
from projects.languages import LANGUAGES
from projects.put_files import put_copy, put_folder, put_text
from projects.rule import copied_or_left, need_zero
from projects.small_projects import draw_project
from projects.toml_text import toml_text

HEAD, OWN = 'each output is for its target', 'an artifact with a target of its own is for that target'
NAMED = 'each %s has the name that its target needs'
FORM, JUDGED = 'each output for all targets has its form', 'the rule judges each kind of output'
FETCHED = 'fetch gets the source of the target that it names'
LONG = 'a command with more words than Windows takes builds its output'
MADE = 'after fetch --toolchain, no build for a target compiles a C runtime'
DEBUG = 'after fetch --toolchain, no build --debug for this machine compiles a C runtime'
GRAPHER = 'after fetch --toolchain, no build compiles the program of zig that runs a graph'
STORES = {'archives': ('archives',), 'own_cache': ('zig-cache',)}
CLAIMS = (FETCHED, HEAD, OWN, *(NAMED % one for one in ('program', 'library', 'archive')), FORM, JUDGED, LONG, MADE,
          DEBUG, GRAPHER)
WINDOWS = platform.system() == 'Windows'
FAULTS = {
    'fetch gets the sources of this machine': (
        'fetching/fetch.py', 'values = variables(config, args, target, zig)',
        'values = variables(config, args, home, zig)',
        FETCHED),
    'the triple of 1 target is that of another processor': (
        'toolchain.toml', 'triple = "aarch64-linux.5.10.0...6.19.0-gnu.2.31.0"\ncpu = "generic"',
        'triple = "x86_64-linux.5.10.0...6.19.0-gnu.2.31.0"\ncpu = "x86_64"', HEAD),
    'a program has the ending of the machine that builds': (
        'core/variables.py', "    values.update(config['targets'][target])\n",
        "    values.update(config['targets'][target])\n"
        "    values.update(exe=config['targets'][this_target(config['targets'])]['exe'])\n", NAMED % 'program'),
    'a tool knows 1 target by its name': (
        'core/variables.py', "    values.update(config['targets'][target])\n",
        "    values.update(config['targets'][target])\n"
        "    values.update({'library': '.so'} if target != 'x86_64-windows-gnu' else {})\n", NAMED % 'library'),
    'an artifact with a target of its own gets the flags of the build': (
        'building/step_inputs.py', "mine.update(config['targets'][artifact['target']], target=artifact['target'])",
        "mine.update(target=artifact['target'])", OWN),
    'fetch runs no graph': ('fetching/c_runtime.py', '        grapher_made(config, args, zig, place)\n', '', GRAPHER),
    'fetch leaves out the C runtime of 1 target': (
        'fetching/c_runtime.py', "for target in config['targets']:",
        "for target in [one for one in config['targets'] if one != 'aarch64-linux-gnu']:", MADE)}
FAULTS_OF = {'Windows': {
    'only zig reads its words from a file': (
        'building/build_steps.py', 'argv.index(compiler) if compiler in argv else None', 'None', LONG),
    'zig gets each word in its command': (
        'building/build_steps.py', "1 if argv[0] == values['zig'] else", '', LONG)}, 'Linux': {
    'fetch leaves out the C runtime of a build with --debug': (
        'fetching/c_runtime.py', "(False, True) if target == this_target(config['targets']) else (False,)",
        '(False,)', DEBUG)}}


@dataclasses.dataclass(frozen=True)
class Target:
    program: str
    library: str
    head: tuple


TARGETS = {'x86_64-windows-gnu': Target('.exe', '.dll', ('PE', 0x8664)),
           'aarch64-windows-gnu': Target('.exe', '.dll', ('PE', 0xAA64)),
           'x86_64-linux-gnu': Target('', '.so', ('ELF', 62)),
           'aarch64-linux-gnu': Target('', '.so', ('ELF', 183))}
ENDS = {row.source[0].rpartition('.')[2]: name for name, row in LANGUAGES.items()}
COFF = {row.head[1]: row.head for row in TARGETS.values() if row.head[0] == 'PE'}
FREE = {'csharp': ('.dll', b'MZ'), 'slang': ('.spv', b'\x03\x02\x23\x07')}
SHARP = '''public static class {name}
{{
	public const int Number = {number};
}}
'''
MOST, PAUSE, MAKER = 32767, 0.1, b'Maker.zig\0'
PROCESSORS = {'AMD64': 'x86_64', 'ARM64': 'aarch64'}
ARM = 'generic', ('cortex_a53', 'cortex_a72', 'cortex_a76', 'neoverse_n1', 'neoverse_v1')
AMD = 'x86_64', ('x86_64_v2', 'x86_64_v3', 'haswell', 'skylake', 'znver2')
PROCESSOR = 'cpu = "%s"\nexe = ""'
OWN_KIND = '''
[kinds.long]
output = "{name}.o"
steps = [{ run = ["{zig}", "cc", "-c", "-target", "{triple}", "{flags}", "{sources}", "-o", "{output}"] }]
'''
WORDS = 'The words of {name}, {number} times.\n'
SOURCED = '''[[source]]
name = "{one}"
url = "third_party/{one}-{target}.zip"
sha256 = "{{one}_digest}"
into = "{build}/third_party/{one}/{target}"
license = "{{one}}/license"
'''
SOURCE = '''int {name}_number(void);

int {name}_number(void)
{{
    return ({number});
}}
'''


def word_at(data, at, size=2):
    return int.from_bytes(data[at:at + size], 'little')


def members_of(data):
    at = 8
    while at < len(data):
        size = int(data[at + 48:at + 58])
        yield data[at + 60:at + 60 + size]
        at += 60 + size + size % 2


def head_of(data):
    if data.startswith(b'!<arch>\n'):
        return next(filter(None, map(object_head, members_of(data))), None)
    return object_head(data)


def object_head(data):
    if data.startswith(b'\x7fELF'):
        return 'ELF', word_at(data, 18)
    if data.startswith(b'MZ'):
        return 'PE', word_at(data, word_at(data, 60, 4) + 4)
    return COFF.get(word_at(data, 0))


def output_rows(draw):
    files, rows = {}, []
    for ending, text, kinds in (('c', SOURCE, ('library', 'archive')), ('cs', SHARP, ('library',)),
                                ('txt', WORDS, ('file',)), ('cpp', SOURCE, ('library', 'archive'))):
        name = draw.word()
        path = 'src/%s/%s.%s' % (name, name, ending)
        files[path] = text.format(name=name, number=draw.below(1000))
        rows += [{'name': '%s_%s' % (name, kind), 'kind': kind, 'sources': [path]} for kind in kinds]
        if ending == 'cs':
            rows[-1]['flags'] = long_words(draw, '-define:%s_%d')
    long = {'name': draw.word(), 'kind': 'long', 'sources': [path], 'flags': long_words(draw, '-D%s_%d')}
    rows.append({'name': draw.word(), 'kind': 'library', 'sources': [path], 'target': draw.pick(TARGETS)})
    files['.toolchain/config/outputs.toml'] = toml_text({'artifact': [*rows, long]}) + OWN_KIND
    return files, rows, long['name'] + '.o'


def long_words(draw, form):
    word = '_'.join(draw.word() for _ in range(9))
    return [form % (word, at) for at in range(1 + MOST // len(word))]


def packed_sources(draw, root):
    name, table = draw.word(), ''
    for target in TARGETS:
        archive = root / 'third_party' / ('%s-%s.zip' % (name, target))
        archive.parent.mkdir(exist_ok=True)
        with zipfile.ZipFile(archive, 'w') as packing:
            packing.writestr(zipfile.ZipInfo('license'), 'Each person can use this code.\n')
            packing.writestr(zipfile.ZipInfo('words.txt'), 'The words of %s.\n' % target)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        table += '[targets.%s]\n%s_digest = "%s"\n\n' % (target, name, digest)
    table += SOURCED.replace('{one}', name)
    put_text(root / '.toolchain' / 'config' / 'sources.toml', table)
    return lambda target: root / 'build' / 'third_party' / name / target / 'words.txt'


def wrong_fetched(world, root, place, target):
    world.need_good(root, 'fetch', '--target', target)
    path = place(target)
    held = path.read_text(encoding='utf-8') if path.is_file() else 'nothing'
    return [] if held == 'The words of %s.\n' % target else ['%s: for %s it is %s' % (FETCHED, target, held)]


def kinds_of(tools):
    kinds = tomllib.loads((tools.home / 'src' / 'code' / 'toolchain.toml').read_text(encoding='utf-8'))['kinds']
    return {kind if 'output' in table else '%s.%s' % (kind, form) for kind, table in kinds.items() for form in table}


def wrong_native(files, name, kind, target, right):
    row = TARGETS[target]
    path = name + {'program': row.program, 'library': row.library, 'archive': '.a'}[kind]
    if path not in files:
        return ['%s: no %s' % (OWN if right == OWN else NAMED % kind, path)]
    head = head_of(files[path])
    return [] if head == row.head else ['%s: %s is for %s' % (right, path, head)]


def wrong_free(files, path, first):
    return [] if files.get(path, b'').startswith(first) else ['%s: %s is not there or differs' % (FORM, path)]


def wrong_of(files, texts, rows, target):
    for row in rows:
        [source, *_], kind = row['sources'], row['kind']
        language = ENDS.get(source.rpartition('.')[2])
        if not language:
            yield kind, wrong_free(files, row['name'], texts[source].encode())
        elif language in FREE:
            ending, first = FREE[language]
            yield '%s.%s' % (kind, language), wrong_free(files, row['name'] + ending, first)
        else:
            own = row.get('target')
            wrong = wrong_native(files, row['name'], kind, own or target, OWN if own else HEAD)
            yield '%s.%s' % (kind, language), wrong


def without_grapher(folder, names):
    at = Path(folder)
    return [one for one in names if (at / one / 'maker.exe').is_file() or (at / one / 'maker').is_file()
            or at.name == 'h' and (at / one).is_file() and MAKER in (at / one).read_bytes()]


def copied_cache(real, cache, left_out):
    for name in ('h', 'b', 'o', 'z'):
        put_folder(real / name, cache / name, copy_function=copied_or_left if name == 'h' else put_copy,
                   ignore=left_out)


def linked_project(draw):
    name = draw.word()
    path = 'src/%s/%s.c' % (name, name)
    return draw_project(draw, least=2, languages=('c', 'cxx')).changed(more=(
        (path, SOURCE.format(name=name, number=draw.below(1000))),
        ('.toolchain/config/outputs.toml', toml_text(
            {'artifact': [{'name': name, 'kind': 'library', 'sources': [path]}]}))))


def new_objects(world, root, folder, words):
    before = {*os.listdir(folder)}
    running, new = world.tools.begin(root, 'build', *words), set()
    while not new and running.poll() is None:
        time.sleep(PAUSE)
        new = {*os.listdir(folder)} - before
    if new and running.poll() is None:
        world.tools.over(running)
    else:
        need_zero(world.tools.end(running), ('build', *words))
        new = {*os.listdir(folder)} - before
    return [(one, *os.listdir(folder / one)) for one in new]


def no_new_runtime(draw, world):
    root = world.folder('linked', linked_project(draw))
    old, others = AMD if world.aimed == DEBUG and platform.machine() == 'x86_64' else ARM
    changed = world.own_tools().changed('toolchain.toml', PROCESSOR % old, PROCESSOR % draw.pick(others))
    real, world.tools = changed.store / 'zig-cache', changed.with_store('own_cache')
    store = world.tools.store
    cleared(store / 'zig-cache')
    copied_cache(real, store / 'zig-cache', without_grapher if world.aimed == GRAPHER else None)
    world.need_good(world.folder('bare'), 'fetch', '--toolchain')
    for name, *words in [(GRAPHER,), *((MADE, '--target', one) for one in draw.order(TARGETS)), (DEBUG, '--debug')]:
        if world.aimed not in ('', name):
            continue
        new = new_objects(world, root, store / 'zig-cache' / 'o', words)
        claim(not new, '%s: build %s made %s' % (name, ' '.join(words), sorted(new)[:9]))


def shown(aimed, target, own):
    here = target.startswith(PROCESSORS.get(platform.machine(), platform.machine()))
    system = platform.system().lower() in target
    return {FETCHED: not (here and system), HEAD: target == 'aarch64-linux-gnu', NAMED % 'program': not system,
            NAMED % 'library': target == 'aarch64-windows-gnu', OWN: target != own}.get(aimed, True)


def judged_outputs(draw, world):
    texts, rows, long = output_rows(draw.inner('outputs'))
    world.tools = world.tools.with_store('archives')
    project = draw_project(draw, least=len(LANGUAGES)).changed(more=tuple(texts.items()))
    rows += [{'name': one.name, 'kind': 'program', 'sources': [LANGUAGES[one.language].source[0]]}
             for one in project.programs if LANGUAGES[one.language].built]
    root, answers, judged = world.folder('project', project), [], set()
    place = packed_sources(draw.inner('sources'), root)
    own = next(row['target'] for row in rows if 'target' in row)
    for target in sorted(draw.order(TARGETS), key=lambda one: not shown(world.aimed, one, own)):
        answers += wrong_fetched(world, root, place, target)
        claim(not answers, *answers)
        said = world.run(root, 'build', '--target', target)
        claim('characters of arguments' not in said.text, '%s: %s' % (LONG, said.text[:900]))
        claim(said.status == 0, 'a good project gives no error: build for %s: %s' % (target, said.text[-2000:]))
        out = 'build/%s/scratch/' % target
        files = {path.removeprefix(out): data for path, data in world.outputs(root).items() if path.startswith(out)}
        claim(long in files, '%s: no %s' % (LONG, long))
        for kind, wrong in wrong_of(files, texts, rows, target):
            judged.add(kind)
            answers += ['%s, in the build for %s' % (one, target) for one in wrong]
        claim(not world.aimed or not any(one.startswith(world.aimed) for one in answers), *answers)
    claim(not answers, *answers)
    missed = kinds_of(world.tools) - judged
    claim(not missed, JUDGED + ': not %s' % ' '.join(sorted(missed)))
    print('built %d kinds of output for %d targets on a machine with %s %s' % (
        len(judged), len(TARGETS), platform.system(), platform.machine()))
    return project.programs, rows


def holds(draw, world):
    tools = world.tools
    built = () if world.aimed in (MADE, DEBUG, GRAPHER) else judged_outputs(draw, world)
    world.tools = tools
    if world.aimed in ('', MADE, DEBUG, GRAPHER):
        with one_run(world.tools.with_store('own_cache').store / 'zig-cache'):
            no_new_runtime(draw.inner('runtimes'), world)
    return repr(built)
