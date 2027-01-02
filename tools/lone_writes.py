# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""lone_writes checks that own_writes.py is the only file of the tools that
writes, moves or removes a file. Each function there first looks if the place
is in a folder of the tools. A call beside it has no such look.

The code for a system is below own_writes, so it calls the system itself. Only
own_writes uses the names of WAYS there. A new folder and a new time of a file
lose nothing, so each tool makes them. No text of a tool tells what a program
that it starts writes.

NAMES    A function of a module, or a method of a path. A name with no call
         counts too, since a tool can give it to another function.
ONLY     These names are also methods of a text or of a list. So they count
         only as a function of their module.
moves    A path gets 1 word for replace, and a text gets 2.
opens_to_write
         The mode of open, also of a zip. The file os.devnull keeps nothing.
given_away
         A project gets a file from us only through the tools of setup/.
"""
import ast
import importlib
import sys
from pathlib import Path

TOOLS, DOOR, SYSTEMS = Path(__file__).resolve().parents[1] / 'src' / 'code', 'core/own_writes.py', '/systems/'
NAMES = {'rmtree', 'unlink', 'removedirs', 'rmdir', 'rename', 'renames', 'write_text', 'write_bytes', 'move',
         'copyfile', 'copy2', 'copytree', 'symlink', 'symlink_to', 'hardlink_to', 'chmod', 'lchmod', 'truncate',
         'extractall', 'extract', 'move_into', 'copy_into'}
WAYS = {'rename_file', 'link_folder', 'let_delete'}
ONLY = {('os', 'replace'), ('os', 'remove'), ('os', 'link'), ('shutil', 'copy')}
OPENS = {'open': 1, 'ZipFile': 1, 'fdopen': 1, 'TarFile': 1}


def opens_to_write(node):
    name = getattr(node.func, 'attr', getattr(node.func, 'id', ''))
    if name not in OPENS or node.args and ast.unparse(node.args[0]) == 'os.devnull':
        return False
    at = 0 if isinstance(node.func, ast.Attribute) and getattr(node.func.value, 'id', '') not in (
        'os', 'io', 'zipfile', 'tarfile') else OPENS[name]
    modes = node.args[at:at + 1] + [one.value for one in node.keywords if one.arg == 'mode']
    return any(not isinstance(one, ast.Constant) or set(str(one.value)) & set('wax+') for one in modes)


def moves(node):
    return isinstance(node.func, ast.Attribute) and node.func.attr == 'replace' and len(
        node.args) == 1 and not node.keywords


def writes(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            if node.attr in NAMES | WAYS or (getattr(node.value, 'id', ''), node.attr) in ONLY:
                yield node.lineno, node.attr
        elif isinstance(node, ast.ImportFrom):
            yield from ((node.lineno, one.name) for one in node.names
                        if one.name in NAMES or (node.module, one.name) in ONLY)
        elif isinstance(node, ast.Call) and (moves(node) or opens_to_write(node)):
            yield node.lineno, getattr(node.func, 'attr', getattr(node.func, 'id', ''))


def given_away(path, tree):
    return [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == 'text_given'
            and not path.startswith('setup/')]


def main():
    sys.path.insert(0, str(TOOLS))
    core_report, options = (importlib.import_module(name) for name in ('core.report', 'core.arguments'))
    tools = options.arguments(*options.FOR_CHECKS).root / 'src' / 'code'
    faults, paths = [], [path.relative_to(tools).as_posix() for path in sorted(tools.rglob('*.py'), key=Path.as_posix)]
    for path in paths:
        if path == DOOR or SYSTEMS in path:
            continue
        tree = ast.parse((tools / path).read_text(encoding='utf-8'))
        faults += ['src/code/%s:%d: %s can write outside of our folders: call a function of %s' % (
            path, line, name, DOOR) for line, name in dict.fromkeys(writes(tree))]
        faults += ['src/code/%s:%d: only a tool of setup/ gives a file to a project' % (path, line)
                   for line in given_away(path, tree)]
    core_report.report(faults, len(paths), 'tools')


if __name__ == '__main__':
    main()
