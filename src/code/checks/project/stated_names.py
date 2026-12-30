# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""stated_names finds each name that nothing has: in the settings, in the case
files and in the uses of the code. A tool that looks for it finds nothing, and
is silent.

files_named  Each path and each pattern that must name a file of the project.
calls_named  A function whose calls a test counts or refuses. If no code writes
             that name, the test counts nothing.
of_cases     code of a case file, and the files that a case takes. A name with
             a variable is known only in the run, which stops if it is wrong.
"""
import re
import tomllib
from pathlib import Path

from building.build_setup import ready
from building.project_parts import artifacts
from building.step_inputs import output_of
from core.arguments import arguments
from core.file_classes import CODE, TEST, taken
from core.files import files
from core.languages import LANGUAGES, language_module
from core.report import report
from core.settings import tables
from core.variables import expanded

WORD = re.compile(r'\w+')


def files_named(config, values):
    package = config.get('package', {})
    yield '[check] init', config.get('check', {}).get('init', [])
    yield '[branch_coverage] cuts', config.get('branch_coverage', {}).get('cuts', [])
    yield '[package] proof', [package['proof']] if package.get('proof') else []
    yield '[package] include', [folder + '/**/*' for folder in expanded(package.get('include', []), values)]
    for language in LANGUAGES:
        yield '[%s] rules' % language, config.get(language, {}).get('rules', [])


def links_named(config, values):
    made = {output_of(config, values, artifact)[1].resolve() for artifact in artifacts(config)}
    return [path for path in expanded(config.get('package', {}).get('link', []), values)
            if not path.startswith('-') and Path(values['root'], path).resolve() not in made
            and not Path(values['root'], path).is_file()]


def calls_named(config, values):
    for table in tables(config, values, 'fail'):
        yield '[fail.calls]', table.get('calls', {})
    for table in tables(config, values, 'leaks'):
        yield '[leaks] memory', table.get('memory', [])
        yield '[leaks] disposables', table.get('disposables', [])
        yield '[leaks.pairs]', [name for pair in table.get('pairs', {}).items() for name in pair]
        for kind, acts in table.get('kinds', {}).items():
            yield '[leaks.kinds.%s]' % kind, [name for names in acts.values() for name in names]


def of_cases(config, root):
    made = {artifact['name'] for artifact in artifacts(config)}
    for path in files(root, [config['test'].get('cases', 'tests/cases') + '/**/*.toml']):
        table = tomllib.loads((root / path).read_text(encoding='utf-8'))
        yield path + ': code', table.get('code') or []
        for case in table.get('case', []):
            for use in (case, case.get('false', {}) if isinstance(case.get('false'), dict) else {}):
                held = [item for items in use.get('folders', {}).values() for item in items]
                yield '%s: %s' % (path, case['name']), [item for item in held if '{' not in item and item not in made]


def main():
    args = arguments()
    config, values = ready(args)
    root = Path(values['root'])
    words = {word for path in taken(root, (CODE, TEST))
             for word in WORD.findall((root / path).read_text(encoding='utf-8'))}
    paths, calls = [*files_named(config, values), *of_cases(config, root)], list(calls_named(config, values))
    found = ['%s names %s, and no file of the project has that name' % (where, name)
             for where, names in paths for name in names if not files(root, [name])]
    found += ['[package] link names %s, which is no file and no artifact' % path
              for path in links_named(config, values)]
    found += ['%s names %s, and no code of the project writes that name' % (where, name)
              for where, names in calls for name in names if name.rpartition('.')[2] not in words]
    found += [fault for language in LANGUAGES if language_module(language, 'file_uses')
              for fault in language_module(language, 'file_uses').unknown(args, taken(root, (CODE, TEST), (language,)))]
    report(sorted(set(found)), sum(len(names) for _, names in paths + calls), 'names', 'the settings name nothing')
