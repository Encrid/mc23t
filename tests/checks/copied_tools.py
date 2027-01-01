# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""copied_tools: a copy of a tool in a project is found, also when somebody
changed it or gave it a new name.

The rule copies drawn files of the tools into a project, and changes them as a
person does. The check must name each copy, and no file of the project itself.

CHANGES  What a person changes in a copy. `part` leaves only a piece of the file
         in a file of the person. Each of them keeps some lines that follow each
         other, since a file with no such lines is no copy.
SETTINGS A file with settings has no lines of code, so only its name can tell
         it. A copy of it keeps its name here.
OWN      Files of the project that are like many others. They are no copy.
"""
from pathlib import Path

from projects.claims import claim
from projects.small_projects import draw_project

FOUND = 'a copy of a tool is found'
SETTING = 'a copy of the settings of a tool is found'
OWN_FILE = 'a file of the project is no copy'
CLAIMS = FOUND, SETTING, OWN_FILE, 'a copy ends the check with 1'
FAULTS = {
    'only a whole copy is a copy': (
        'checks/project/copied_tools.py', 'return whole or next(', 'return whole or None and next(', FOUND),
    'a file with settings is no copy': (
        'checks/project/copied_tools.py', 'if whole or language_named(path):', 'if True:', SETTING),
    'a line that is in many files makes a copy': (
        'checks/project/copied_tools.py', 'if WORDS.search(line) and not IMPORT.match(line)]', 'if line]',
        OWN_FILE)}
KEPT = 12
CHANGES = ('none', 'header', 'line ends', 'lines', 'part', 'spaces')
CODE = ('.py', '.c', '.h', '.cs', '.zig')
SETTINGS = ('.toml', '.globalconfig')
OWN = {
    'src/{word}/{word}.h': '#ifndef {upper}_H\n#define {upper}_H\n\n#ifdef __cplusplus\nextern "C" {{\n#endif\n\n'
                           '#ifdef __cplusplus\n}}\n#endif\n\n#endif\n',
    'tools/{word}.py': 'import os\nimport re\nimport sys\nfrom pathlib import Path\n\nprint(os, re, sys, Path)\n'}


def candidates(world):
    code = world.tools.home / 'src' / 'code'
    texts = {path.name: path.read_text(encoding='utf-8') for path in sorted(code.rglob('*'), key=Path.as_posix)
             if path.suffix in CODE + SETTINGS and '__pycache__' not in path.parts}
    return {name: text for name, text in texts.items() if len(text.splitlines()) > 3 * KEPT}


def changed(draw, change, text, word):
    lines = text.splitlines()
    start = len(lines) // 2 - KEPT // 2
    if change == 'header':
        return '\n'.join(['# %s wrote this.' % word] + lines[4:]) + '\n'
    if change == 'lines':
        return '\n'.join(line if start <= at < start + 2 * KEPT or not draw.happens(4) else line + ' ' + word
                         for at, line in enumerate(lines)) + '\n'
    if change == 'part':
        return '\n'.join(lines[start:start + 2 * KEPT]) + '\n'
    return {'line ends': text.replace('\n', '\r\n'), 'spaces': text.replace('    ', '  ')}.get(change, text)


def holds(draw, world):
    files, copies = candidates(world), {}
    codes = draw.order(name for name in files if name.endswith(CODE))
    for name, change in zip(codes, draw.order(CHANGES)):
        word = draw.word()
        copies['tools/%s.%s' % (word, name.rpartition('.')[2])] = name, change, changed(draw, change, files[name], word)
    settings = draw.order(name for name in files if name.endswith(SETTINGS))
    for name, change in zip(settings, ('header', draw.pick(CHANGES[:3]))):
        copies['%s/%s' % (draw.word(), name)] = name, change, changed(draw, change, files[name], draw.word())
    own = {path.format(word=word): text.format(upper=word.upper()) for path, text in OWN.items()
           for word in [draw.word()]}
    more = {**{path: text for path, (*_, text) in copies.items()}, **own}
    root = world.folder('project', draw_project(draw).changed(more=tuple(more.items())))
    said = world.checked(root, 'copied_tools')
    found = {line.partition(' is a copy of ')[0] for line in said.lines() if ' is a copy of ' in line}
    wrong = ['%s: not %s with the change %s' % (SETTING if name.endswith(SETTINGS) else FOUND, name, change)
             for path, (name, change, _) in copies.items() if path not in found]
    wrong += ['%s: %s' % (OWN_FILE, path) for path in sorted(found - set(copies))]
    claim(not wrong, *wrong)
    claim(said.status == 1, 'a copy ends the check with 1: %d: %s' % (said.status, said.text))
    return repr(sorted((path, name, change) for path, (name, change, _) in copies.items()))
