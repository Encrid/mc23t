# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""dotnet_sdk gets the SDK of .NET and the analyzers for a project with C#, and
gives their places to a build.

The version of the compiler is in its path. So a new one is a new input of
each step, and each step runs again.

usings_file    The namespaces that an engine opens in each file. Its name has
               the digest of its text, so a build sees a change.
dotnet_values  The libraries of [csharp] references are those of an engine or
               of another maker. A project can name them with a pattern.
dotnet_env     The SDK writes to the folder of the user, and changes its PATH.
               With these variables, it writes only to the output folder.
"""
import os
from pathlib import Path

from building.unpack import STAMP, made_whole, one_run
from core.files import sha256
from core.report import die
from core.settings import languages_of, pinned_folder
from core.variables import expanded

PROGRAM = 'dotnet.exe' if os.name == 'nt' else 'dotnet'
CSHARP = 'csharp'


def pinned_found(pin, digests, file):
    folder = pinned_folder(pin)
    stamp = folder / STAMP
    return folder if stamp.is_file() and stamp.read_text(encoding='utf-8') in digests \
        and (folder / file).is_file() else None


def dotnet_found(config):
    pin = config['dotnet']
    return pinned_found(pin, [archive['sha512'] for archive in pin['archives'].values()], PROGRAM)


def analyzers_found(config):
    pin = config['csharp_guidelines']
    return pinned_found(pin, [pin['sha256']], pin['file'])


def fetch_one(url, digest, folder, config, found):
    with one_run(folder):
        if not found(config):
            made_whole(url, digest, folder, config['fetch'], lambda: found(config))
    return found(config) or die('%s does not hold what its pin states' % url)


def fetch_dotnet(config, home):
    if CSHARP not in languages_of(config):
        return
    pin, rules = config['dotnet'], config['csharp_guidelines']
    archive = pin['archives'].get(home) or die('the SDK of .NET is fetched on a machine that runs a target')
    if not dotnet_found(config):
        fetch_one(pin['url'].format(version=pin['version'], **archive), archive['sha512'], pinned_folder(pin), config,
                  dotnet_found)
    if not analyzers_found(config):
        fetch_one(rules['url'].format(version=rules['version']), rules['sha256'], pinned_folder(rules), config,
                  analyzers_found)


def libraries_of(root, patterns):
    found = []
    for pattern in patterns:
        path = Path(root) / pattern
        mine = sorted(one.as_posix() for one in path.parent.glob(path.name) if one.is_file())
        found += mine or die('[csharp] references: %s names no file. If fetch gets it, run fetch' % pattern)
    return found


def usings_file(config, values):
    text = ''.join('global using %s;\n' % name for name in config.get('csharp', {}).get('usings', []))
    path = Path(values['build']) / 'csharp_program' / ('usings_%s.cs' % sha256(text.encode())[:16])
    if text and not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8', newline='\n')
    return [path.as_posix()] if text else []


def dotnet_values(config, values):
    if CSHARP not in languages_of(config):
        return {}
    sdk = dotnet_found(config) or die('.NET %s is not fetched: run fetch' % config['dotnet']['version'])
    rules = analyzers_found(config) or die('the analyzers of C# are not fetched: run fetch')
    whole = sdk / 'sdk' / config['dotnet']['version']
    packs = sorted((sdk / 'packs' / 'Microsoft.NETCore.App.Ref').glob('*/ref/net*'))
    system = [path.as_posix() for path in sorted(packs[-1].glob('*.dll'))]
    more = libraries_of(values['root'], expanded(config.get('csharp', {}).get('references', []), values))
    return {'dotnet': (sdk / PROGRAM).as_posix(), 'csc': (whole / 'Roslyn' / 'bincore').as_posix(),
            'analyzers': (whole / 'Sdks' / 'Microsoft.NET.Sdk').as_posix(), 'guidelines': rules.as_posix(),
            'csharp_usings': usings_file(config, values), 'system_libraries': system,
            'libraries': more, 'references': ['-r:' + one for one in system + more]}


def dotnet_env(config, values):
    sdk, home = pinned_folder(config['dotnet']), Path(values['build']) / 'dotnet_home'
    return {**os.environ, 'DOTNET_ROOT': str(sdk), 'DOTNET_CLI_HOME': str(home), 'NUGET_PACKAGES': str(home / 'nuget'),
            'DOTNET_CLI_TELEMETRY_OPTOUT': '1', 'DOTNET_NOLOGO': '1', 'DOTNET_GENERATE_ASPNET_CERTIFICATE': 'false',
            'DOTNET_ADD_GLOBAL_TOOLS_TO_PATH': 'false', 'MSBUILDDISABLENODEREUSE': '1',
            'UseSharedCompilation': 'false'}
