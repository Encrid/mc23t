# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""stated_names finds each name that nothing has: in the settings, in the case
files and in the uses of the code. A tool that looks for it finds nothing, and
is silent.

files_named  Each path and each pattern that must name a file of the project.
             An artifact can also name what a step makes, with a variable.
headers_of_package  A pattern for a header of the package that finds none. In a
             folder that the build makes, only pack knows it, and stops.
programs_of_package
             A package with no proof, or a program that no command of
             [package] run starts. The gate `test` runs pack for each project,
             so its day of the release is too late to say it.
own_paths    A user of the package gets no file of our folders, so a proof that
             reads one there proves nothing.
tests_linked  An artifact with test = true goes into no package. So no artifact
             that ships can link it, also if an old build has left its file.
unused_of    An output that nothing starts or loads can break, and no run tells
             it. So demand hides no artifact: a full run makes each one.
alone_of     The only artifact that compiles a file of src lets the checks read
             that file, also if no run starts it.
calls_named  A function whose calls a test counts or refuses. If no code writes
             that name, the test counts nothing.
of_cases     code of a case file, and the files that a case takes. A name with
             a variable is known only in the run, which stops if it is wrong.
"""
import re
from pathlib import Path

from building.build_setup import ready
from building.pack import bare_headers, unproved_package
from building.package_programs import programs_left
from building.project_parts import artifacts, views
from building.step_inputs import output_of
from core.arguments import OF_BUILD, arguments
from core.file_classes import CODE, TEST, taken
from core.files import files
from core.languages import LANGUAGES, language_module
from core.other_builds import globbed
from core.report import report
from core.settings import case_tables, tables
from core.variables import expanded

WORD = re.compile(r'\w+')


def files_named(config, values):
    package = config.get('package', {})
    yield '[branch_coverage] cuts', config.get('branch_coverage', {}).get('cuts', [])
    yield '[package] proof', [package['proof']] if package.get('proof') else []
    for language in LANGUAGES:
        yield '[%s] rules' % language, config.get(language, {}).get('rules', [])
    for use, patterns in config['test'].get('uses', {}).items():
        yield '[test] uses.%s' % use, patterns['files'] if isinstance(patterns, dict) else patterns
    for artifact in artifacts(config):
        for key in ('sources', 'inputs', 'beside'):
            names = [name for name in artifact.get(key, []) if '{' not in name]
            yield 'the artifact %s: %s' % (artifact['name'], key), names


def links_named(config, values):
    folders = expanded(config.get('package', {}).get('include', []), values)
    given = [('[package]', folder) for folder in folders]
    given += [('the artifact %s:' % artifact['name'], folder) for artifact in artifacts(config)
              for folder in artifact.get('include', []) if '{' not in folder]
    bare = ['%s include names %s, which is no folder with a file' % row for row in given
            if not any(path.is_file() for path in Path(values['root'], row[1]).rglob('*'))]
    made = {output_of(config, values, artifact)[1].resolve() for artifact in artifacts(config)}
    return bare + ['[package] link names %s, which is no file and no artifact' % path
                   for path in expanded(config.get('package', {}).get('link', []), values) if not path.startswith('-')
                   and Path(values['root'], path).resolve() not in made and not Path(values['root'], path).is_file()]


def tests_linked(config, values):
    rows = [(artifact, *output_of(config, values, artifact)) for artifact in artifacts(config)]
    tests = {output.resolve(): artifact['name'] for artifact, _, output in rows if artifact.get('test')}
    for artifact, mine, _ in rows:
        paths = [path for key in ('link', 'archives') for path in expanded(artifact.get(key, []), mine)]
        for name in [] if artifact.get('test') else [tests.get(Path(values['root'], path).resolve()) for path in paths]:
            if name:
                yield 'the artifact %s links %s, which is only for the tests: write test = true at both, or at none' % (
                    artifact['name'], name)


def programs_of_package(config, values):
    return [fault for view in views(config, None)
            for fault in unproved_package(view) or programs_left(view, values)]


def headers_of_package(config, values):
    out = Path(values['out']).resolve()
    return [text for start, text in bare_headers(config, values) if not start.resolve().is_relative_to(out)]


def own_paths(config, values):
    package, root = config.get('package', {}), Path(values['root'])
    return ['[package] %s names %s, a file of the project: the package itself must hold it' % (key, path)
            for key in ('include', 'link') for path in expanded(package.get(key, []), values)
            if (root / path).is_relative_to(root) and not (root / path).is_relative_to(Path(values['build']))]


def alone_of(root, rows):
    held = {name: {path for path in globbed(root, row) if path.startswith('src/')} for name, row in rows.items()}
    return {name for name, mine in held.items()
            if mine - {path for other, paths in held.items() if other != name for path in paths}}


def unused_of(config, values, words):
    root, rows = Path(values['root']), {artifact['name']: artifact for artifact in artifacts(config)}
    texts = [(root / path).read_text(encoding='utf-8') for path in files(
        root, [config['test'].get('cases', 'tests/cases') + '/**/*.toml'])]
    known = {name: words | {word for text in texts + [str(row) for other, row in rows.items() if other != name]
                            for word in WORD.findall(text)} for name, row in rows.items() if row.get('test')}
    idle = {name for name, said in known.items() if not set(WORD.findall(name)) <= said
            and name.upper().replace('-', '_') + '_PATH' not in said}
    return ['the artifact %s is only for the tests, and no case, no test and no artifact names it' % name
            for name in sorted(idle - alone_of(root, rows) if idle else [])]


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
    for path, table in case_tables(root, config):
        yield path + ': code', table.get('code') or []
        for case in table.get('case', []):
            for use in (case, case.get('false', {}) if isinstance(case.get('false'), dict) else {}):
                held = [item for items in use.get('folders', {}).values() for item in items]
                yield '%s: %s' % (path, case['name']), [item for item in held if '{' not in item and item not in made]


def main():
    args = arguments(*OF_BUILD)
    config, values = ready(args)
    root = Path(values['root'])
    words = {word for path in taken(root, (CODE, TEST))
             for word in WORD.findall((root / path).read_text(encoding='utf-8', errors='replace'))}
    paths, calls = [*files_named(config, values), *of_cases(config, root)], list(calls_named(config, values))
    found = ['%s names %s, and no file of the project has that name' % (where, name)
             for where, names in paths for name in names if not files(root, [name])]
    found += headers_of_package(config, values) + links_named(config, values) + own_paths(config, values)
    found += tests_linked(config, values)
    found += programs_of_package(config, values)
    found += unused_of(config, values, words)
    found += ['%s names %s, and no code of the project writes that name' % (where, name)
              for where, names in calls for name in names if name.rpartition('.')[2] not in words]
    found += [fault for language in LANGUAGES if language_module(language, 'file_uses')
              for fault in language_module(language, 'file_uses').unknown(args, taken(root, (CODE, TEST), (language,)))]
    report(sorted(set(found)), sum(len(names) for _, names in paths + calls), 'names', 'the settings name nothing')
