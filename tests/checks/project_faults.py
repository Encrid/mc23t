# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""project_faults: a fault of a whole project is found, and a good project has
none. The faults that stand in 1 file are in planted_faults.

Each row of project_faults.toml changes a drawn project and names the check. The
check must then say the words of the row. With no words, the change is no fault,
and the check must be green.

files   The new text of each file. An empty text takes the file away.
old     This text of the file `path` becomes `new`. `{name}` is the name of the
        project, and `{folder}` the folder of its first program. {no} goes away,
        so a planted text is no fault of this repository.
listed  A project in git: a check reads a file that git does not know yet, and
        none that git ignores.
unread  The index of git is broken. A check that reads no file for that reason
        would be green.
"""
import dataclasses
import tomllib
from pathlib import Path

from projects.claims import claim
from projects.drawn_repository import repository
from projects.put_files import put_data
from projects.small_projects import draw_project, files_of, write
from projects.tools import need_program

LISTED = 'in git, a new file is read and an ignored one is not'
UNREAD = 'a list that git cannot give is red'
FAULTS = {
    'a file with no notice is no fault': (
        'checks/project/license.py', "if language and not legal[", "if False and not legal[",
        'a file with no legal notice'),
    'a changed license is no fault': (
        'checks/project/license.py', "elif (root / LICENSE).read_bytes() !=", "elif False and None !=",
        'a license with 1 other byte'),
    'a readme with no section is no fault': (
        'checks/documents/simplified_english.py', "for title in needed if title not in titles]", "for title in ()]",
        'a readme with no section'),
    'each path is allowed': (
        'checks/project/project_layout.py', 'if not allowed.fullmatch(path):', 'if False:', 'a file with no place'),
    'a passage in 2 documents is no fault': (
        'checks/documents/repeated_text.py', "said_words[i:i + size])]}) > 1", "said_words[i:i + size])]}) > 9",
        '8 words in 2 documents'),
    'a header of the tools is unknown': (
        'building/c/file_uses.py', "SOURCE / 'testing' / 'runtime')", ')',
        'a test that includes the headers of the tools'),
    'each header is known': (
        'building/c/file_uses.py', 'if not (includes.header_named(path, name, names) or', 'if not (True or',
        'a test that includes a header that nothing has'),
    'each library is only for the tests': (
        'checks/csharp/csharp_analyzers.py', "'module' if artifact.get('test')", "'module' if True",
        'a library for others that starts with its program'),
    'an artifact that ships links what only the tests have': (
        'checks/project/stated_names.py', '    found += tests_linked(config, values)\n', '',
        'a library for others that links one for the tests'),
    'a command in a page can have each option': (
        'checks/documents/document_links.py', 'for one in given\n                    if',
        'for one in ()\n                    if',
        'a page that gives a command an option that it does not take'),
    'only the whole form of a command is read': (
        'checks/documents/document_links.py', ', *SHORT.finditer(text)]', ']',
        'a page that gives the name of a command an option that it does not take'),
    'a command in a workflow can have each option': (
        'checks/project/github_workflows.py', ' + shown_faults(path, text)\n', '\n',
        'a workflow that gives a command an option that it does not take'),
    'a text in quotes is more than 1 word': (
        'checks/documents/document_links.py', r"""(?:"(?:\\.|[^"\\\n])*"|'[^'\n]*'|""", r"""(?:["']|""",
        'a page with good commands in each form'),
    'what comes after a command is a part of it': (
        'checks/documents/document_links.py', r"""[^\s"'`|&;()\\])+)""", r"""[^\s"'`\\])+)""",
        'a workflow with good commands in each form'),
    'a text after the name of a command gives it options': (
        'checks/documents/document_links.py', 'wrong_commands(raw, True)', 'wrong_commands(raw)',
        'a page with good commands in each form'),
    'an option of the system is one of a command': (
        'checks/documents/document_links.py', "if whole or one.startswith('--')]", ']',
        'a page with good commands in each form'),
    'an option with a command of its own is good': (
        'checks/documents/document_links.py', ' or (*tool, one) in OWNED)', ')',
        'a page that gives build the option of pack'),
    'only 1 name of Python starts a command': (
        'checks/documents/document_links.py', r'\bpython[\d.]*', r'\bpython', 'a workflow with python3'),
    'only a path with no quotes starts a command': (
        'checks/documents/document_links.py', r""""[^"\n]*\bproject\.py"|'""", "'",
        'a workflow with a path in quotes'),
    'a command ends with its line': (
        'checks/documents/document_links.py', r'(?:[ \t]|\\\n)+((?:', r'[ \t]+((?:',
        'a workflow with a command of 2 lines'),
    'a run that joins its lines is read line by line': (
        'checks/project/github_workflows.py', 'wrong_commands(folded(text))', 'wrong_commands(text)',
        'a workflow with a run that joins its lines'),
    'a question that git cannot answer has no files': (
        'core/git.py', '    if done.returncode not in fine:', '    if False:', UNREAD),
    'a file that git does not know yet is not read': (
        'core/file_classes.py', "'-z', '-co', '--exclude", "'-z', '-c', '--exclude", LISTED)}
