# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""new makes the files of a new project, with a small program and its case for
each language.

    python project.py new <folder>
        --repository https://github.com/<owner>/<name> --holder <name>
        --license AGPL-3.0-only --language <language>

The project passes each check from the first day, so a fault is always new.

quoted_words
      The case runs a program from the output of the build. The proof of the
      package runs the same one from the package.
own_commit
      The folder of the store has the hash of the commit as its name.
main  It never writes into a folder that holds something, since it could hide a
      file of a person.
programs_of
      Each language gives its first source: first_files in its folder. No
      language has a special place: the first one that the person names gives
      the program with the name of the project. Each further program also has
      its language in the name. For a language with libraries, `new` fetches
      its tools first, and refuses the name of a library.
ARTIFACT, CASE
      The program, and its case on a machine that can run it. The first files
      of a language can hold different ones.
NAME  The name is also the name of a program, so it is in snake_case. A longer
      name makes a line of the first source too long.
HOLDER
      The name stands in a comment of each file. So it has only characters of
      ASCII, no end of a comment, and no more than its line can hold.
"""
import datetime
import re
from pathlib import Path

from building.build_graph import PACKED, TAKEN, has_libraries, name_free
from checks.project.given_files import given_texts
from core.arguments import read_options
from core.folders import HERE, SOURCE
from core.git import answer, commit_named, repository
from core.languages import LANGUAGES, language_module
from core.own_writes import text_given
from core.report import die
from core.settings import config_of, tools_table
from core.variables import this_target
from fetching.pins import need_fetched

NAME = re.compile(r'https://[^/\s]+/[^/\s]+/([a-z][a-z0-9_]{0,39})')
HOLDER = re.compile(r'(?! )[ -)+-\[\]-~]{1,48}(?<! )')
BAR = '=' * 79
ADDRESS = 'https://github.com/Encrid/my_toolchain'
SETTINGS = '''[toolchain]
repository = "{address}"
commit = "{commit}"

[project]
name = "{name}"
license = "{license}"
notice = ["SPDX-FileCopyrightText: <year> <holder>", "", "SPDX-License-Identifier: {license}"]
targets = [{targets}]

[test]
timeout = 60

[package]
run = [
{proofs}
]
'''
README = '''# {name}

What the project does, in 1 line.

## Security

Report a vulnerability in private: {repository}/security/advisories/new.

## Install

Python and git. `project.py` names the version of Python that it needs, if yours is too old.

## Usage

```sh
python project.py fetch
python project.py build
python project.py test
python project.py check
```

## Contributing

Report a bug or ask for a change in an issue: {repository}/issues.

The rules of the code, the documents and the tests: {address}#guidelines.

## License

{license}. The file `license` holds the text.
'''
ARTIFACT = '''[[artifact]]
name = "{name}"
kind = "program"
sources = ["src/*{ending}"]
'''
CASE = '''code = ["{source}"]

[[case]]
name = "the program writes the name of the project"
run = [{run}]
process = "status"
kind = "whole"
catches = "a program that does not start on this target"
claims = {{ status = 0, line = ["{name}"] }}
false = {{ run = ["{{python}}", "-c", "print()"], breaks = "line" }}
'''


def own_commit():
    if not repository(HERE):
        return HERE.name
    if answer(HERE, 'status', '--porcelain'):
        die('the tools have a change that no commit holds, and a project names a commit')
    return commit_named(HERE, 'HEAD')


def license_text(name):
    folder = SOURCE / 'checks' / 'project' / 'licenses'
    path = folder / (re.sub(r'\W', '_', name.lower()) + '.txt')
    return path.read_text(encoding='utf-8') if path.is_file() else die(
        'no text of the license %s; the texts: %s' % (name, ' '.join(sorted(one.stem for one in folder.iterdir()))))


def new_options():
    known = [name for name in LANGUAGES if language_module(name, 'first_files')]
    return read_options([
        ('folder', {'type': Path}),
        *((name, {'required': True}) for name in ('--repository', '--holder', '--license')),
        ('--language', {'choices': known, 'required': True, 'action': 'append'})],
        prog='project.py new', allow_abbrev=False)


def quoted_words(command, name):
    return ', '.join('"%s"' % word.replace('{name}', name) for word in command)


def programs_of(config, languages, values):
    twice = [language for at, language in enumerate(languages) if language in languages[:at]]
    if twice:
        die('--language %s comes 2 times, and a project gets 1 program of each language' % twice[0])
    texts, artifacts, proofs = {}, [], []
    for language in languages:
        first, name = language_module(language, 'first_files'), values['name']
        name += '_' + language if texts else ''
        for pin in LANGUAGES[language]['fetch'] if has_libraries(language) else []:
            need_fetched(config, pin, this_target(config['targets']))
        name_free(config, language, name)
        mine = {**values, 'name': name, 'title': name.title().replace('_', ''), 'source': first.SOURCE,
                'ending': Path(first.SOURCE).suffix}
        mine['run'] = quoted_words(first.RUN, name)
        artifacts.append(getattr(first, 'ARTIFACT', ARTIFACT).format(**mine))
        texts['tests/cases/%s.toml' % (language if texts else 'main')] = getattr(first, 'CASE', CASE).format(**mine)
        texts[first.SOURCE] = first.TEXT.format(**mine)
        proof = quoted_words(getattr(first, 'PROOF', first.RUN), name)
        proofs.append('    { run = [%s], claims = { status = 0, line = ["%s"] } },' % (
            proof.replace('{out}', '{package}'), getattr(first, 'LINE', name)))
    values['proofs'] = '\n'.join(proofs)
    return {'.toolchain/config/artifacts.toml': '\n'.join(artifacts), **texts}


def main():
    args = new_options()
    named = NAME.fullmatch(args.repository) or die('--repository is https://<host>/<owner>/<name>, with the name in '
                                                   'snake_case and at most 40 characters')
    if named.group(1) in TAKEN + PACKED:
        die('the tools have an output with the name %s, so no project can have it: %s' % (
            named.group(1), ' '.join(sorted(TAKEN + PACKED))))
    if not HOLDER.fullmatch(args.holder):
        die('--holder is 1 to 48 characters of ASCII, with no * and no \\, and no space at an end: %s'
            % ascii(args.holder))
    if args.folder.exists() and any(args.folder.iterdir()):
        die('%s holds files, and new makes a project only in an empty folder' % args.folder)
    config = config_of(HERE, True)
    values = {'name': named.group(1), 'repository': args.repository, 'holder': args.holder, 'license': args.license,
              'address': ADDRESS, 'commit': own_commit(), 'year': datetime.date.today().year, 'bar': BAR,
              'targets': ', '.join('"%s"' % one for one in config['targets'])}
    texts = programs_of(config, args.language, values)
    texts = {'.toolchain/project.toml': SETTINGS.format(**values), 'readme.md': README.format(**values), **texts}
    texts['license'] = license_text(args.license)
    texts.update({name: (HERE / name).read_text(encoding='utf-8') for name in ('.gitattributes', '.gitignore')})
    pin = {'repository': ADDRESS, 'commit': values['commit']}
    texts.update(given_texts({'toolchain': pin, 'branches': tools_table()['branches']}, False))
    for name, text in texts.items():
        text_given(args.folder / name, text)
    print('made %s: %d files' % (args.folder.as_posix(), len(texts)))
