# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""refused_options: a tool uses each option that it takes, and refuses each
other one. An option that it takes and never reads gives a wrong answer, and
nobody sees that. The value must mean something too.

The rule asks each tool in its own list for its options. So a new tool, and a
new option of an old one, come in with no change here.

SHARED   The options that a tool can share with another one, each with its value.
         A word in {} is from the drawn project.
NO_VALUE A value that means nothing: a target or a variable that the project does
         not have, an empty text, or a count below 1. Each tool that takes the
         option must stop, also if it would not need the value this time.
NEEDS    A command that stops at once with no such word.
ASKS     Gives each tool each of these options, in 1 process. The first read of
         the given value ends the tool, so no tool does its work. A tool that
         goes on with an option that it does not take ends there too. So does
         one that looks for the target and takes none.
TOLD     A command that also lacks a word can name that one in place of the
         option.
PINNED   A tool of others that only an option of fetch gets. A machine can lack
         it, and then a tool stops before it reads its options. So a path that
         does not exist stands for it on each machine.
FEW      A fault of each refusal shows with few options.
STARTED  The commands that the tools start: those of each gate.
KNOWN LIMIT
         A tool can read a value and then lose it. This rule does not see that.
         checks/handed_options compares the answers of some tools.
project  It has each language and a part, so each tool has something to read.
"""
import json
import tomllib

from core.settings import tools_table
from projects.claims import claim
from projects.small_projects import PACKAGE, draw_project, files_of
from projects.toml_text import toml_text

REFUSES = 'tools/refused.txt'
USED = 'a tool reads each option that it takes'
REFUSED = 'a tool refuses each option that it does not take'
WRONG = 'a tool refuses a value that means nothing'
ALONE = 'a tool that takes no target asks for none'
CRASH = 'a wrong word crashes no tool'
TOLD = 'a refusal names the tool, the option and what the tool takes, in 1 line'
STARTED = 'each command of a gate has only options that its tool takes'
FEW = 2
CLAIMS = USED, REFUSED, WRONG, ALONE, CRASH, TOLD, STARTED
FAULTS = {
    'a check takes a target and reads none': (
        'checks/c/style.py', 'arguments().root', "arguments('--target').root", USED),
    'a join takes a variable and reads none': (
        'building/build.py', "'--join': ('--part',", "'--join': ('--set', '--part',", USED),
    'an option that no row names is right': (
        'core/arguments.py', 'parser.parse_args(given)', 'parser.parse_known_args(given)[0]', REFUSED),
    'a target that the project does not have is lost': (
        'core/variables.py', "if args.target and args.target not in config['targets']:", 'if False:', WRONG),
    'a variable that no project has is lost': (
        'core/variables.py', "if not sign or name not in config.get('variables', {}):", 'if not sign:', WRONG),
    'a variable with no value gets an empty one': (
        'core/variables.py', "if not sign or name not in config.get('variables', {}):",
        "if name not in config.get('variables', {}):", WRONG),
    'an empty value is right': ('core/arguments.py', '    if not text:\n', '    if False:\n', WRONG),
    'a count can be below 1': ('core/arguments.py', 'int: count}', 'int: int}', WRONG),
    'a check of each target needs 1 of this machine': (
        'checks/c/clang_tidy.py', 'config_of(args.root), args.root, 1\n',
        'config_of(args.root), args.root, 1\n    ready(args)\n', ALONE),
    'a text with a main in it counts as a tool': (
        'core/tool_commands.py', 'def is_tool(path):\n', "def is_tool(path):\n    if '\\ndef main(' in path.read_text("
        "encoding='utf-8'):\n        return True\n", 'TypeError: ', CRASH),
    'a step of the build reads its words with no form': (
        'building/slang/shader_output.py', "    given = read_options([('validator', {}), ('output', {}), ('objects', "
        "{'nargs': '*'})])\n    validator, output, objects = given.validator, given.output, given.objects\n",
        '    validator, output, *objects = sys.argv[1:]\n', 'ValueError: ', CRASH),
    'a refusal does not say what the tool takes': (
        'core/arguments.py', "die(why + TELLS + ' '.join(name for name, _ in rows))", 'die(why)', TOLD),
    'a gate gives the checks an option that they do not take': (
        'toolchain.toml', '"check --commits {commits}"', '"check --commits {commits} --sanitize"', STARTED)}
SHARED = {'--target': '{target}', '--part': '{part}', '--debug': True, '--sanitize': True,
          '--out': '{root}/build/other', '--set': 'jobs=2', '--tag': 'v1.2.3', '--group': 'main'}
NO_VALUE = (
    ('--target', 'none-none'), ('--set', 'none_a=1'), ('--set', 'jobs'), *((one, '') for one in (
        '--target', '--set', '--part', '--out', '--tag', '--group')),
    ('--rounds', '-3'), *((one, '0') for one in ('--rounds', '--copies', '--workers', '--seeds')))
NEEDS = {'join': ['--part', '{part}']}
ASKS = '''import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
(given, needs), report = json.loads(sys.argv[2]), sys.argv[3]
from core import arguments as options
from core import variables
from core.folders import SOURCE
from core.locks import folders_left
from core.settings import pinned_folder
from core.tool_commands import COMMANDS, is_tool
from core.tool_runs import options_of, run_tool
from fetching import pins

asked, waits, real, real_read = [], [], options.arguments, options.read_options
real_target, real_pinned = variables.target_of, pins.pinned


class Used(BaseException):
    pass


class Passed(BaseException):
    pass


class Asks(BaseException):
    pass


class Given(argparse.Namespace):
    def __getattribute__(self, name):
        value = super().__getattribute__(name)
        if asked and name == asked[0] and value in asked[1]:
            raise Used(name)
        return value


def arguments(*names, **flags):
    held = asked[:]
    asked.clear()
    found = real(*names, **flags)
    asked[:] = held
    return found


def read_options(rows, given=None, *more, **how):
    rows = [*rows]
    found = real_read(rows, given, *more, **how)
    if waits and given != [] and waits[0] not in dict(rows):
        raise Passed
    return found


def target_of(config, args):
    if not args.target and takes and '--target' not in takes:
        raise Asks
    return real_target(config, args)


def pinned(config, name):
    pin = config['pins'][name]
    return pinned_folder(pin) / 'none' / name if 'option' in pin else real_pinned(config, name)


argparse.Namespace, options.arguments, options.read_options = Given, arguments, read_options
variables.target_of, pins.pinned = target_of, pinned
tools = {path.stem: [path.stem] for path in sorted(SOURCE.rglob('*.py')) if is_tool(path)}
rows, takes = [], []
for command, (tool, *first) in {**tools, **COMMANDS}.items():
    waits[:] = ['--none']
    try:
        takes = options_of(command)
    except Passed:
        rows.append([command, tool, '--none', [], 0, 'it goes on', '', True])
        continue
    for option, value, means in given:
        if not means and option not in takes:
            continue
        name, said = option[2:], io.StringIO()
        more = needs.get(command, []) if means else []
        forms = [value, [value], Path(str(value)), *([int(value)] if str(value).lstrip('-').isdecimal() else [])]
        asked[:], waits[:] = [name, forms], [option]
        try:
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                end = run_tool(tool, [*first, option, *([] if value is True else [value]),
                                      *(more if option not in more else [])])
        except Used:
            end = 'used'
        except Passed:
            end = 0
        except Asks:
            end = 'asks'
        asked.clear()
        waits.clear()
        folders_left()
        rows.append([command, tool, option, takes, end, said.getvalue(), value, means])
Path(report).write_text(json.dumps(rows), encoding='utf-8')
'''
SHOWN = '''import sys

sys.path.insert(0, sys.argv[1])
from checks.documents.document_links import wrong_commands

print(*(what for _, what in wrong_commands(sys.argv[2])), sep='\\n', end='')
'''


def project(draw):
    whole = draw_project(draw, least=5)
    texts, part = files_of(whole), whole.programs[0]
    path = '.toolchain/config/artifacts.toml'
    table = tomllib.loads(texts[path])
    for row in table['artifact']:
        row['part'] = part.name
    table['parts'] = {part.name: {'name': part.name + '_kit', 'folder': part.folder.rpartition('/')[2], 'uses': [],
                                  'third_party': [], 'package': tomllib.loads(texts[PACKAGE])['package']}}
    table['check'] = {'refuse': [REFUSES]}
    return whole.changed(more=((path, toml_text(table)), (PACKAGE, ''), (REFUSES, 'gets\n'))), part.name


def asked_rows(draw, world):
    drawn, part = project(draw)
    root, report = world.folder('project', drawn), world.place / 'rows.json'
    (root / 'build' / 'third_party').mkdir(parents=True, exist_ok=True)
    words = {'target': draw.pick(tools_table()['targets']), 'part': part, 'root': root.as_posix()}
    chosen = draw.order(SHARED)[:FEW if world.aimed in (REFUSED, CRASH, TOLD) else None]
    given = [(option, SHARED[option] if SHARED[option] is True else SHARED[option].format(**words), True)
             for option in chosen if world.aimed != WRONG]
    given += [(*one, False) for one in draw.order(NO_VALUE) if world.aimed in ('', WRONG)]
    needs = {command: [one.format(**words) for one in more] for command, more in NEEDS.items()}
    done = world.tools.stand(ASKS, world.tools.home / 'src' / 'code', json.dumps([given, needs]), report,
                             env=world.tools.env(root), cwd=root)
    claim(report.is_file(), '%s: %s' % (CRASH, done.stderr[-900:]))
    return json.loads(report.read_text(encoding='utf-8')), given


def wrong_answers(command, tool, option, takes, end, said, value, means):
    place = '%s %s %s: %s' % (command, option, value, said[-600:])
    if end == 'asks':
        return ['%s: %s' % (ALONE, place)]
    if not means:
        named = said.startswith(tool + '.py: ') and option[2:] in said and str(value) in said
        return [] if end not in ('used', 0) and named else ['%s: %s: %s' % (WRONG, end, place)]
    if option in takes:
        return [] if end == 'used' else ['%s: %s' % (USED, place)]
    if not end or end == 'used':
        return ['%s: %s' % (REFUSED, place)]
    told = said.startswith(tool + '.py: ') and said.count('\n') == 1 and (
        option in said or ' required: ' in said or ' expected ' in said) and said.split()[-len(takes):] == takes
    return ['%s: %s' % (TOLD, place)] if takes and not told else []


def wrong_gates(world):
    gates = tomllib.loads((world.tools.home / 'src' / 'code' / 'toolchain.toml').read_text(encoding='utf-8'))['gates']
    shown = ''.join('python project.py %s\n' % line for gate in gates.values() for line in gate['run'])
    done = world.tools.stand(SHOWN, world.tools.home / 'src' / 'code', shown, env=world.tools.env(world.place))
    return ['%s: %s' % (STARTED, line) for line in done.stdout.splitlines()]


def holds(draw, world):
    found, given = wrong_gates(world) if world.aimed in ('', STARTED) else [], []
    if world.aimed != STARTED:
        rows, given = asked_rows(draw, world)
        claim(sum(len(row[3]) > 1 for row in rows), '%s: no tool tells what it takes: %s' % (TOLD, rows[:3]))
        found += [fault for row in rows for fault in wrong_answers(*row)]
    claim(not found, *found)
    return repr(given)