FAULTS_OF = {'Windows': {'a header has each form of its letters': (
    'building/c/file_uses.py', "all(part in entries_of('/'.join([folder.as_posix(), *parts[:at]])) for",
    "all(part.lower() in entries_of('/'.join([folder.as_posix(), *parts[:at]])) for",
    'a header with a wrong capital letter')}}
ROWS = tomllib.loads(Path(__file__).with_suffix('.toml').read_text(encoding='utf-8'))['row']
CLAIMS = (*(row['name'] for row in ROWS), 'the text of a row is there', LISTED, UNREAD)


def filled(text, words):
    for old, new in words.items():
        text = text.replace(old, new)
    return text


def changed(project, row, words):
    texts = files_of(project)
    texts.update({filled(path, words): filled(text, words) for path, text in row.get('files', {}).items()})
    if 'path' in row:
        path = filled(row['path'], words)
        data = texts[path]
        text, old = data.decode() if isinstance(data, bytes) else data, filled(row['old'], words)
        claim(text.count(old) >= 1, 'the text of a row is there: not of %s in %s' % (row['name'], path))
        texts[path] = text.replace(old, filled(row['new'], words), 1)
    return {path: text for path, text in texts.items() if text}


def judged(world, project, row):
    words = {'{name}': project.name, '{folder}': project.programs[0].folder, '{no}': ''}
    texts = changed(project, row, words)
    root = world.folder('project')
    write(root, texts)
    said = world.run(root, row['check'])
    if 'said' not in row:
        return [] if said.status == 0 else ['%s: is no fault, and the check says %s' % (row['name'], said.text[-800:])]
    found = said.status == 1 and any(filled(row['said'], words) in line for line in said.text.splitlines())
    return [] if found else ['%s: not found: %s' % (row['name'], said.text[-800:])]


def listed(draw, world, project):
    new, ignored = 'tools/%s.py' % draw.word(), 'tools/%s.local.py' % draw.word()
    texts = files_of(project)
    texts['.gitignore'] = texts['.gitignore'] + b'*.local.py\n'
    text = '"""It has no notice.\n"""\n'
    root = world.folder('listed')
    write(root, texts)
    repository(root)
    for done in (False, True):
        if done:
            need_program('git', '-C', root, 'add', '-A')
        write(root, {**texts, new: text, ignored: text})
        said = world.run(root, 'license')
        claim(said.status == 1 and new + ':1: ' in said.text and ignored not in said.text,
              '%s: not %s: %s' % (LISTED, new, said.text[-900:]))


def unread(world, project):
    root = world.folder('unread', project)
    repository(root)
    need_program('git', '-C', root, 'add', '-A')
    put_data(root / '.git' / 'index', b'no index')
    said = world.run(root, 'license')
    claim(said.status == 1 and 'git ls-files' in said.text and 'Traceback' not in said.text,
          '%s: %d: %s' % (UNREAD, said.status, said.text[-900:]))


def holds(draw, world):
    project = draw_project(draw.inner('project'))
    project = dataclasses.replace(project, programs=project.programs[:1])
    if world.aimed in ('', LISTED):
        listed(draw, world, project)
    if world.aimed in ('', UNREAD):
        unread(world, project)
    wrong = [fault for row in draw.order(ROWS) if world.aimed in ('', row['name'])
             for fault in judged(world, project, row)]
    claim(not wrong, *wrong)
    return project.name + repr(sorted(files_of(project)))
