# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""changed_tools: a planted fault runs, also right after another one in the same
file, and it counts only for its own reason.

Python takes the compiled file of a source with the same size and the same
second. So the fault before could run again, and the rule of the second fault
would prove nothing. Here 2 texts of the same size go into 1 tool, 1 after the
other. Each one must be in what the tool says.

All rules share 1 copy of the tools with no change. A tool or a rule can write
there too, and all later rules would then run on changed tools.

A fault can also make a tool stop by accident, and then each claim is red. So
rule.py judges a drawn rule whose tool stops in each way of STOPS, or says what a
compiler says of a file.

SHARE    Makes the shared copy, or names what changed there.
WAYS     A change of 1 file, a new file and a lost file.
CHANGE   The change of a rule: Tools.put_change, from the files of the copy. What
         the copy does not have comes from the tests themselves. It ends with 2
         if it refuses the change. A file with the time of now gets the second
         SECOND, as if the clock stands still between 2 changes. So the 2 texts
         of `changes` always have the same second, also on a slow machine.
STANDS   Runs each stand of CRASHES, and tells if Tools.stand takes its end. Only
         the first one is good. The last one stops in a file of a tool, so the
         judgement of the fault takes it.
JUDGE    The judgement of rule.py on 1 seed. The drawn rule runs 1 tool and breaks
         its claim with the last `shows` letters of the output. A claim here
         shows such a text in 1 line, or its error would count for this rule.
STOPS    The text that replaces the start of a message, and the error that comes.
RAISES   The same for an error with any name. Each seed has 1 of Python whose name
         does not say that it is an error, 1 more of Python, and 1 of a tool.
