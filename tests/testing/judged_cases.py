# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""judged_cases: a case does each step that it states, and it is green exactly
if its program ran to its end and each claim is true.

The rule draws what a program does, and so it knows what the program writes. It
then draws claims, some true and some false. A model of a few lines gives the
result, and `test` must give the same one for each case and each row.

SHAPES   A fault is noticed only in a case where nothing else is wrong. So each seed
         has 1 case of each shape, and a table with 1 row that ends the program.
counted  The run that counts the branches judges the cases too, and ends with the
         same red ones. It needs code of a build, so the project has a
         language with a compiler.
stay     A red case keeps its files, and also those of its last red run.
others   Cases of another system or target, and 1 that needs what the store of
         this rule lacks. They must not run, and the last lines name each one.
reading  This case runs here, and it reads a file of each target of this system.
         For a target of the other system it does not run, and the last lines
         are about this machine only. No other case changes the file that it
         reads. It has a stream of its own, so its name also has an end of its
         own. Else a drawn case can have the same name.
drawn_ones
         A fault breaks 1 claim, so its run has only the cases of that shape.
HOOK     Tells the programs what the tools do, as empty files in TOLD: a wait for
         a helper, a pause, a signal, and the end of the steps. A program then
         knows what never comes, and needs no clock. So each fault ends its run
         at once. A pause takes no time, since only its place counts. If the
         input goes in before somebody reads the answer, the run would stop
         for ever, so the hook says so and ends the program.
repeated A case that is right only 1 time in a folder. So 1 of its copies is right,
         and a run of rounds is red in its second round.
late     A case ignores the interrupt, and a fault sends another signal after 2
         seconds. The program listens from the time when the signal was sent,
         so it hears that signal at each speed of the machine.
held     Windows cannot put a file in the place of one that a program holds. The
         run must then stop and name the file. Linux can.
untaken  A step names a file that is not there, or a folder. The run must then stop
         and name the case and the file. A later step sends a signal, or the case ignores one, so
         on Windows the program has a console. In the second round the program
         ends by itself, and AT_END lets the tools stop it only after that. The
         run must then tell its status too.
inherited
         The tools ignore each signal, as below `nohup`. A case sends 1 of them
         to its program, and the program looks first if it ignores 1 of them too.
         Then it ends at once with the status DEAF. Else it holds the signal back
         before it is ready, and takes it then. So the signal is never too early.
         Only Linux has such signals.
absent   A case runs a program that is not there. With a signal that is ignored,
         something else starts it: a console, a shell or a small Python. The run
         must say the same in each way.
