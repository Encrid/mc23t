# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""no_version: a tool that has no version for this machine says so. No other
version takes its place.

The rule takes the archive of this machine out of 1 pin, in a copy of the tools.
A command of a project that needs the pin must end with the name and the version
of the tool, and must build nothing.

NEEDS   The pins that a project of a language needs.
"""
import platform
import re

from projects.claims import claim
from projects.put_files import put_text
from projects.small_projects import draw_project

TOLD = 'a command says that the pin has no archive for this PC'
CLAIMS = TOLD, 'a command builds nothing without its pin', 'the pin has an archive for this PC'
FAULTS = {
    'nobody looks if the pin has an archive for this PC': (
        'fetching/pins.py', "    if home and home not in pin.get('archives', {home: None}):", '    if False:',
        "KeyError: '", TOLD)}
NEEDS = {'c': ('zig',), 'cxx': ('zig',), 'csharp': ('zig', 'dotnet'), 'slang': ('zig', 'slangc')}
STORES = {'no_' + pin: ('archives', pin) for pins in NEEDS.values() for pin in pins}
HOME = '%s-%s' % ('aarch64' if platform.machine().lower() in ('arm64', 'aarch64') else 'x86_64',
                  'windows-gnu' if platform.system() == 'Windows' else 'linux-gnu')


def without_archive(tools, pin):
    path = tools.home / 'src' / 'code' / 'toolchain.toml'
    text = path.read_text(encoding='utf-8')
    head, start, rest = text.partition('[pins.%s.archives]\n' % pin)
    table, end, after = rest.partition('\n[')
    less = re.sub(r'(?m)^"?%s"? = .*\n?' % re.escape(HOME), '', table)
    claim(start and less != table, 'the pin has an archive for this PC: not %s for %s' % (pin, HOME))
    put_text(path, head + start + less + end + after)
    return re.search(r'(?ms)^\[pins\.%s\].*?^version = "([^"]+)"' % pin, text)[1]


def holds(draw, world):
    pairs = [(language, pin) for language, pins in NEEDS.items() for pin in pins]
    language, pin = pairs[int(draw.seed) % len(pairs)]
    tools = world.tools.copied(world.place / 'tools')
    version = without_archive(tools, pin)
    root = world.folder('project', draw_project(draw, languages=(language,)))
    for words in (('fetch',), (draw.pick(('build', 'test', 'pack')),)):
        said = tools.with_store('no_' + pin).run(root, *words)
        told = '%s has no archive for %s' % (version, HOME) in said.text and 'Traceback' not in said.text
        claim(said.status and told,
              '%s: not %s with no %s for %s: %s' % (TOLD, words[0], pin, HOME, said.text[-2000:]))
        made = sorted(world.outputs(root))
        claim(not made, 'a command builds nothing without its pin: %s with no %s: %s' % (words[0], pin, made))
    return repr((language, pin, version))
