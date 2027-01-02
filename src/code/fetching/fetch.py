# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""fetch gets zig, the tools that each language of the project needs, and the
sources of the project. With --llvm it gets LLVM too, for clang_tidy and for
--sanitize. With --tests it gets what the cases of a language need, so the
cache of the CI holds it. With --toolchain it gets what the tests of the tools
need, and these have code of each language. It compiles the C runtime of each
target too. With --share it leaves out LLVM if no case of the share needs it.

language_values  What a build must know about the tools of each language.
sources          The stamp of a source has the sha256 of the archive and of
                 each patch, and the folder that gets the patches. So a change
                 of one of them gets the source again. Without fetching, a
                 source that is not there stops the tool. 2 runs of fetch do
                 not write the same source, since 1 run holds the folder.
placed           A new source removes its old folder. So THIRD holds all of
                 them, and each place is known before the first one changes.
license_paths    The first file is the license of the source itself. Each other
                 one is that of code of others in the same archive.
licenses_there   The archive can move a license in a new version. So each run
                 looks for the files.
SHORT            A person reads this at the first command that a project needs.
"""
from pathlib import Path

from core.arguments import arguments
from core.file_classes import languages_in
from core.files import read_whole, sha256, write_whole
from core.languages import LANGUAGES, language_module
from core.locks import folder_held
from core.machine import SYSTEM
from core.own_writes import need_own, own_path
from core.report import die
from core.settings import config_of
from core.shares import llvm_needed, cases_of_share
from core.variables import expand, given_variable, located, target_of, this_target, variables
from fetching.c_runtime import runtimes_made
from fetching.patches import patched
from fetching.pins import fetch_pin, pin_found
from fetching.same_sources import lists_renewed
from fetching.unpack import STAMP, fetched, put_in_place
from syntax.c.possible_names import headers_read


def language_values(config, values):
    found = {}
    for language in languages_in(Path(values['root'])):
        module = language_module(language, 'tool_values')
        found.update(module.tool_values(config, values) if module else {})
    return found


THIRD = '{build}/third_party'
SHORT = 'Windows has LongPathsEnabled off, so a tool can lose a path of 260 letters or more: docs/toolchain.md'


def license_paths(source, values):
    stated = source['license']
    return [located(path, values) for path in ([stated] if isinstance(stated, str) else stated)]


def licenses_there(source, values):
    paths = license_paths(source, values) or die('%s names no file of a license' % source['name'])
    for path in paths:
        if not path.is_file():
            die('%s has no license at %s: its key license names the file' % (source['name'], path.as_posix()))


def is_fetched(into, stamp):
    return (into / STAMP).is_file() and read_whole(into / STAMP).decode() == stamp


def placed(config, values):
    found = []
    for source in config.get('source', []):
        into = own_path(located(source['into'], values), located(THIRD, values))
        tree = into / expand(source.get('top', ''), values)
        need_own(tree / STAMP, into)
        given_variable(values, source['name'], tree.as_posix(), 'a [[source]]')
        found.append((source, into, tree))
    return found


def sources(config, values, fetching):
    for source, into, tree in placed(config, values):
        patches, stamp = [located(p, values) for p in source.get('patches', [])], expand(source['sha256'], values)
        stamp = ' '.join([stamp, *(sha256(patch.read_bytes()) for patch in patches)]
                         + ([expand(source['top'], values)] if 'top' in source else []))
        if fetching and not is_fetched(into, stamp):
            folder_held(Path(values['build']).resolve())
        if is_fetched(into, stamp):
            licenses_there(source, values)
            continue
        if not fetching:
            die('%s is not fetched as project.toml states: run fetch' % source['name'])
        url = expand(source['url'], values)
        fresh = fetched(url if '://' in url else located(url, values).as_uri(), stamp.split(' ')[0], into,
                        config['fetch'])
        finish_source(source, fresh, fresh / tree.relative_to(into), patches, stamp)
        put_in_place(into, fresh)
        licenses_there(source, values)


def finish_source(source, fresh, tree, patches, stamp):
    if not tree.is_dir():
        die('%s: the archive has no folder %s' % (source['name'], tree.relative_to(fresh).as_posix()))
    for patch in patches:
        patched(tree, patch)
    write_whole(fresh / STAMP, stamp)


def pins_needed(config, args):
    here, every = languages_in(args.root), args.toolchain
    stated = [name for name, pin in config['pins'].items() if 'option' in pin and getattr(args, pin['option'])]
    return dict.fromkeys(stated + ['zig'] + [
        name for language, row in sorted(LANGUAGES.items()) if every or language in here
        for name in row.get('fetch', []) + row.get('tests', []) * args.tests])


def main():
    args = arguments('--target', '--debug', '--sanitize', '--out', '--set', '--share',
                     toolchain='--toolchain', llvm='--llvm', tests='--tests')
    if not SYSTEM.long_paths():
        print(SHORT)
    args.tests = args.tests or args.toolchain
    config = config_of(args.root, args.toolchain)
    home = this_target(config['targets']) or die('fetch runs on a machine of a target')
    args.llvm = args.llvm or args.share is not None and llvm_needed(
        config, home, cases_of_share(args.root, config, args.share))
    target, unpacks = target_of(config, args), not pin_found(config, 'zig')
    found = {name: fetch_pin(config, name, home).as_posix() for name in pins_needed(config, args)}
    print('\n'.join(found.values()))
    zig = found['zig']
    if unpacks:
        kept, left = lists_renewed(args.root, zig, config['pins']['zig']['version'])
        print('zig keeps the objects of %d sources' % kept)
        print('%d lists of zig stay as they are, since nothing can write them now\n' % left * bool(left), end='')
    if args.toolchain or any('headers' in LANGUAGES[one] for one in languages_in(args.root)):
        print('the headers of zig are read' if headers_read(zig, config['targets']) else 'zig has no headers of C')
    for one in config['targets'] if args.llvm else []:
        sources(config, variables(config, args, one, zig), True)
    values = variables(config, args, target, zig)
    sources(config, values, True)
    if args.toolchain:
        runtimes_made(config, args, zig)
