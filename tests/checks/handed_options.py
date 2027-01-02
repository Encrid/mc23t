# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""handed_options: check gives the target and each --set to its checks. So it
finds what each check alone finds with these options, and what the machine of
that target finds with none.

CODE     A function with 1 fault for each target, and 1 for a variable that only
         --set states. The compiler sees 1 fault of a target at a time. Which
         line that is, the target alone says, and no machine.
WITHOUT  A run with no --target is the one of this machine. Each machine of CI
         runs this rule, so each of them shows its own line.
TWICE    A variable can come more than 1 time, and the last value counts.
EACH     check has 4 processes. So with more checks than that, a process runs a
         second one, and that one must get the options too.
LATE     Some tools read a variable only in a program that they start, or for a
         build of their own. `-w` hides a fault, so a flag with that value is a
         fault. NO_COUNT is a value that stops each tool that reads it.
WAITS    2 checks that run at the same time wait for each other.
SHOWS    document_links asks fetch for its options, and uses no target itself.
OWN      A check of the project writes the words that it gets.
STOPS    The project has no target of this machine. Only an own check needs one.
"""
import json
import re
import tomllib

from building.drawn_package import this_target
from checks.shared_processes import STATE
from core.settings import tools_table
from projects.claims import claim, need_refusal
from projects.small_projects import PACKAGE, draw_project, files_of
from projects.toml_text import toml_text

FOUND = 'check finds the fault that only 1 target or 1 variable shows'
WITHOUT = 'check with no target finds what this machine finds'
EACH = 'check says what each check alone says'
LATE = 'a tool gives each --set to the builds that it makes or reads'
CASES = 'check reads the case files with its options'
OWN = 'a check of the project gets the root, the target and each --set'
STOPS = 'check looks for the target of its own checks before the first check, and only for them'
NONE = 'check refuses an option that none of its checks takes'
CLAIMS = FOUND, WITHOUT, EACH, LATE, CASES, OWN, STOPS, NONE
CHECK, BUILDS = 'checks/check.py', 'building/compile_commands.py'
FAULTS = {
    'the checks get only the root': (CHECK, "str(self.args.root), *HANDED],", "str(self.args.root)],", FOUND),
    'check loses each --set': ('core/arguments.py', " + ['--set=' + one for one in args.set]\n", '\n', FOUND),
    'a check with no target reads that of another machine': (
        'core/variables.py', 'args.target or this_target(', "args.target or min(set(config['targets']) - {this_target("
        "config['targets'])}) or this_target(", WITHOUT),
    'only the first check of a process gets the options': (
        'checks/check_server.py', '        folders_left()\n',
        '        folders_left()\n        hand_on(type(args)(target=None, set=[]))\n', EACH),
    'a variable that comes 2 times loses its last value': (
        'core/arguments.py', 'for word in HANDED if', 'for word in dict.fromkeys(HANDED) if', EACH),
    'the commands of a build have no --set': (
        BUILDS, "'sanitize': sanitize})", "'sanitize': sanitize, 'set': []})", LATE),
    'the build of a part has no --set': (
        'checks/project/standalone_parts.py', " + ['--set=' + one for one in args.set]", '', LATE),
    'the case files get no option': (
        'testing/case_files.py', 'arguments(*OF_BUILD)', 'arguments()', CASES),
    'a check of the project gets no target': (
        CHECK, ", '--target', target_of(config_of(args.root), args)", '', OWN),
    'a check of the project gets no --set': (CHECK, 'for one in args.set for', 'for one in () for', OWN),
    'check needs a target of this machine for no own check': (
        CHECK, "    if not any(tool.endswith('.py') for tool in tools):\n", '    if False:\n', STOPS),
    'an option that no check takes is lost': (CHECK, '    if unread:\n', '    if False:\n', NONE),
    'an option that a page shows counts as taken': (
        'core/arguments.py', '    read = read_options(rows, [*handed,',
        "    TAKEN.update(word.partition('=')[0] for word in handed)\n    read = read_options(rows, [*handed,", NONE),
    'a range of commits with no check for it is lost': (
        CHECK, 'if args.commits and MESSAGES not in named:', 'if False:', NONE)}
SYSTEMS = {'windows': '_WIN32', 'linux': '__linux__'}
HEAD = '''/*
** SPDX-FileCopyrightText: 2026 A Holder
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

#include <stdint.h>

int32_t {name}(int32_t value, int32_t count);

int32_t {name}(int32_t value, int32_t count)
{{
'''
BRANCH = '#if {test}\n    value = value | count; /* {mark} */\n#endif\n'
NO_COUNT = 'jobs=none'
SAYS, WAITS = re.compile(r':(\d+): V6 '), re.compile(r'^.*: waits for .*\n', re.M)
PAGE, SHOWS = 'docs/page.md', '# The page\n\nRun `python project.py fetch --target <target>`.\n'
PRINTS = '# SPDX-FileCopyrightText: 2026 A Holder\n#\n# SPDX-License-Identifier: AGPL-3.0-only\n"""{name} writes its ' \
    'words.\n"""\nimport sys\n\nprint("the words:", *sys.argv[1:])\n'


def test_of(target):
    machine, system, _ = target.split('-')
    return 'defined(%s) && defined(__%s__)' % (SYSTEMS[system], machine)


def drawn(draw):
    whole, name = draw_project(draw, languages=('c',)), draw.word()
    part, on = whole.programs[0], name.upper() + '_ON'
    tests = {**{target: test_of(target) for target in tools_table()['targets']}, on: 'defined(%s)' % on}
    text = HEAD.format(name=name) + ''.join(
        BRANCH.format(test=test, mark=mark) for mark, test in draw.order(tests.items())) + '    return (value);\n}\n'
    lines = {mark: text[:text.index('/* %s */' % mark)].count('\n') + 1 for mark in tests}
    path, own = '%s/%s.c' % (part.folder, name), 'tools/%s_own.py' % name
    row = {'name': name, 'kind': 'archive', 'sources': [path], 'defines': ['{%s_word}' % name],
           'flags': ['{%s_flag}' % name]}
    table = {'artifact': [row], 'variables': {name + '_word': 'PLAIN', name + '_flag': '-DNONE'},
             'check': {'more': [own]}}
    return whole.changed(more=((path, text), (PAGE, SHOWS), (own, PRINTS.format(name=name + '_own')),
                               ('.toolchain/config/%s.toml' % name, toml_text(table)))), name, on, lines, own


def lines_of(said):
    return {int(line) for line in SAYS.findall(said.text)}


def found(world, root, lines, runs):
    for what, words, marks in runs:
        for command in (('check', '--only', 'signed_bits'), ('signed_bits',)):
            said, wanted = world.run(root, *command, *words), {lines[mark] for mark in marks}
            claim(said.status == 1 and lines_of(said) == wanted, '%s: %s %s finds the lines %s and not %s: %s' % (
                what, command[0], words, sorted(lines_of(said)), sorted(wanted), said.text[-900:]))


def each(world, root, words):
    names = ('tree_rules', 'data_rows', 'data_loops', 'data_memory', 'dropped_results', 'signed_bits', 'compiler_names',
             'outside_libraries')
    whole = world.run(root, 'check', *(word for name in names for word in ('--only', name)), *words).text
    parts = re.split(r'(?m)^(%s)\n' % '|'.join(names), STATE.sub('', WAITS.sub('', whole)))
    told = dict(zip(parts[1::2], parts[2::2]))
    for name in names:
        alone = STATE.sub('', WAITS.sub('', world.run(root, name, *words).text))
        claim(told.get(name, '').split('check.py: ')[0] == alone, '%s: %s: %s\n--- and alone: %s' % (
            EACH, name, told.get(name), alone))


def late(world, root, name):
    flag = '%s_flag=-w' % name
    said = world.run(root, 'compiler_flags', '--set', flag)
    claim(said.status == 1 and '-w can hide a fault' in said.text, '%s: compiler_flags: %s' % (LATE, said.text[-900:]))


def parted(world, project, part, name):
    path, texts = '.toolchain/config/artifacts.toml', files_of(project)
    text = texts[path].replace('[[artifact]]\n', '[[artifact]]\npart = "%s"\n' % part.name)
    table = {'parts': {part.name: {'name': part.name + '_kit', 'folder': part.folder.rpartition('/')[2], 'uses': [],
                                   'third_party': [], 'package': tomllib.loads(texts[PACKAGE])['package']}}}
    root = world.folder('parted', project.changed(more=((path, text + '\n' + toml_text(table)), (PACKAGE, ''))))
    (root / 'build' / 'third_party').mkdir(parents=True, exist_ok=True)
    said = world.run(root, 'standalone_parts', '--set', NO_COUNT)
    claim(said.status == 1 and '[variables] jobs is none' in said.text, '%s: standalone_parts: %s' % (
        LATE, said.text[-900:]))


def own_words(world, root, own, target, setting):
    for words, wanted in (((), this_target()), (('--target', target, *setting), target)):
        said = world.run(root, 'check', '--only', own, *words)
        right = 'the words: --root %s --target %s%s' % (root, wanted, ''.join(' ' + one for one in words[2:]))
        claim(not said.status and right in said.lines(), '%s: not %s: %s' % (OWN, right, said.text[-900:]))


def stopped(world, project, own):
    path, here = '.toolchain/project.toml', '"%s"' % this_target()
    text = re.sub(r'(?m)^targets = .*$', 'targets = %s' % json.dumps(
        [one for one in tools_table()['targets'] if one != this_target()]), files_of(project)[path])
    claim(here not in text, 'the project still has the target %s: %s' % (here, text))
    root = world.folder('elsewhere', project.changed(more=(*project.more, (path, text))))
    said = world.run(root, 'check', '--only', 'document_links')
    claim(not said.status, '%s: %s' % (STOPS, said.text[-900:]))
    said = world.run(root, 'check', '--only', 'document_links', '--only', own)
    claim(said.status == 1 and 'no target runs on' in said.text and 'document_links' not in said.lines(), '%s: %s' % (
        STOPS, said.text[-900:]))


def holds(draw, world):
    project, name, on, lines, own = drawn(draw)
    root = world.folder('project', project)
    here, setting = this_target(), ('--set', '%s_word=%s' % (name, on))
    target = draw.pick([one for one in lines if one not in (here, on)])
    if world.aimed in ('', FOUND, WITHOUT):
        found(world, root, lines, [(WITHOUT, (), (here,)), (WITHOUT, ('--target', here), (here,))] * (
            world.aimed != FOUND) + [(FOUND, ('--target', target), (target,)), (FOUND, setting, (here, on)), (
                FOUND, ('--target', target, *setting), (target, on))] * (world.aimed != WITHOUT))
    if world.aimed in ('', EACH):
        each(world, root, ('--target', target, *setting, '--set', name + '_word=PLAIN', *setting))
    if world.aimed in ('', LATE):
        late(world, root, name)
        parted(world, project, project.programs[0], name)
    if world.aimed in ('', CASES):
        said = world.run(root, 'check', '--set', NO_COUNT).text
        claim('[variables] jobs is none' in said.partition('\ncase_files.py\n')[2], '%s: %s' % (CASES, said[-900:]))
    if world.aimed in ('', OWN):
        own_words(world, root, own, target, setting)
    if world.aimed in ('', STOPS):
        stopped(world, project, own)
    if world.aimed in ('', NONE):
        need_refusal(world.run(root, 'check', '--only', 'style', '--only', 'document_links', '--target', target), NONE,
                     '--target=' + target)
        need_refusal(world.run(root, 'check', '--only', 'style', '--commits', 'a..b'), NONE, '--commits')
    return repr([name, target, lines])
