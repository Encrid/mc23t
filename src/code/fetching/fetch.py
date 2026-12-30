# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""fetch gets zig, the tools that each language of the project needs, and the
sources of the project. With --llvm it gets LLVM too, for clang_tidy and for
--sanitize. With --tests it gets what the cases of a language need, so the
cache of the CI holds it.

language_values  What a build must know about the tools of each language.
sources          The stamp of a source has the sha256 of the archive and of
                 each patch, so a changed patch gets the source again. Without
                 fetching, a source that is not there stops the tool.
"""
from pathlib import Path

from core.arguments import arguments
from core.file_classes import languages_in
from core.files import sha256
from core.languages import LANGUAGES, language_module
from core.report import die, known
from core.settings import config_of
from core.variables import expand, located, this_target, variables
from fetching.patches import patched
from fetching.pins import fetch_pin
from fetching.unpack import fetched


def language_values(config, values):
    found = {}
    for language in sorted(languages_in(Path(values['root']))):
        module = language_module(language, 'tool_values')
        found.update(module.tool_values(config, values) if module else {})
    return found


def sources(config, values, fetching):
    for source in config.get('source', []):
        known(source, 'source', 'a source')
        into, patches = located(source['into'], values), [located(p, values) for p in source.get('patches', [])]
        tree, stamp = into / expand(source.get('top', ''), values), expand(source['sha256'], values)
        values[source['name']] = tree.as_posix()
        stamp = ' '.join([stamp] + [sha256(patch.read_bytes()) for patch in patches]
                         + [expand(source.get('top', ''), values)] * bool(patches and '{' in source.get('top', '')))
        if (into / 'fetched.txt').is_file() and (into / 'fetched.txt').read_text(encoding='utf-8') == stamp:
            continue
        if not fetching:
            die('%s is not fetched as project.toml states: run fetch' % source['name'])
        url = expand(source['url'], values)
        fetched(url if '://' in url else located(url, values).as_uri(), stamp.split(' ')[0], into, config['fetch'])
        if 'top' in source and not tree.is_dir():
            die('%s: the archive has no folder %s' % (source['name'], expand(source['top'], values)))
        for patch in patches:
            patched(tree, patch)
        (into / 'fetched.txt').write_text(stamp, encoding='utf-8')


def main():
    args = arguments(toolchain='--toolchain', llvm='--llvm', tests='--tests')
    config = config_of(args.root, args.toolchain)
    home = this_target(config['targets']) or die('fetch runs on a machine of a target')
    if args.llvm:
        print(fetch_pin(config, 'llvm', home).as_posix())
    zig = fetch_pin(config, 'zig', home).as_posix()
    print(zig)
    for language in sorted(languages_in(args.root)):
        row = LANGUAGES[language]
        for name in row.get('fetch', []) + row.get('tests', []) * args.tests:
            fetch_pin(config, name, home)
    for one in config['targets'] if args.llvm else []:
        sources(config, variables(config, args, one, zig), True)
    target = args.target or home
    if target not in config['targets']:
        die('no target %s; the targets: %s' % (target, ' '.join(config['targets'])))
    values = variables(config, args, target, zig)
    sources(config, values, True)
