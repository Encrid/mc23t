# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""github_workflows checks that the workflows leave no target and no gate out.

job_faults    A target can have 2 jobs, if 1 job takes too long. Together they
              run each gate 1 time.
hashed_faults A key with a path of no file never changes, so CI keeps an old
              cache.
moving_faults
              GitHub moves a label that ends with -latest to a new system. A
              run can then fail with no change of the project.
gate_faults   A person must be able to run on the PC all that CI runs. So the
              page of the tools names each command.
"""
import re

from core.arguments import arguments
from core.file_classes import classes
from core.files import files
from core.folders import HERE
from core.report import report
from core.settings import config_of

WORKFLOW = re.compile(r'\.github/workflows/[^/]+\.yml')
TOOLCHAIN = '.github/workflows/toolchain.yml'
DOC = 'docs/toolchain.md'
SECTION = 'The full gate'
COMMAND = re.compile(r'\bpython (project\.py (?:check|test|pack|clang_tidy)\b[^\n]*)')
ROW = re.compile(r'^( *)- .*(?:\n(?:\1  .*|[ \t]*(?:#.*)?$))*', re.M)
KEY = r'^%s(?:- |  )(target|gates): *([^\s#].*?)\s*(?:\s#.*)?$'
STEP = re.compile(r"contains\(steps\.scope\.outputs\.gates, '([^']+)'\)")
MOVING = re.compile(r'^\s*(?:- )?(?:runs-on|runner):.*?([\w.]+-latest\b)', re.M)
HASHED = re.compile(r'hashFiles\(([^)]*)\)')
SPAN = re.compile(r'`python ([^`\n]+)`')


def targeted(text):
    rows = [dict(re.findall(KEY % row[1], row[0], re.M)) for row in ROW.finditer(text)]
    return [row for row in rows if 'target' in row]


def faults(root, paths, targets, every):
    found = []
    for path in paths:
        named = [row['target'] for row in targeted((root / path).read_text(encoding='utf-8'))]
        mine, whose = (every, 'toolchain') if path == TOOLCHAIN else (targets, 'project')
        if named:
            found += ['%s: the matrix does not build %s' % (path, target) for target in sorted(mine)
                      if target not in named]
            found += ['%s: %s is not a target of the %s' % (path, name, whose) for name in named if name not in mine]
    return found


def job_faults(path, text):
    steps = list(dict.fromkeys(STEP.findall(text)))
    jobs = {}
    for row in targeted(text):
        jobs.setdefault(row['target'], []).extend(row.get('gates', '').split())
    found = ['%s: no step runs the gate %s of %s' % (path, gate, target) for target, gates in jobs.items()
             for gate in dict.fromkeys(gates) if gate not in steps]
    for target, gates in jobs.items():
        found += ['%s: no job of %s runs the gate %s' % (path, target, gate) for gate in steps if gate not in gates]
        found += ['%s: %s runs the gate %s %d times' % (path, target, gate, gates.count(gate)) for gate in steps
                  if gates.count(gate) > 1]
    return found


def hashed_faults(root, path, text):
    names = dict.fromkeys(name for given in HASHED.findall(text) for name in re.findall(r"'([^']*)'", given))
    return ['%s: hashFiles names %s, which is no file, so the key never changes' % (path, name) for name in names
            if not files(root, [name])]


def moving_faults(path, text):
    return ['%s: the runner %s changes on its own: name its version' % (path, label)
            for label in dict.fromkeys(MOVING.findall(text))]


def command_of(text):
    words = []
    for word in text.split():
        if any(char in word for char in '$"<`'):
            break
        words.append(word)
    return ' '.join(words)


def words_of(command):
    return tuple(sorted(command.split()))


def commands_of(text):
    return [command_of(one) for one in COMMAND.findall(text)]


def section_of(text):
    _, mark, rest = text.partition('\n### %s\n' % SECTION)
    return rest.split('\n#')[0] if mark else ''


def gate_faults(texts, doc):
    if doc is None:
        return []
    listed = {words_of(command_of(one)) for one in SPAN.findall(section_of(doc))}
    wanted = {words_of(one): one for text in texts for one in commands_of(text)}
    return ['%s: %s does not name python %s' % (DOC, SECTION, one) for one in sorted(set(wanted.values()))
            if words_of(one) not in listed]


def main():
    root = arguments().root
    paths = sorted(path for path in classes(root) if WORKFLOW.fullmatch(path))
    texts = [(root / path).read_text(encoding='utf-8') for path in paths]
    page = (root / DOC).read_text(encoding='utf-8') if root == HERE else None
    report(faults(root, paths, set(config_of(root)['targets']), set(config_of(root, True)['targets']))
           + [fault for path, text in zip(paths, texts)
              for fault in job_faults(path, text) + moving_faults(path, text) + hashed_faults(root, path, text)]
           + gate_faults(texts, page), len(paths), 'workflows', 'the project has no workflow')
