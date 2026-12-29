# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""fetch gets zig, the sources and the dependencies of the project, and writes
the hook of git.

zig_found   The zig of the folder counts only if its stamp, its files and its
            version are right. A zig on the path of the machine never counts.
llvm_found  LLVM is only for clang_tidy and for --sanitize.
sources     The stamp of a source has the sha256 of the archive and of each
            patch, so a changed patch gets the source again. Without fetching,
            a source that is not there stops the tool.
"""
import subprocess

from building import dependencies
from building.commit_hook import hooked
from building.download import mirrors_of
from building.patches import patched
from building.unpack import STAMP, fetched, made_whole, one_run
from core.arguments import arguments
from core.files import sha256
from core.folders import HERE
from core.report import die, known
from core.settings import config_of, zig_folder
from core.variables import expand, located, this_target, variables


def zig_found(zig):
    folder = zig_folder(zig)
    stamp = folder / STAMP
    pinned = {archive['sha256'] for archive in zig['archives'].values()}
    if not stamp.is_file() or stamp.read_text(encoding='utf-8') not in pinned:
        return None
    found = [p for p in folder.glob('*/zig*') if p.name in ('zig', 'zig.exe')]
    version = found and subprocess.run([str(found[0]), 'version'], capture_output=True, text=True).stdout.strip()
    return found[0].as_posix() if version == zig['version'] else None


def llvm_folder(llvm):
    return HERE / llvm['folder'].format(version=llvm['version'])


def llvm_found(llvm):
    folder = llvm_folder(llvm)
    stamp = folder / STAMP
    pinned = {archive['sha256'] for archive in llvm['archives'].values()}
    if not stamp.is_file() or stamp.read_text(encoding='utf-8') not in pinned:
        return None
    found = [path for path in folder.glob('*/bin/clang*') if path.name in ('clang', 'clang.exe')]
    return found[0].parent.as_posix() if found else None


def fetch_llvm(config, home):
    llvm = config['llvm']
    archive = llvm['archives'].get(home) or die('LLVM is pinned for %s only' % ', '.join(llvm['archives']))
    url = llvm['url'].format(version=llvm['version'], file=archive['file'])
    folder = llvm_folder(llvm)
    with one_run(folder):
        if not llvm_found(llvm):
            made_whole(url, archive['sha256'], folder, config['fetch'], lambda: llvm_found(llvm), llvm['keep'])
    return llvm_found(llvm) or die('the archive holds no clang %s' % llvm['version'])


def fetch_zig(config, home):
    zig = config['zig']
    archive = zig['archives'].get(home) or die('zig is fetched on a machine that runs a target')
    url = zig['url'].format(version=zig['version'], host=archive['host'], format=archive['format'])
    folder = zig_folder(zig)
    with one_run(folder):
        if not zig_found(zig):
            made_whole(url, archive['sha256'], folder, config['fetch'], lambda: zig_found(zig),
                       mirrors=lambda: mirrors_of(zig, config['fetch'], url.rsplit('/', 1)[1]))
    return zig_found(zig) or die('the archive holds no zig %s' % zig['version'])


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
    args = arguments(toolchain='--toolchain', llvm='--llvm')
    config = config_of(args.root, args.toolchain)
    home = this_target(config['targets']) or die('fetch runs on a machine of a target')
    if args.llvm:
        print(llvm_found(config['llvm']) or fetch_llvm(config, home))
    zig = zig_found(config['zig']) or fetch_zig(config, home)
    print(zig)
    for one in config['targets'] if args.llvm else []:
        sources(config, variables(config, args, one, zig), True)
    target = args.target or home
    if target not in config['targets']:
        die('no target %s; the targets: %s' % (target, ' '.join(config['targets'])))
    values = variables(config, args, target, zig)
    sources(config, values, True)
    dependencies.take(config, values)
    hooked(args.root)