PLACES   A list of the places where a program waits, and then a line of a tool.
SAYS     A tool that stops with no error says the line of a compiler.
ENDS     What .NET says at the end of a program of C#.
"""
import builtins
import json
import re
from pathlib import Path

from projects.claims import claim
from projects.put_files import put_text
from projects.small_projects import HERE
from projects.tools import Tools

ACTS = 'each change of a tool runs'
NAMED, WHOLE = 'a change of the shared copy is named', 'no rule gets a shared copy that changed'
ACCIDENT, STATED = 'a tool that stops by accident proves no fault', 'the error that a fault states must come'
HIDDEN, THEIRS = 'an error that the claim does not show counts too', 'an error in a file of a project is no accident'
GOOD_FORM, READS = 'an error in the good form is a fault of the rule', 'a change that nobody can read stops the rule'
PROVES, KEEPS = 'a fault that breaks its claim is noticed', 'the whole text of a noticed fault stays 1 time'
ALONE = 'a stand that stops by itself proves nothing'
CLAIMS = ACTS, NAMED, WHOLE, ACCIDENT, STATED, HIDDEN, THEIRS, GOOD_FORM, READS, PROVES, KEEPS, ALONE
RULE, ERRORS = '../../tests/projects/rule.py', '../../tests/projects/own_errors.py'
RUNS = '../../tests/projects/tools.py'
FAULTS = {
    'a compiled file is good for each text of 1 second': (
        '../../tests/projects/tools.py', '        os.utime(file, (seconds, seconds))\n', '', ACTS),
    'a new file in the shared copy has no name': (
        '../../tests/projects/tools.py', 'for name in {*mine, *there} if', 'for name in mine if', NAMED),
    'the next rule gets the changed copy': (
        '../../tests/projects/tools.py', 'if place.is_dir() and self.changed_in(place):', 'if False:', WHOLE),
    'only an error with a usual name counts': (
        ERRORS, '(?!KeyboardInterrupt\\b)[\\w.<>]+(?:: .*)?', '[\\w.]*(?:Error|Exception|Expired)(?:: .*)?', ACCIDENT),
    'a stop by a person is an accident': (ERRORS, '(?!KeyboardInterrupt\\b)', '', PROVES),
    'a list of places has an error': (ERRORS, '(?:, in .*)?\\n(?:(?P=more)', '.*\\n(?:(?P=more)', PROVES),
    'a tool that stops by accident is noticed': (
        ERRORS, 'if not stated or stated not in one]', 'if stated and stated not in one]', ACCIDENT),
    'only the errors of Python count': (ERRORS, 'if ours(one[1] or one[2])]', 'if False]', ACCIDENT),
    'an error of the reader of C# does not count': (
        ERRORS, 'if READER.search(one[0])]', 'if False]', ACCIDENT),
    'a stated error that does not come is noticed': (ERRORS, 'if stated and not found else', 'if False else', STATED),
    'each error is the stated one': (ERRORS, 'if not stated or stated not in one]', 'if not stated]', STATED),
    'only the text of the claim is read': (
        RULE, 'wrong_end([*world.tools.told, fault], aim.stop)', 'wrong_end([fault], aim.stop)', HIDDEN),
    'an error in each file is ours': (ERRORS, 'if ours(one[1] or one[2])]', 'if True]', THEIRS),
    'an error in an instrumented copy is ours': (
        ERRORS, "not TREES.search('/'.join(parts)) and", '', THEIRS),
    'the good form can show an error': (RULE, '    if wrong:\n', '    if wrong and aim.fault:\n', GOOD_FORM),
    'a change that nobody can read runs': (
        '../../tests/projects/tools.py', 'except (SyntaxError, ValueError) as error:\n        stopped(',
        'except (SyntaxError, ValueError) as error:\n        return text or (', READS),
    'a stand that stops is a good one': (RUNS, 'if status not in ends and not own_errors(text):', 'if False:', ALONE),
    'only an error of Python ends a stand': (
        RUNS, 'if status not in ends and not own_errors(text):',
        "if 'Traceback' in text and not own_errors(text):", ALONE),
    'a noticed fault leaves no text': (RULE, 'if aim.fault or fault:', 'if fault and not names:', KEEPS),
    'each run leaves one more text of a noticed fault': (
        RULE, '        path = store / \'noticed\' / words[0] /', '        words[1] += own_word()\n'
        '        path = store / \'noticed\' / words[0] /', KEEPS)}
SHARE = '''import sys
from pathlib import Path

sys.path[:0] = sys.argv[1:4]
from projects.tools import Tools

tools = Tools(sys.argv[4], sys.argv[5])
print(*(tools.changed_in(Path(sys.argv[6])) if sys.argv[6:] else [tools.shared_copy().home.as_posix()]))
'''
WAYS = 'changed', 'new', 'lost'
SECOND, LATELY = 17 * 10 ** 8, 3600
CHANGE = '''import os, sys, time

sys.path[:0] = sys.argv[1:4]
from projects.tools import CODE, Tools

tools = Tools(sys.argv[4], sys.argv[5])
tools.put_change(*sys.argv[6:])
file = tools.home / CODE / sys.argv[6]
if time.time() - file.stat().st_mtime < %d:
    os.utime(file, (%d, %d))
''' % (LATELY, SECOND, SECOND)
JUDGE = '''import json, sys
from pathlib import Path
from types import SimpleNamespace

sys.path[:0] = [sys.argv[1] + '/projects', *sys.argv[1:4]]
from projects import rule
from projects.claims import Broken
from projects.tools import Tools

given, place = json.loads(sys.argv[6]), Path(sys.argv[7])


def holds(draw, world):
    said = world.tools.end(world.tools.begin(place, 'none'))
    if given['shows']:
        raise Broken('the claim: ' + said.text[-given['shows']:])
    return ''


drawn, store = SimpleNamespace(holds=holds, CLAIMS=('the claim',)), place / 'store'
for _ in range(2):
    _, _, names, fault, _ = rule.judged(drawn, 'core/drawn', 1, place / 'case', Tools(store, sys.argv[5]), None,
                                        rule.Aim('the claim', given['fault'], given['stop']), rule.WHOLE_RULE)
kept = [path.read_text(encoding='utf-8') for path in store.glob('noticed/*/*.txt')]
print(json.dumps([list(names), fault, kept]))
'''
STANDS = '''import json, sys
sys.path[:0] = sys.argv[1:4]
from projects.tools import Tools

found = []
for text in json.loads(sys.argv[6]):
    try:
        found.append(Tools(sys.argv[4], sys.argv[5]).stand(text).returncode)
    except RuntimeError as error:
        found.append(str(error).partition(':')[0])
print(json.dumps(found))
'''
OURS = '''import sys
print('  File "src/code/core/tool_runs.py", line 3, in run_tool\\nKeyError: 3')
sys.exit(5)
'''
CRASHES = 'print(1)', 'raise KeyError(1)', 'import sys; sys.exit(7)', OURS
TAKEN = [0, 'the stand itself stopped with 1', 'the stand itself stopped with 7', 5]
TOOL, OLD = 'core/tool_runs.py', 'name a command: '
START = "or sys.exit('project.py: name a command: '"
STOPS = (('{}[%r]', 'KeyError: %r'), ('none_%s', "NameError: name 'none_%s' is not defined"),
         ("''.%s", "AttributeError: 'str' object has no attribute '%s'"),
         ('__import__(%r)', 'ModuleNotFoundError: No module named %r'),
         ('int(%r)', 'ValueError: invalid literal for int()'))
RAISES, PERSON = 'exec(%r)', "exec('raise KeyboardInterrupt')"
OWN_ERROR = re.compile(r'(?m)^class (\w+)\(Exception\):$')
PLACES = '  File "src/code/core/tool_runs.py", line 3 in run_tool\n%s: it waits'
SAYS = ('%s:3:5: error: expected a name', '%s(3,5): error CS0103: The name does not exist',
        'error[E30081]: conversion\n  --> %s:3:5')
ENDS = 'Unhandled exception. System.InvalidOperationException: no row\n   at %s.Main()'
SIZE, LONG = 5, 5000
BROKEN = ((TOOL, START, 'or (('), ('toolchain.toml', '[pins.zig]\n', '[pins.zig\n'))


def ended(world, script, tools, *words, ends=(0,)):
    return world.tools.stand(script, world.tools.home / 'tests', HERE / 'tests', HERE / 'src' / 'code', tools.store,
                             tools.home, *words, ends=ends)


def asked(world, script, tools, *words):
    return ended(world, script, tools, *words).stdout


def shared(draw, world):
    tools = Tools(world.place / 'store', world.tools.home)
    for way in draw.order(WAYS):
        place = Path(*asked(world, SHARE, tools).split())
        left = asked(world, SHARE, tools, place).split()
        claim(not left, '%s: it has the change %s of the rule before' % (WHOLE, left))
        path = place / 'src' / 'code' / ('core/%s.py' % draw.word() if way == 'new' else TOOL)
        if way == 'lost':
            path.unlink()
        else:
            put_text(path, '"%s"\n' % draw.word())
        found = asked(world, SHARE, tools, place).split()
        claim(found == [path.relative_to(place).as_posix()], '%s: %s: %s' % (NAMED, way, found))


def own_file(draw, tools):
    path = draw.pick(sorted(one.relative_to(tools.home).as_posix() for one in (tools.home / 'src' / 'code').rglob('*')
                            if one.suffix in ('.c', '.cs', '.slang', '.toml', '.zig')))
    return path, draw.pick((path, './' + path, str(tools.home / path)))


def takes_text(kind):
    try:
        return str(kind('it')) != ''
    except TypeError:
        return False


def raised(draw, tools):
    known = [name for name, kind in sorted(vars(builtins).items())
             if isinstance(kind, type) and issubclass(kind, Exception) and name == kind.__name__ and takes_text(kind)]
    code = tools.home / 'src' / 'code'
    own = ['.'.join(path.relative_to(code).with_suffix('').parts) + '.' + name
           for path in sorted(code.rglob('*.py'), key=Path.as_posix)
           for name in OWN_ERROR.findall(path.read_text(encoding='utf-8'))]
    strange = [name for name in known if not name.endswith(('Error', 'Exception'))]
    for name in (draw.pick(strange), draw.pick(known), draw.pick(own)):
        module, _, last = name.rpartition('.')
        yield name, RAISES % ("%sraise %s('%s')" % (
            'from %s import %s; ' % (module, last) if module else '', last, draw.word()))


def situations(draw, tools):
    word, (stop, error), other = draw.word(), draw.pick(STOPS), 'OSError: ' + draw.word()
    path, shown = own_file(draw, tools)
    stop, error = stop % word, error % word if '%' in error else error
    fails, fine = 'or %s %s' % (stop, START), START.replace('name', word)
    yield ACCIDENT, fails, {}, False
    for name, says in raised(draw, tools):
        yield ACCIDENT, 'or %s %s' % (says, START), {}, False
        yield PROVES, 'or %s %s' % (says, START), {'stop': name + ': '}, True
    yield PROVES, 'or %s %s' % (PERSON, START), {}, True
    yield PROVES, 'or print(%r, flush=True) %s' % (PLACES % word, START), {}, True
    for says in (*(one % shown for one in SAYS), ENDS % 'Syntax.Program'):
        yield ACCIDENT, 'or print(%r, flush=True) %s' % (says, START), {}, False
    yield HIDDEN, fails, {'shows': 3}, False
    yield STATED, fails, {'stop': other}, False
    yield STATED, fine, {'stop': other}, False
    yield PROVES, fails, {'stop': error}, True
    yield PROVES, fine, {}, True
    yield KEEPS, fine, {}, True
    for says in (*(draw.pick(SAYS) % one for one in ('src/%s/%s.c' % (word, word), 'build/branches/tree/' + path)),
                 ENDS % word.title()):
        yield THEIRS, 'or print(%r, flush=True) %s' % (says, START), {}, True
    yield GOOD_FORM, fails, {'shows': 0, 'fault': ''}, False


def judged(draw, world, tools):
    wrong, text = [], START
    for at, (name, new, given, noticed) in enumerate(situations(draw, tools)):
        if world.aimed not in ('', name):
            continue
        place = world.place / ('judged%d' % at)
        claim(not asked(world, CHANGE, tools, TOOL, text, new).split(), '%s: the change says something' % READS)
        text = new
        place.mkdir()
        given = {'shows': LONG, 'fault': name, 'stop': '', **given}
        names, fault, kept = json.loads(asked(world, JUDGE, tools, json.dumps(given), place).splitlines()[-1])
        if (names == ['the claim']) != noticed or not noticed and not fault:
            wrong.append('%s: %s gives %s with %s: %r' % (name, new, names, given, fault))
        if name == KEEPS and (len(kept) != 1 or 'the fault: ' + name not in kept[0]):
            wrong.append('%s: 2 runs leave %d texts: %s' % (name, len(kept), kept))
    claim(not wrong, *wrong)
    return text


def unreadable(world, tools, text):
    for path, old, new in BROKEN:
        done = ended(world, CHANGE, tools, path, text if old == START else old, new, ends=(0, 2))
        claim(done.returncode == 2 and 'nobody can read' in done.stdout, '%s: %s: %d: %s%s' % (
            READS, path, done.returncode, done.stdout, done.stderr))


def holds(draw, world):
    if world.aimed in ('', NAMED, WHOLE):
        shared(draw.inner('shared'), world)
    tools, known = world.tools.copied(world.place / 'tools'), (ACTS, NAMED, WHOLE)
    first = changes(draw, world, tools) if world.aimed in ('', ACTS) else ''
    if world.aimed not in known:
        tools = world.tools.copied(world.place / 'judged')
        text = judged(draw.inner('judged'), world, tools)
        if world.aimed in ('', ALONE):
            found = json.loads(asked(world, STANDS, tools, json.dumps(CRASHES)))
            claim(found == TAKEN, '%s: %s' % (ALONE, found))
        if world.aimed in ('', READS):
            unreadable(world, tools, text)
    return first


def changes(draw, world, tools):
    old, words = OLD, []
    for at in range(2):
        words.append(draw.word()[:SIZE - 2].ljust(SIZE - 2, '_') + '%02d' % at)
        new = OLD.replace('command', words[-1])
        claim(not asked(world, CHANGE, tools, TOOL, old, new).split(), '%s: the change says something' % ACTS)
        said, old = tools.end(tools.begin(world.place, 'none')).text, new
        claim(new in said, '%s: not %s, and it says %s' % (ACTS, new, said))
    return repr(words)