"""
import platform
import re
import sys
import tomllib

from projects.claims import claim
from projects.drawn_cases import (
    ACTS, COUNTED, PLACED, PORT, SPEAKER, STOPS, WORDS, Shape, bind, broken_by, drawn_case, drawn_table, hear,
    line_said, make, put, refuse, remove, several, spoil)
from projects.languages import LANGUAGES
from projects.put_files import put_text
from projects.small_projects import HERE, draw_project, files_of
from projects.speaker import OVER, SENT, TOLD
from projects.states import with_stand_ins
from projects.toml_text import toml_text

RIGHT, PORTS = '%s has its right result', 'each run of a case has a port of its own'
READ = 'a case that reads the files of each target runs for each one'
UNTAKEN = 'a run names the case and the file of a wrong step, and how its program had ended'
INHERITS = 'a program hears the signal of its case, also if the tools ignore it'
ABSENT = 'a run says which program of a case is not there'
OTHERS, HELD = 'the last lines name each case that does not run here', 'a run names the file that a program holds'
SLOWEST = 'a run names its 10 slowest cases in their order'
COUNTS, ROUNDS = 'a red case tells how many of its copies are bad', 'a run of rounds ends at its first red round'
THEIRS, NO_GROUP = 'a group with no case for this machine is told and not red', 'a group that no file has is red'
WINDOWS = sys.platform == 'win32'
FAULTS = {
    'a crash is not seen': ('testing/claims.py', 'elif crashed_unstated(claim, code, said):', 'elif False:',
                            RIGHT % 'a crash'),
    'a program that somebody ended is green': (
        'testing/claims.py', 'return code in KILLED or', 'return False and', RIGHT % 'a stop that no claim names'),
    'the claim of the status of such a program stops the tool': (
        'testing/claims.py', "holds(asked, code, '', {})", "holds(asked, [], code, '', {})",
        'TypeError: holds() takes 4', RIGHT % 'a stop that a claim names'),
    'a refusal that no claim names is green': (
        'testing/claims.py', "if match and not any(", "if False and not any(",
        RIGHT % 'a refusal that no claim names'),
    'a false order is green': (
        'core/stated_claims.py', 'return all(any(line == one.strip() for one in rest) for line in wanted)',
        'return set(wanted) <= {one.strip() for one in lines}', RIGHT % 'a false order'),
    'a step puts no file': ('testing/test_process.py', "swapped(spare, located(path, values), values['case'])", 'pass',
                            RIGHT % 'a step that puts a file'),
    'a row with no answer is green': ('testing/claims.py', "found = [(False, 'has no answer')] * len(rows)",
                                      "found = [(True, 'as written')] * len(rows)",
                                      RIGHT % 'a table that ends early'),
    'the next run removes the files of a red case': (
        'testing/test_files.py', 'put_whole(folder, kept)', 'cleared(folder)', 'a red case keeps its files'),
    'the first file of a step comes first': (
        'testing/test_process.py', 'for spare, path, _ in reversed(spares):',
        'for spare, path, _ in (one for at, one in enumerate(spares) if all(threading.Event().wait(0.01) or True\n'
        '            for _ in iter(lambda: not at or located(spares[0][1] + %r, values).is_file(), True))):' % COUNTED,
        RIGHT % 'a step that puts several files'),
    'a case can change the output of the build': (
        'testing/claims.py', 'if mine[WROTE]:', 'if False:', RIGHT % 'a case that writes into a built file'),
    'the output stays open': (
        'testing/test_process.py', "            running['proc'].stdout.close()\n", '            pass\n',
        RIGHT % 'a step that closes the output'),
    'a program keeps its text back': (
        'testing/test_process.py', "PYTHONUNBUFFERED='1'", "PYTHONUNBUFFERED=''",
        RIGHT % 'a case that flushes nothing'),
    'the input goes in before an answer is read': (
        'testing/test_process.py', '        feed.start()\n',
        '        fed(running, text, ending)\n        feed = threading.Thread()\n        feed.start()\n',
        RIGHT % 'a case with a long answer'),
    'the count of the bad copies is wrong': (
        'testing/test_runner.py', '% (len(bad), copies) if copies > 1', '% (copies, copies) if copies > 1', COUNTS),
    'a red round does not end the run': (
        'testing/test.py', '        differed(wrong, args.broken)\n        lone_told()\n',
        '        lone_told()\n    differed(wrong, args.broken)\n', ROUNDS),
    'a step makes no pause': (
        'testing/test_process.py', "time.sleep(step['pause'])", 'pass', RIGHT % 'a step that pauses'),
    'the command starts before its helper is ready': (
        'testing/case_runs.py', "waited(beside, expand(helper['wait'], mine))", 'True', RIGHT % 'a case with a helper'),
    'a script that never ran is green': (
        'testing/case_runs.py', "mine[UNHEARD]['script'] = scripted(", "mine[UNHEARD]['none'] = scripted(",
        RIGHT % 'a step that waits for nothing'),
    'a helper that is never ready is green': (
        'testing/case_runs.py', "mine[UNHEARD]['helper'] = None if", "mine[UNHEARD]['helper'] = None if True or",
        RIGHT % 'a helper that writes nothing'),
    'all runs of a case have 1 port': (
        'testing/case_runs.py', "mine['port'] = free_port()", "mine['port'] = 45123", PORTS),
    'a group of another system is red': (
        'testing/cases.py', 'known = here | {group for group, _ in LEFT_OUT}', 'known = here', THEIRS),
    'a group can have any name': ('testing/cases.py', '        if name not in known:', '        if False:', NO_GROUP),
    'the cases of another system run': (
        'testing/cases.py', "if 'systems' not in case or here & set(case['systems'])]", ']', OTHERS),
    'a step sends no signal': ('testing/test_process.py',
                               "process_signals.CALLS.send_signal(running['proc'], step['signal'])", 'pass',
                               RIGHT % 'a step that sends a signal'),
    'another signal comes late': (
        'testing/test_process.py', "process_signals.CALLS.send_signal(running['proc'], step['signal'])",
        "process_signals.CALLS.send_signal(running['proc'], threading.Event().wait(2) or 'termination')",
        RIGHT % 'a case that ignores the interrupt'),
    'nobody names a case that lacks something': ('testing/cases.py', 'told[group, 1] = ', 'lost = ', OTHERS),
    'the look for another target names its cases': (
        'testing/cases.py', 'told = {} if reads else LEFT_OUT', 'told = LEFT_OUT', OTHERS),
    'a case with reads needs a helper': (
        'testing/case_files.py', "for start in [one['run'][0] for one in (use, use.get('helper')) if one]:",
        "for start in [use['run'][0], use['helper']['run'][0]]:", "KeyError: 'helper'", READ),
    'the run that counts the branches hides the red cases': (
        'testing/test.py', 'reports += [left_told, lambda: differed(wrong, False)]', 'reports += [left_told]',
        'the run of the branches ends with the red cases'),
    'nobody tells that the program had ended before': (
        'testing/test_process.py', "over = running['proc'].poll() is not None", 'over = False', UNTAKEN),
    'nobody tells which case has a wrong script': (
        'testing/test_process.py', "'name': (use or {}).get('name')}", "'name': None}", UNTAKEN),
    'a program that is not there gets the text of the system alone': (
        'testing/process_signals.py', 'except FileNotFoundError:', 'except KeyError:', ABSENT)}
FAULTS_OF = {'Windows': {
    'a console gives the number of the error alone': (
        'testing/systems/windows.py', 'in NOT_THERE:', 'in ():', ABSENT),
    'a program in a console does not tell if it has ended': (
        'testing/systems/windows.py', '    def poll(self):\n', '    def unasked(self):\n',
        "AttributeError: 'Console' object has no attribute 'poll'", UNTAKEN),
    'a held file stops the tool with its own error': (
        'testing/test_process.py', 'except PermissionError:', 'except KeyError:', HELD)}, 'Linux': {
    'a shell tells that a program is not there': (
        'testing/systems/posix.py', '    if not shutil.which(place,', '    if False and (place,', ABSENT),
    'a program inherits the ignored signals of the tools': (
        'testing/systems/posix.py', '    if lost:\n', '    if False:\n', INHERITS),
    'a program inherits the ignored signals that its script does not send': (
        'testing/systems/posix.py', 'name) for name in SIGNALS.values())', 'SIGNALS[name]) for name in names)',
        INHERITS)}}
TABLES, COPIES = 5, 2
DEAF, IGNORES_ALL = 4, '''import signal
for one in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
    signal.signal(one, signal.SIG_IGN)
'''
LISTENS = '''import signal, sys
number = getattr(signal, sys.argv[1])
if signal.SIG_IGN in map(signal.getsignal, (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)):
    sys.exit(%d)
signal.pthread_sigmask(signal.SIG_BLOCK, [number])
print('ready', flush=True)
sys.exit(signal.sigwait([number]) != number)
''' % DEAF
ENDS_WITH, AT_END = 3, '''from testing import test_process
stop = test_process.script_stop


def at_end(running, text):
    while running['proc'].poll() is None:
        time.sleep(0.01)
    stop(running, text)


test_process.script_stop = at_end
'''
STORES = {'no_llvm': ('archives', 'llvm')}
ARTIFACTS = '.toolchain/config/artifacts.toml'
READABLE = 'read.txt'
PLACING = ''.join('\n[[artifact]]\nname = "%s"\nkind = "file"\nsources = ["%s"]\n' % (name, WORDS)
                  for name in (PLACED, READABLE))
SYSTEMS = [['windows', 'x86_64-windows-gnu', 'aarch64-windows-gnu'], ['posix', 'x86_64-linux-gnu', 'aarch64-linux-gnu']]


AIMED = {'a red case keeps its files': 'a red case with a file',
         'the run of the branches ends with the red cases': 'a red case with a file', PORTS: 'a case with a port',
         OTHERS: 'a crash'}


SHAPES = (Shape('a crash', crash=True),
          Shape('a stop that no claim names', statuses=STOPS, avoided=('status', 'status_not')),
          Shape('a stop that a claim names', statuses=STOPS, claimed='status'),
          Shape('a refusal that no claim names', refuse, named=False),
          Shape('a false order', claimed='order', wrong=True), Shape('a step that puts a file', put),
          Shape('a step that puts several files', several), Shape('a case with a port', bind),
          Shape('a case that writes into a built file', spoil),
          Shape('a step that removes a file', remove), Shape('a step that sends a signal', hear),
          Shape('a red case with a file', make, wrong=True))
ENDED = Shape('a table that ends early', ends=True)
STATED = HANGS, IGNORES, CUTS, PAUSES, MUTES, LONG, RAW, HELPS, WAITS, SILENT = (
    'a step that hangs up', 'a case that ignores the interrupt', 'a step that closes the output', 'a step that pauses',
    'a case that flushes nothing', 'a case with a long answer', 'an output that is no text', 'a case with a helper',
    'a step that waits for nothing', 'a helper that writes nothing')
CLAIMS = (*(RIGHT % name for name in STATED), *(RIGHT % shape.name for shape in (ENDED, *SHAPES)),
          RIGHT % 'a drawn table', RIGHT % 'a drawn case', 'a run with a red case ends with 1',
          'the run of the branches ends with the red cases', 'a red case keeps its files',
          PORTS, OTHERS, READ, HELD, UNTAKEN, INHERITS, ABSENT, SLOWEST, COUNTS, ROUNDS, THEIRS, NO_GROUP)


HOOK = '''import os
import runpy
import sys
import time
import types
from pathlib import Path

sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
from testing import case_runs, process_signals, test_process

TOLD = Path(%r)
TOLD.mkdir(parents=True, exist_ok=True)
sends, waited, ended, fed = process_signals.CALLS.send_signal, case_runs.waited, case_runs.ended, test_process.fed


def told(name):
    (TOLD / name).touch()


def tells_signal(proc, name):
    told('%%d%s' %% proc.pid)
    return sends(proc, name)


def tells_wait(running, text):
    told('waits')
    return waited(running, text)


def tells_end(running, *given):
    told('%%d%s' %% running['proc'].pid)
    return ended(running, *given)


def callers(frame):
    while frame:
        yield frame.f_code.co_name
        frame = frame.f_back


def tells_input(running, text, ending):
    if 'ended' in callers(sys._getframe()):
        print('the input goes in before somebody reads the answer', flush=True)
        running['proc'].kill()
    return fed(running, text, ending)


process_signals.CALLS.send_signal, case_runs.waited = tells_signal, tells_wait
case_runs.ended, test_process.fed = tells_end, tells_input
test_process.time = types.SimpleNamespace(time=time.time, sleep=lambda seconds: told('pause_%%d' %% seconds))
runpy.run_path(sys.argv[0], run_name='__main__')
''' % (TOLD, SENT, OVER)


def tested(world, root, *words):
    return world.run(root, 'test', '--group', 'drawn', *words, hook=('-c', HOOK))


def stated_cases(draw):
    ready, word = draw.word(), draw.word()
    one = {'wait': ready}
    yield HANGS, ['say=' + word, 'hear=' + ready, 'say=never'], {
        'status': 0, 'line': [word, ready, 'heard hang-up'], 'lacks': ['never']}, {
        'script': [{**one, 'signal': 'hang-up'}]}
    yield IGNORES, ['quiet=' + ready], {'line': ['heard nothing']}, {
        'script': [{**one, 'signal': 'interrupt'}], 'ignore': ['interrupt']}
    yield CUTS, ['cut=' + ready], {'status': 3}, {'script': [{**one, 'close': 'output'}, {'type': word}]}
    pause = 2 + draw.below(90)
    yield PAUSES, ['say=' + ready, 'read', 'there=%s/pause_%d' % (TOLD, pause)], {'line': ['there 1']}, {
        'script': [one, {'pause': pause}, {'type': word}]}
    yield MUTES, ['mute=' + ready, 'end=0'], {'line': [ready]}, {}
    yield LONG, ['long=300', 'say=' + word, 'read'], {'line': [word, 'read ' + word]}, {'stdin': word + '\n'}
    yield RAW, ['raw=61ff62'], {'line': ['a\ufffdb']}, {}
    waits = TOLD + '/waits'
    yield HELPS, ['show={case}/made.txt', 'make=%s=' % waits], {'line': ['shown ' + word]}, {'helper': {
        'run': ['{python}', '{root}/' + SPEAKER, 'meet=' + waits, 'make={case}/made.txt=' + word, 'say=' + ready,
                'read'],
        'wait': ready, 'stdin': word + '\n', 'claims': {'status': 0, 'line': ['read ' + word]}}}
    yield WAITS, ['say=' + word], {'status': 0, 'line': [word]}, {'script': [one, {'type': word}]}
    yield SILENT, ['say=' + word], {'status': 0, 'line': [word]}, {'helper': {
        'run': ['{python}', '{root}/' + SPEAKER, 'say=' + word], 'wait': ready}}


def stated_ones(draw):
    for shape, acts, claims, more in stated_cases(draw):
        name = draw.word()
        yield shape, {'name': name, 'run': ['{python}', '{root}/' + SPEAKER, *acts], 'claims': claims, **more,
                      'process': 'command', 'false': {
                          'run': ['{python}', '-c', 'print()'],
                          'breaks': broken_by(claims)}}, {name: shape not in (WAITS, SILENT)}


def here_or_else(draw, every):
    mine, theirs = SYSTEMS if WINDOWS else SYSTEMS[::-1]
    for _, case, _ in every:
        if draw.happens(4):
            case['systems'] = [mine[0], *draw.some(theirs, 1)]
    others = [drawn_case(draw, line_said)[0] for _ in range(2)]
    for case, systems in zip(others, (theirs[:1], theirs[1:])):
        case['systems'] = systems
    others.append(dict(drawn_case(draw, line_said)[0], needs=[draw.pick(('llvm', 'sanitize'))]))
    return others


def reading(draw):
    name = draw.word() + '_read'
    return {'name': name, 'run': ['{python}', '{root}/' + SPEAKER, 'show={out}/' + READABLE], 'reads': 'each target',
            'claims': {'line': ['shown the words']}, 'process': 'command', 'systems': (SYSTEMS if WINDOWS else SYSTEMS[
                ::-1])[0][:1], 'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}}


def read_by_each(case, said):
    wanted = {'%s%s: as written' % (case['name'], end) for end in (
        '', ', for %s' % (SYSTEMS if WINDOWS else SYSTEMS[::-1])[0][1 + (platform.machine() in ('AMD64', 'x86_64'))])}
    claim(wanted <= {*said.lines()}, '%s: not %s: %s' % (READ, sorted(wanted - {*said.lines()}), said.text[-2000:]))


def ports(root, count):
    found = [path.read_text(encoding='utf-8') for path in (root / 'build').rglob('*_' + PORT)]
    claim(len(set(found)) == len(found) == COPIES * count, '%s: %s' % (PORTS, sorted(found)))


def held(draw, world, root):
    ready, name = draw.word(), draw.word()
    path = '{case}/%s.txt' % name
    case = {'name': name, 'run': ['{python}', '{root}/' + SPEAKER, 'hold=' + path, 'say=' + ready, 'read'],
            'files': {path: 'old'}, 'script': [{'wait': ready, 'put': {path: WORDS}, 'type': ready}],
            'claims': {'line': ['read ' + ready]}, 'process': 'command',
            'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line read ' + ready}}
    put_text(root / 'tests/cases/held.toml', toml_text({'case': [case]}))
    said = world.run(root, 'test', '--group', 'held')
    words = '/%s.txt, and a program holds that file' % name if WINDOWS else name + ': as written'
    claim(words in said.text and (said.status != 0) == WINDOWS and 'Traceback' not in said.text,
          '%s: %d: %s' % (HELD, said.status, said.text[-2000:]))


def untaken(draw, world, root):
    for ends in (False, True):
        ready, lost = draw.word(), 'tests/%s.txt' % draw.word()
        text, step = draw.pick((
            ('removes %s/%s, and it does not exist' % (root.as_posix(), lost), {'remove': ['{root}/' + lost]}),
            ('removes %s/tests, and it is not a file' % root.as_posix(), {'remove': ['{root}/tests']}),
            ('puts %s/%s, and it does not exist' % (root.as_posix(), lost), {'put': {'{case}/new.txt': lost}}),
            ('puts %s/tests, and it is not a file' % root.as_posix(), {'put': {'{case}/new.txt': 'tests'}})))
        name = draw.pick(('interrupt', 'termination', 'hang-up', ''))
        case = {'name': ready, 'run': ['{python}', '{root}/' + SPEAKER, 'say=' + ready, *(
            ['end=%d' % ENDS_WITH] if ends else ['read'])], 'claims': {'line': [ready]}, 'process': 'command',
                'script': [{'wait': ready, **step}] + [{'signal': name}] * bool(name),
                **({} if name else {'ignore': ['interrupt']}),
                'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}}
        put_text(root / 'tests' / 'cases' / 'untaken.toml', toml_text({'case': [case]}))
        said = world.run(root, 'test', '--group', 'untaken', hook=with_stand_ins(AT_END if ends else ''))
        wanted = 'the case %s: the script %s%s' % (
            ready, text, ', and its program had ended with %d ' % ENDS_WITH if ends else '\n')
        claim(said.status == 1 and wanted in said.text and 'Traceback' not in said.text, '%s: not %r: %d: %s' % (
            UNTAKEN, wanted, said.status, said.text[-2000:]))


def inherited(draw, world, root):
    cases = [{'name': name.replace('-', '_') + '_' + draw.word(), 'run': ['{python}', 'tests/listens.py', number],
              'script': [{'wait': 'ready', 'signal': name}], 'claims': {'status': 0}, 'process': 'status',
              'false': {'run': ['{python}', '-c', 'raise SystemExit(5)'], 'breaks': 'status'}}
             for name, number in draw.order((
                 ('interrupt', 'SIGINT'), ('termination', 'SIGTERM'), ('hang-up', 'SIGHUP')))]
    put_text(root / 'tests' / 'listens.py', LISTENS)
    put_text(root / 'tests' / 'cases' / 'inherited.toml', toml_text({'case': cases}))
    said = world.run(root, 'test', '--group', 'inherited', hook=with_stand_ins(IGNORES_ALL))
    lost = [case['name'] for case in cases if case['name'] + ': as written' not in said.lines()]
    claim(said.status == 0 and not lost, '%s: not %s: %d: %s' % (INHERITS, lost, said.status, said.text[-2000:]))


def absent(draw, world, root):
    for ignores, hook in ((False, ''), (True, ''), *([] if WINDOWS else [(False, IGNORES_ALL)])):
        lost = draw.pick(('', 'tests/')) + draw.word() + '_lost'
        case = {'name': draw.word(), 'run': [lost, 'word'], 'claims': {'status': 0}, 'process': 'status',
                **({'ignore': ['interrupt']} if ignores else {}),
                'false': {'run': ['{python}', '-c', 'raise SystemExit(5)'], 'breaks': 'status'}}
        put_text(root / 'tests' / 'cases' / 'absent.toml', toml_text({'case': [case]}))
        said = world.run(root, 'test', '--group', 'absent', hook=with_stand_ins(hook))
        claim(said.status == 1 and 'a case runs %s, and that program is not there' % lost in said.text
              and 'Traceback' not in said.text, '%s: %s: %d: %s' % (ABSENT, lost, said.status, said.text[-2000:]))


def repeated(draw, world, root):
    count, name = 2 + draw.below(4), draw.word()
    for group, claimed, words, wanted in (
            ('copied', COUNTS, ('--copies', count), 'in %d of %d copies' % (count - 1, count)),
            ('rounds', ROUNDS, ('--copies', 1, '--rounds', count + 1), 'round 2 of %d' % (count + 1))):
        if world.aimed not in ('', claimed):
            continue
        case = {'name': name, 'run': ['{python}', '{root}/' + SPEAKER, 'first={root}/%s.txt' % group],
                'claims': {'line': ['first']}, 'process': 'command',
                'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line first'}}
        put_text(root / 'tests' / 'cases' / (group + '.toml'), toml_text({'case': [case]}))
        said = world.run(root, 'test', '--group', group, *map(str, words))
        claim(said.status != 0 and wanted in said.text and 'round 3 of' not in said.text, '%s: not %s: %d: %s' % (
            claimed, wanted, said.status, said.text[-2000:]))


def elsewhere(draw, world, root):
    theirs, name = (SYSTEMS if WINDOWS else SYSTEMS[::-1])[1], draw.word()
    case = {'name': name, 'run': ['{python}', '-c', "print('here')"], 'claims': {'line': ['here']},
            'process': 'command',
            'systems': theirs[:1], 'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}}
    put_text(root / 'tests' / 'cases' / 'theirs.toml', toml_text({'case': [case]}))
    for words in ((), ('--break',), ('--leaks', '--branches')) if world.aimed != NO_GROUP else ():
        said = world.run(root, 'test', '--group', 'theirs', *words)
        claim(said.status == 0 and 'did not run: theirs: ' in said.text and name in said.text, '%s: %s: %d: %s' % (
            THEIRS, words, said.status, said.text[-2000:]))
    said = world.run(root, 'test', '--group', 'theirs', '--group', name)
    claim(said.status == 1 and 'no case group ' + name in said.text, '%s: %d: %s' % (
        NO_GROUP, said.status, said.text[-2000:]))


def drawn_ones(draw, aimed):
    every = [(ENDED.name, *drawn_table(draw, ENDED))] + [('a drawn table', *drawn_table(draw)) for _ in range(TABLES)]
    every += [(shape.name, *drawn_case(draw, shape.act, shape)) for shape in SHAPES]
    every += [('a drawn case', *drawn_case(draw, act)) for act in ACTS]
    every += stated_ones(draw)
    shape = AIMED.get(aimed, aimed.removesuffix(RIGHT % ''))
    return [one for one in every if one[0] == shape] or every


def named_ones(others, said):
    names = {case['name'] for case in others}
    tail = said.text.rpartition(' slowest cases:\n')[2]
    told = {name.partition(' (')[0] for line in tail.split('\n') if line.startswith('did not run: ')
            for name in line.rpartition(': ')[2].split(', ')}
    claim(told == names and not names & {line.partition(': ')[0] for line in said.lines()},
          '%s: not %s, and it names %s: %s' % (OTHERS, sorted(names), sorted(told), said.text[-2000:]))
    for block in said.text.split(' slowest cases:\n')[1:]:
        lines = block.partition('the run of the cases took')[0].split('\n')
        took = [float(line.split()[0]) for line in lines if re.match(r'  \d', line)]
        claim(took == sorted(took, reverse=True) and 0 < len(took) <= 10, '%s: %s' % (SLOWEST, took))


def judged(root, said, wanted, shapes):
    results = {name: how for name, _, how in (line.partition(': ') for line in said.lines()) if name in wanted}
    wrong = ['%s: %s must be %s: %s' % (
        RIGHT % shapes[name], name, 'green' if green else 'red', results.get(name, 'no line'))
             for name, green in wanted.items() if name not in results or (results[name] == 'as written') != green]
    claim(not wrong, *wrong[:-1], *('%s\n%s\n%s' % (one, said.text[-6000:], root) for one in wrong[-1:]))
    claim(said.status == (not all(wanted.values())), 'a run with a red case ends with 1: %d: %s' % (
        said.status, said.text[-3000:]))


def holds(draw, world):
    world.tools = world.tools.with_store('no_llvm')
    built = [name for name, one in LANGUAGES.items() if one.built]
    project, wanted, text = draw_project(draw.inner('project'), languages=draw.some(built, 1)[:1]), {}, ''
    every = drawn_ones(draw, world.aimed)
    shapes, others = {name: shape for shape, _, results in every for name in results}, here_or_else(draw, every)
    for _, case, results in every:
        wanted.update(results)
        text += toml_text({'case': [case]}) + '\n'
    text += toml_text({'case': others}) + '\n'
    whole = reading(draw.inner('reading'))
    if world.aimed in ('', OTHERS, READ):
        text += toml_text({'case': [whole]})
    speaker = (HERE / 'tests' / 'projects' / 'speaker.py').read_text(encoding='utf-8')
    root = world.folder('project', project.changed(more=(
        ('tests/cases/drawn.toml', text), (SPEAKER, speaker), (WORDS, 'the words'),
        (ARTIFACTS, files_of(project)[ARTIFACTS] + PLACING))))
    keeps, branches = list(AIMED)[:2]
    if world.aimed not in (HELD, UNTAKEN, INHERITS, ABSENT, COUNTS, ROUNDS, THEIRS, NO_GROUP, branches):
        said = tested(world, root)
        if world.aimed in ('', OTHERS, READ):
            read_by_each(whole, said)
        if world.aimed in ('', PORTS):
            ports(root, sum('bind={port}' in case.get('run', ()) for _, case, _ in every))
        judged(root, said, wanted, shapes)
        named_ones(others, said)
    if world.aimed in ('', keeps):
        stay(root, wanted, tested(world, root), text)
    if world.aimed in ('', branches):
        counted(wanted, tested(world, root, '--branches', '--unmeasured'))
    if world.aimed in ('', COUNTS, ROUNDS):
        repeated(draw, world, root)
    if world.aimed in ('', THEIRS, NO_GROUP):
        elsewhere(draw.inner('theirs'), world, root)
    for name, judge in {HELD: held, UNTAKEN: untaken, ABSENT: absent,
                        **({} if WINDOWS else {INHERITS: inherited})}.items():
        if world.aimed in ('', name):
            judge(draw.inner(name), world, root)
    return repr(sorted(wanted.items()))


def counted(wanted, said):
    named = {name for name in re.findall(r'\w+', said.text.rpartition('not as written: ')[2]) if name in wanted}
    red = {name for name, green in wanted.items() if not green}
    claim(named == red and (said.status or not red), 'the run of the branches ends with the red cases: not %s: %s'
          % (sorted(red ^ named), said.text[-3000:]))


def stay(root, wanted, said, text):
    for case in tomllib.loads(text)['case']:
        for act in [] if wanted.get(case['name'], True) else case['run']:
            name = act.partition('=')[2].partition('=')[0].rpartition('/')[2]
            claim(not act.startswith('make=') or len(list((root / 'build').rglob(name))) == 2 * COPIES,
                  'a red case keeps its files: not %s: %s' % (case['name'], said.text[-2000:]))
