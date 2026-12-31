# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""owned_objects: the tools know which types of .NET free an object that their
constructor gets.

A program of C# makes each such type that is public, disposes it, and looks at the inner
object. It asks Freeing of the tools the same, so a new .NET that has 1 more type, or
that does something else, breaks the rule. The seed draws the order of the types.

OPEN       A type that can do both, and no parameter with a word decides it. Freeing
           says nothing there, and the report of the leaks names the place.
UNTRIED    A type that no program can make here, with the reason.
ELSEWHERE  The ends of the names that only the other system has. The run on that system
           tries them.
"""
import re
import sys
from pathlib import Path

from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

KNOWN = 'the tools know who frees the object in each type of .NET'
TRIED = 'each type of .NET is tried, or a row says why not'
TRUE = 'each row about a type of .NET is still true'
CLAIMS = KNOWN, TRIED, TRUE
FREEING = 'syntax/csharp/change/Freeing.cs'
FAULTS = {
    'a type that frees its object is not in the list': (FREEING, ' or "XmlValidatingReader"', '', KNOWN),
    'a type that frees nothing is in the list': (
        FREEING, '"BufferedStream" or', '"BufferedStream" or "UnmanagedMemoryStream" or', KNOWN),
    'nobody knows what a word says': (
        FREEING, '"disposeHandler" or "ownsSocket" => Owner.Outer', '"disposeHandler" or "ownsSocket" => Owner.Code',
        KNOWN)}
OPEN = {'System.Reflection.PortableExecutable.PEReader': 'a value of PEStreamOptions decides it'}
KEY = 'no function gives a key with this algorithm for it'
UNTRIED = {
    'System.IO.IsolatedStorage.IsolatedStorageFileStream': 'its files are in a folder of the person',
    **{'System.Security.Cryptography.%s' % name: KEY for name in (
        'AesCng', 'CompositeMLDsaCng', 'CompositeMLKemCng', 'MLDsaCng', 'MLDsaOpenSsl', 'MLKemCng', 'MLKemOpenSsl',
        'SlhDsaCng', 'SlhDsaOpenSsl', 'X25519DiffieHellmanCng', 'X25519DiffieHellmanOpenSsl')}}
ELSEWHERE = re.compile(r'OpenSsl$' if sys.platform == 'win32' else r'Cng$|\.WindowsIdentity$|\.SafeNCrypt')
ENDS = 'freed', 'stays'


def project_of(order, name, world):
    tools = world.tools.home / 'src' / 'code' / 'syntax' / 'csharp' / 'change'
    texts = Path(__file__).with_suffix('.cs'), tools / 'Freeing.cs', tools / 'Owner.cs'
    files = {'tests/trial/' + path.name: path.read_text(encoding='utf-8') for path in texts}
    files['.toolchain/config/artifacts.toml'] = toml_text({'artifact': [
        {'name': 'trial', 'kind': 'program', 'test': True, 'sources': [*files]}]})
    files['tests/cases/main.toml'] = 'code = ["tests/trial/*"]\n' + toml_text({'case': [
        {'name': 'trial', 'run': ['{csharp_run}', '{out}/trial.dll', '{case}/owned.txt', str(order)],
         'process': 'command', 'kind': 'whole', 'catches': 'a type that frees its object',
         'claims': {'status': 0, 'line': ['done']},
         'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'}}]})
    return Project(name, (), tuple(files.items()))


def broken(line):
    name, _, _, said, got = line.split('\t')
    kind = name.partition('(')[0]
    if got not in ENDS:
        elsewhere = got.startswith('PlatformNotSupportedException') and ELSEWHERE.search(kind)
        return None if kind in UNTRIED or elsewhere else TRIED
    if kind in UNTRIED:
        return TRUE
    return None if said == got or (said == 'unknown' and (got == 'stays' or kind in OPEN)) else KNOWN


def holds(draw, world):
    order = draw.below(1 << 30)
    root = world.folder('project', project_of(order, draw.word(), world))
    world.need_good(root, 'test')
    lines = next((root / 'build').rglob('owned.txt')).read_text(encoding='utf-8').splitlines()
    wrong = [(name, line) for name, line in ((broken(line), line) for line in lines) if name]
    freed = {line.partition('(')[0] for line in lines if line.endswith('\tfreed')}
    wrong += [(TRUE, name) for name in {*OPEN} - freed]
    wrong += [(TRUE, name) for name in {*UNTRIED} - {line.partition('(')[0] for line in lines}]
    claim(not wrong, *('%s: %s' % one for one in wrong))
    return '\n'.join([str(order), *lines])
