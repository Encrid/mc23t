# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""broken_inputs: a command ends with a result, or with a message that names the
cause. It never ends with a crash of the tool.

The rule breaks 1 input of a good project and runs a command. The command can
still pass, if it does not need the input. If it stops, its message has the name
of the file, of the key or of the option.

VALUES   What can stand in the place of a value.
WHOLE    What can happen to a file.
OPTIONS  Words after the command, each with the text that the message must have.
READERS  The commands that read the cases.
CRASHED  The words of a crash, in Python, C# and zig.
SHUT     The file of the cases is a folder. Each reader must say it.
FORCED   2 turns with a command that reads, or does not read, what is broken. So a
         tool that does not look at the form of a value always shows it.
TYPES    A tool that takes the false form is green, or it crashes at its first use
         of the value. Which of them comes, the draw says. So a run for 1 claim
         has only the turns of that claim, and ends at the first wrong answer. The
         forced turn comes first, and there the tool is green.
SPEAKERS Commands that write a line also for a good project.
drawn    A value of the right form with a content that means nothing. The forms
         are those of the tools, so a new key is in the draw at once.
unread   The program that reads the output stops before the first byte.
locked   The system refuses the file of a lock: a folder has its name.
"""
import re
import shutil
import sys
import tomllib

from core import forms
from projects.claims import claim
from projects.put_files import put_data, put_text
from projects.small_projects import draw_project, files_of
from projects.toml_text import toml_text

CRASH, TYPE = '%s crashes no command', 'a table in place of a text is refused'
HIDDEN = 'a folder with the name of a file of cases is refused'
A_FOLDER = 'PermissionError: [' if sys.platform == 'win32' else 'IsADirectoryError: ['
LOCK, UNREAD = 'a lock that the system refuses is named', 'an output that nobody reads gives an error'
FAULTS = {
    'a file that is no text stops the tool': (
        'core/files.py', 'except UnicodeDecodeError as error:', 'except ZeroDivisionError as error:',
        'UnicodeDecodeError: ', CRASH % 'no text'),
    'a value with another form reaches the tools': (
        'core/settings.py', '        if found:\n            die(found)\n', '', TYPE),
    'a case with another form reaches the tools': (
        'core/settings.py', "known(toml_of(root / path, path)[0], 'file of cases', path)",
        'toml_of(root / path, path)[0]', "KeyError: 'run'",
        CRASH % 'a case with no run'),
    'a folder of cases counts as no file': (
        'core/settings.py', '        if path.is_dir():\n', '        if False:\n', HIDDEN),
    'a file that the system refuses stops the tool': (
        'core/tool_runs.py', 'except OSError as error:\n        return refused',
        'except ZeroDivisionError as error:\n        return refused', A_FOLDER, LOCK),
    'nobody reads the output': (
        'commands.py', 'sys.exit(status if output_read() else 1)', 'sys.exit(status)', UNREAD)}
VALUES = ('', 'a b', '../..', '{none}', 'x' * 300, 0, -1, 2.5, True, [], [''], [[]], [1], ['{out'], {},
          {'a': 1}, '/none/a')
WHOLE = ('gone', 'a folder', 'no text', 'empty', 'no TOML')
CASES, SHUT = 'tests/cases/main.toml', 'a folder of cases'
OPTIONS = ((('--none',), '--none'), (('--target', 'x86_65-none'), 'x86_65-none'), (('--target',), '--target'),
           (('--set', 'a'), '--set'), (('--set', 'none=1'), 'none'), (('--root', 'none/none'), 'none'))
COMMANDS = ('build', 'test', 'pack', 'clean', 'layers', 'project_layout', 'style', 'stated_names', 'compiler_flags',
            'license')
READERS = ('test', 'stated_names', 'handwritten_tests', 'project_layout')
CRASHED = re.compile(r'Traceback \(most recent|Unhandled exception|panic: |^\s+File ".+", line \d+|'
                     r'Exception ignored', re.M)
TYPES, NAMED = ('a commit that is a table', 'a type'), 'a refusal names the input'
FORCED = {'a commit that is a table': 'layers', 'a case with no run': 'handwritten_tests'}
SPEAKERS = ('layers', 'project_layout', 'compiler_flags', 'license')
TURNS = (*WHOLE, SHUT, *FORCED, 'a type',
         'an option', 'a new key', 'a new key', 'a value', 'a value', 'a value', 'a case', 'a case', 'a case')
CLAIMS = (*(CRASH % turn for turn in dict.fromkeys(TURNS) if turn not in TYPES), TYPE, HIDDEN, LOCK, UNREAD,
          NAMED)
TEXTS = ('none', '../..', '{none}', 'x' * 300, '/none/a', '**/*', 'a b')
PLAIN = {forms.COUNT: (1, 3, 10 ** 9), forms.NUMBER: (0, 1, -1, 10 ** 9), forms.SIZE: (0.001, 7, 10 ** 9),
         forms.YES: (True, False), forms.PATTERN: ('none', '.*', '(a)'), forms.TABLE: ({}, {'none': 'none'}),
         **dict.fromkeys((forms.TEXT, forms.WORDS, forms.VALUE), TEXTS)}


def leaves(tables):
    left, found = [((), tables)], []
    while left:
        path, value = left.pop()
        items = value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ()
        found += [path] if path else []
        left += [((*path, key), one) for key, one in items]
    return found


def other_type(draw, text):
    tables, name = tomllib.loads(text), draw.word()
    path = draw.pick([path for path in leaves(tables) if isinstance(value_at(tables, path), str)])
    value_at(tables, path[:-1])[path[-1]] = {name: draw.pick(VALUES)}
    return toml_text(tables), '.'.join(map(str, path)), [name]


def forced(draw, turn, texts):
    if turn == 'a commit that is a table':
        name, word = '.toolchain/project.toml', draw.word()
        return name, texts[name].replace('commit = ', 'commit.%s = ' % word), [word]
    name = CASES
    tables = tomllib.loads(texts[name])
    del draw.pick(tables['case'])['run']
    return name, toml_text(tables), ['run']


def value_at(tables, path):
    for key in path:
        tables = tables[key]
    return tables


def changed(draw, text):
    tables = tomllib.loads(text)
    path = draw.pick(leaves(tables))
    at = tables
    for key in path[:-1]:
        at = at[key]
    kind = draw.below(6)
    if kind == 0:
        del at[path[-1]]
    elif kind == 1 and isinstance(at, dict):
        at[path[-1] + 'x'] = at.pop(path[-1])
    else:
        at[path[-1]] = draw.pick(VALUES)
    return toml_text(tables), '.'.join(map(str, path)), [str(key) for key in path if not isinstance(key, int)]


def drawn(draw, form):
    whole, left = {}, [('whole', form)]
    places = [whole]
    while left:
        (key, form), at = left.pop(), places.pop()
        while isinstance(form, dict):
            form = draw.pick(form.values())
        if isinstance(form, tuple):
            count = draw.below(3)
            at[key] = [None] * count if form[0] == 'list' else {}
            inner = [(one if form[0] == 'list' else 'none%d' % one, form[1]) for one in range(count)]
        elif form in PLAIN:
            at[key], inner = draw.pick(PLAIN[form]), []
        else:
            at[key] = {}
            inner = [(name.lstrip('!'), one) for name, one in forms.TABLES[form].items()
                     if name[0] == '!' or draw.happens(4)]
        left += inner
        places += [at[key]] * len(inner)
    return whole['whole']


def added(draw, root):
    tables = {**{name: name for name in forms.SETTINGS}, **forms.WHOLE}
    name = draw.pick(sorted(tables))
    value = drawn(draw, tables[name])
    path = root / '.toolchain' / 'config' / 'added.toml'
    put_text(path, toml_text({name: value}))
    keys = map(str, value if isinstance(value, dict) else ())
    return '[%s] %r' % (name, value), (), [path.name, '[' + name, *keys, 'none']


def spoiled(kind, root, name):
    path = root / name
    data = path.read_bytes()
    path.unlink()
    if kind == 'a folder':
        path.mkdir()
    elif kind != 'gone':
        put_data(path, {'no text': b'\xff\xfe\x00' + data, 'empty': b'', 'no TOML': data + b'\n[[[\n'}[kind])


def broken(draw, root, texts, turn):
    settings = [name for name in texts if name.endswith('.toml')]
    if turn in WHOLE:
        own = [name for name in settings if name.startswith('.toolchain/')]
        name = draw.pick(own if turn == 'no text' else settings if draw.happens() else sorted(texts))
        spoiled(turn, root, name)
        silent = turn == 'empty' or turn == 'gone' and name in settings
        return '%s is %s' % (name, turn), (), [''] if silent else [name, name.rpartition('/')[2]]
    if turn == SHUT:
        spoiled('a folder', root, CASES)
        return '%s is a folder' % CASES, (), [CASES]
    if turn == 'an option':
        words, named = draw.pick(OPTIONS)
        return ' '.join(words), words, [named]
    if turn == 'a new key':
        return added(draw, root)
    if turn in FORCED:
        name, text, keys = forced(draw, turn, texts)
        put_text(root / name, text)
        return '%s in %s' % (turn, name), (), [name.rpartition('/')[2], *keys]
    name = draw.pick([name for name in settings if name.startswith('tests/') == (turn == 'a case')])
    text, path, keys = (other_type if turn == 'a type' else changed)(draw, texts[name])
    put_text(root / name, text)
    return '%s of %s' % (path, name), (), [name.rpartition('/')[2], *keys]


def unread(draw, world, root):
    command, errors = draw.pick(SPEAKERS), world.place / 'errors.txt'
    with open(errors, 'wb') as file:
        running = world.tools.begin(root, command, errors=file)
        running.stdout.close()
        status = running.wait()
    said = errors.read_text(encoding='utf-8', errors='replace')
    return ['%s: %s ended with %d: %s' % (UNREAD, command, status, said[-600:])] \
        if CRASHED.search(said) or status not in (0, 1) else []


def locked(draw, world, root):
    lock, command = root / 'build' / 'folder.lock', draw.pick(COMMANDS[:3])
    lock.unlink(missing_ok=True)
    lock.mkdir()
    said = world.run(root, command)
    lock.rmdir()
    return [] if said.status == 1 and lock.name in said.text and not CRASHED.search(said.text) else [
        '%s: %s ended with %d: %s' % (LOCK, command, said.status, said.text[-600:])]


def wrong_answer(turn, what, command, said, names):
    told = '%s: %s ended with %d: %s' % (what, command, said.status, said.text[-900:])
    crashed = CRASHED.search(said.text) or said.status not in (0, 1, 2)
    if turn in TYPES and (crashed or not said.status):
        return ['%s: %s' % (TYPE, told)]
    if crashed:
        return ['%s: %s' % (CRASH % turn, told)]
    if turn == SHUT and not (said.status and CASES in said.text):
        return ['%s: %s' % (HIDDEN, told)]
    return [NAMED + ': ' + told] if said.status and not any(name in said.text for name in names) else []


def holds(draw, world):
    project = draw_project(draw)
    root, texts, said_all = world.folder('project', project), files_of(project), []
    found = locked(draw, world, root) + unread(draw, world, root)
    for turn in TURNS:
        what, words, names = broken(draw, root, texts, turn)
        command = FORCED.get(turn) or draw.pick(READERS if 'tests/cases/' in what else COMMANDS)
        if world.aimed in ('', NAMED, CRASH % turn, TYPE if turn in TYPES else HIDDEN if turn == SHUT else ''):
            said = world.run(root, command, *words)
            said_all.append((what, command, said.status))
            found += wrong_answer(turn, what, command, said, names)
        claim(not (world.aimed and found), *found)
        for name in texts:
            if (root / name).is_dir():
                shutil.rmtree(root / name)
        world.put('project', project)
    claim(not found, *found)
    return repr(said_all)
