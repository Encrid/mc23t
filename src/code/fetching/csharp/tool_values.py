# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""tool_values gives a build the places of the SDK of .NET and of the analyzers.

The version of the compiler is in its path. So a new one is a new input of
each step, and each step runs again.

usings_file    The namespaces that an engine opens in each file. Its name has
               the digest of its text, so a build sees a change.
libraries_file The libraries of a folder can need each other. So a test program
               gets the path of each one there.
tool_values    The libraries of [csharp] references are those of an engine or
               of another maker. A project can name them with a pattern.
taken_names    .NET looks for a program or a library by its name alone, with no
               regard to case, and takes its own file first. So no output can
               have the name of a library of .NET, or that of its runtime. A
               name counts on each system, also if only 1 of them fails.
dotnet_env     The SDK writes to the folder of the user, and changes its PATH.
               With these variables, it writes only to the output folder. The
               SDK also needs no library of the system for the languages of
               people.
HOMES          Each name that .NET or NuGet reads for a folder of the user. On
               Linux, .NET puts the lock of a name into XDG_RUNTIME_DIR, or
               into HOME if a machine lacks that name. The folder must exist.
"""
import os
from pathlib import Path

from core.files import sha256, write_whole
from core.report import die
from core.settings import pinned_folder
from core.variables import expanded
from fetching.pins import need_pin, pinned


HOMES = ('DOTNET_CLI_HOME', 'HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA', 'XDG_CACHE_HOME', 'XDG_CONFIG_HOME',
         'XDG_DATA_HOME', 'XDG_RUNTIME_DIR', 'XDG_STATE_HOME')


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
    if text:
        write_whole(path, text)
    return [path.as_posix()] if text else []


def libraries_file(values, libraries):
    folders = dict.fromkeys(Path(one).parent for one in libraries)
    text = ''.join('%s\n' % path for folder in folders for path in sorted(map(Path.as_posix, folder.glob('*.dll'))))
    path = Path(values['build']) / 'csharp_program' / ('libraries_%s.txt' % sha256(text.encode())[:16])
    if text:
        write_whole(path, text)
    return path.as_posix() if text else ''


def tool_values(config, values):
    program, rules = pinned(config, 'dotnet'), pinned_folder(config['pins']['csharp_guidelines'])
    need_pin(config, 'csharp_guidelines')
    sdk = program.parent
    whole = sdk / 'sdk' / config['pins']['dotnet']['version']
    packs = sorted((sdk / 'packs' / 'Microsoft.NETCore.App.Ref').glob('*/ref/net*'), key=Path.as_posix)
    system = sorted(map(Path.as_posix, packs[-1].glob('*.dll')))
    more = libraries_of(values['root'], expanded(config.get('csharp', {}).get('references', []), values))
    return {'dotnet': program.as_posix(), 'csc': (whole / 'Roslyn' / 'bincore').as_posix(),
            'analyzers': (whole / 'Sdks' / 'Microsoft.NET.Sdk').as_posix(), 'guidelines': rules.as_posix(),
            'csharp_usings': usings_file(config, values), 'system_libraries': system,
            'libraries': more, 'libraries_file': libraries_file(values, more),
            'references': ['-r:' + one for one in system + more]}


def taken_names(config):
    sdk = pinned(config, 'dotnet').parent
    own, shared = sdk / 'packs' / 'Microsoft.NETCore.App.Ref', sdk / 'shared' / 'Microsoft.NETCore.App'
    found = [*own.glob('*/ref/net*/*.dll'), *shared.glob('*/System.Private.*.dll'), *shared.glob('*/*coreclr.*')]
    return {path.stem.lower().removeprefix('lib') for path in found}


def dotnet_env(config, values):
    sdk, home = pinned_folder(config['pins']['dotnet']), Path(values['build']) / 'dotnet_home'
    home.mkdir(parents=True, exist_ok=True)
    return {**os.environ, 'DOTNET_ROOT': str(sdk), **dict.fromkeys(HOMES, str(home)),
            'NUGET_PACKAGES': str(home / 'nuget'), 'DOTNET_CLI_TELEMETRY_OPTOUT': '1', 'DOTNET_NOLOGO': '1',
            'DOTNET_GENERATE_ASPNET_CERTIFICATE': 'false', 'DOTNET_ADD_GLOBAL_TOOLS_TO_PATH': 'false',
            'MSBUILDDISABLENODEREUSE': '1', 'UseSharedCompilation': 'false',
            'DOTNET_SYSTEM_GLOBALIZATION_INVARIANT': '1'}
