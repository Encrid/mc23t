# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""new makes the files of a new project, with 1 small program and its case.

    python project.py new <folder>
        --repository https://github.com/<owner>/<name> --holder <name>
        --license AGPL-3.0-only

The project passes each check from the first day, so a fault is always new.

main       It never writes into a folder that holds something, since it could
           hide a file of a person.
LANGUAGES  The files that only 1 language needs.
NAME       The name is also the name of a program, so it is in snake_case.
"""
import argparse
import datetime
import re
import sys
from pathlib import Path

from core.folders import HERE, SOURCE
from core.report import die
from core.settings import config_of

NAME = re.compile(r'https://[^/\s]+/[^/\s]+/([a-z][a-z0-9_]*)')
BAR = '=' * 79
SETTINGS = '''[project]
name = "{name}"
license = "{license}"
{languages}notice = ["SPDX-FileCopyrightText: <year> <holder>", "", "SPDX-License-Identifier: {license}"]
targets = [{targets}]

[test]
timeout = 60
copies = 1
'''
README = '''# {name}

What the project does, in 1 line.

## Security

Report a vulnerability in private: {repository}/security/advisories/new.

## Install

Python 3.11.4 or a later version, and git.

## Usage

```sh
python project.py fetch
python project.py build
python project.py test
python project.py check
```

## Contributing

Report a bug or ask for a change in an issue: {repository}/issues.

The rules of the code, the documents and the tests: https://github.com/Encrid/mc23t#guidelines.

## License

{license}. The file `license` holds the text.
'''
ARTIFACT = '''[[artifact]]
name = "{name}"
kind = "program"
sources = ["src/main.c"]
'''
C_SOURCE = '''/*
** SPDX-FileCopyrightText: {year} {holder}
**
** SPDX-License-Identifier: {license}
*/

/*
{bar}

main writes the name of the project.

{bar}
*/

#include <stdio.h>

int main(void)
{{
    return (printf("{name}\\n") < 0);
}}
'''
CASE = '''code = ["src/main.c"]

[[case]]
name = "the program writes the name of the project"
run = ["{{out}}/{name}{{exe}}"]
process = "status"
kind = "whole"
catches = "a program that does not start on this target"
claims = {{ status = 0, line = ["{name}"] }}
false = {{ run = ["{{python}}", "-c", "print()"] }}
'''
CSHARP_ARTIFACT = '''[[artifact]]
name = "{name}"
kind = "csharp_program"
sources = ["src/*.cs"]
'''
CSHARP_SOURCE = '''// SPDX-FileCopyrightText: {year} {holder}
//
// SPDX-License-Identifier: {license}

/*
{bar}

	Program writes the name of the project.

{bar}
*/

using System;

namespace {title};

public static class Program
{{
	public static void Main()
	{{
		Console.WriteLine( "{name}" );
	}}
}}
'''
LANGUAGES = {
    'c': {'.toolchain/config/artifacts.toml': ARTIFACT, 'src/main.c': C_SOURCE, 'tests/cases/main.toml': CASE},
    'csharp': {'.toolchain/config/artifacts.toml': CSHARP_ARTIFACT, 'src/Program.cs': CSHARP_SOURCE,
               'tests/cases/main.toml': CASE.replace('src/main.c', 'src/Program.cs').replace(
                   '"{{out}}/{name}{{exe}}"', '"{{csharp_run}}", "{{out}}/{name}.dll"')},
}


def license_text(name):
    folder = SOURCE / 'checks' / 'project' / 'licenses'
    path = folder / (re.sub(r'\W', '_', name.lower()) + '.txt')
    return path.read_text(encoding='utf-8') if path.is_file() else die(
        'no text of the license %s; the texts: %s' % (name, ' '.join(sorted(one.stem for one in folder.iterdir()))))


def new_options():
    ap = argparse.ArgumentParser(prog='project.py new', allow_abbrev=False)
    ap.add_argument('folder', type=Path)
    for name in ('--repository', '--holder', '--license'):
        ap.add_argument(name, required=True)
    ap.add_argument('--language', choices=sorted(LANGUAGES), default='c')
    return ap.parse_args()


def main():
    args = new_options()
    named = NAME.fullmatch(args.repository) or die('--repository is https://<host>/<owner>/<name>, with the name in '
                                                   'snake_case')
    if args.folder.exists() and any(args.folder.iterdir()):
        die('%s holds files, and new makes a project only in an empty folder' % args.folder)
    values = {'name': named.group(1), 'repository': args.repository, 'holder': args.holder, 'license': args.license,
              'title': named.group(1).title().replace('_', ''),
              'languages': '' if args.language == 'c' else 'languages = ["%s"]\n' % args.language,
              'year': datetime.date.today().year, 'bar': BAR,
              'targets': ', '.join('"%s"' % one for one in config_of(HERE, True)['targets'])}
    texts = {name: text.format(**values) for name, text in {
        '.toolchain/project.toml': SETTINGS, 'readme.md': README, **LANGUAGES[args.language]}.items()}
    texts['license'] = license_text(args.license)
    texts.update({name: (HERE / name).read_text(encoding='utf-8') for name in ('.gitattributes', '.gitignore')})
    for name, text in texts.items():
        path = args.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8', newline='\n')
    sys.stdout.write('made %s: %d files\n' % (args.folder.as_posix(), len(texts)))
