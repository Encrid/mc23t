# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""stricter_settings: a setting can make a check only stricter. No setting takes
a file or a rule out.

The rule plants 1 fault for each check of CHECKS, and looks what the checks say.
Then it gives a drawn value to each key that a table of the settings can have.
Each fault from before must still be there. A new key of a table comes in with
no change here, since the rule reads the forms of the tools.

words_of The words that could take something out: a path, a folder, a pattern,
         the name of a check, and the short name of a rule. A list takes all of
         them, so each seed tries to take each fault out.
FIXED    Keys that say which tools and which project it is. They are no choice
         of a check.
refused  A check can also stop at a setting that it does not take. That is
         strict too. Its key goes, and the check runs again.
"""
import re
import tomllib

from core import forms
from projects.claims import claim
from projects.rule import need_end
from projects.small_projects import Project, draw_project, files_of
from projects.toml_text import toml_text

STAYS, FOUND = 'each fault is found with each setting', 'each planted fault is found with no setting'
CLAIMS = STAYS, FOUND
SETTINGS = '.toolchain/project.toml'
FAULTS = {
    'a file that a setting names is left out': (
        'core/file_classes.py', 'if path and (root / path).is_file())',
        "if path and (root / path).is_file() "
        "and '\"%s\"' % path not in (root / '.toolchain/project.toml').read_text())",
        STAYS),
    'a rule that a setting names is left out': (
        'checks/python/python_style.py', 'for fault in sorted(found)], len(paths)',
        "for fault in sorted(found) "
        "if '\"%s\"' % fault[2] not in (args.root / '.toolchain/project.toml').read_text()], "
        "len(paths)", STAYS)}
CHECKS = {'python_style': 'P4', 'simplified_english': 'words in a sentence', 'document_links': 'no_such_page',
          'forbidden_text': 'ASCII', 'style': 'F3'}
FIXED = {'toolchain': ('repository', 'commit'), 'project': ('name', 'license', 'targets')}
NOTICE = '# SPDX-FileCopyrightText: 2026 A Person\n#\n# SPDX-License-Identifier: AGPL-3.0-only\n'
FOLDER = 'src/planted/'
PLANTED = {
    FOLDER + 'planted.py': NOTICE + '"""planted has a fault."""\nimport os\n',
    'docs/planted.md': '# A page\n\nThis%s. See [a page](no_such_page.md).\n' % (' long' * 30),
    FOLDER + 'odd.txt': b'a word that is not ASCII: \xc3\xa9\n',
    FOLDER + 'planted.c': 'static const int LONG_NAME = %s;\n' % ('1 + ' * 25 + '1')}


def words_of():
    return [*PLANTED, FOLDER.rstrip('/'), FOLDER, FOLDER + '**', '**/*', *CHECKS, 'P4', 'F3']


def plain_value(draw, form, words):
    return {forms.YES: draw.happens(), forms.COUNT: 1 + draw.below(1 << 40), forms.NUMBER: draw.below(1 << 40),
            forms.SIZE: 1 + draw.below(1000), forms.TABLE: {}}.get(form, draw.pick(words))


def value_of(draw, form, words):
    whole = {}
    todo = [(whole, '', form)]
    while todo:
        held, key, form = todo.pop()
        while isinstance(form, dict):
            form = draw.pick([*form.values()])
        kind, part = form if isinstance(form, tuple) else ('', form)
        if not kind and form in forms.PLAIN:
            held[key] = plain_value(draw, form, words)
        elif kind == 'each':
            held[key] = {}
            todo += [(held[key], draw.word(), part) for _ in range(2)]
        elif kind and part in (forms.TEXT, forms.WORDS):
            held[key] = words
        elif kind:
            held[key] = [None, None]
            todo += [(held[key], at, part) for at in range(2)]
        else:
            held[key] = {}
            todo += [(held[key], name.lstrip('!'), one) for name, one in forms.TABLES[form].items()]
    return whole['']


def drawn_settings(draw):
    words = words_of()
    return {(table, key.lstrip('!')): value_of(draw, form, words) for table, keys in forms.SETTINGS.items()
            for key, form in keys.items() if key.lstrip('!') not in FIXED.get(table, ())}


def with_settings(texts, drawn):
    table = tomllib.loads(texts[SETTINGS])
    for (name, key), value in drawn.items():
        table.setdefault(name, {})[key] = value
    return {**texts, SETTINGS: toml_text(table)}


def faults_of(said, word):
    return {line for line in said.lines() if word in line and re.match(r'\S+:', line)}


def named_in(said, drawn):
    return next((one for one in drawn if re.search(r'\[%s\S*\]?.*\b%s\b' % one, said.text)), None)


def checked(world, texts, drawn, check, before):
    left = dict(drawn)
    while True:
        root = world.folder('project', project_of(with_settings(texts, left)))
        said = world.run(root, check)
        found = faults_of(said, CHECKS[check])
        refused = said.status and not found and named_in(said, left)
        if not refused:
            need_end(said, check)
        if found >= before:
            return len(left)
        claim(refused, '%s: %s loses %s: %s' % (STAYS, check, sorted(before - found), said.text[-2500:]))
        del left[refused]


def project_of(texts):
    return Project('planted', (), tuple(texts.items()))


def holds(draw, world):
    texts = {**files_of(draw_project(draw.inner('project'), least=2)), **PLANTED}
    root, drawn = world.folder('project', project_of(texts)), drawn_settings(draw)
    before = {check: faults_of(world.checked(root, check), word) for check, word in CHECKS.items()}
    claim(all(before.values()), '%s: %s' % (FOUND, before))
    counts = [checked(world, texts, drawn, check, before[check]) for check in CHECKS]
    return repr((sorted(drawn.items()), counts))
