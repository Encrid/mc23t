# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_repository writes a repository of git, with its commits, and starts no
program. On Windows, 1 command of git can be 3 programs, and a rule needs many
commits. The format of an object cannot change, since its name is its digest.

repository   Version 0 of the format: each branch is a file with the name of a
             commit. Each git reads it, whatever `git init` makes by default.
configured   The settings of the repository. It replaces those that it wrote.
stored       1 object: a file, a folder, a commit or a tag. It gives its name.
committed    A commit with these files. With none, its folder is empty. The
             message stays as the rule gives it, also if git would refuse it.
tagged       A tag with a message of its own. A tag that is only a name needs no
             object.
pointed      The branch of the worktree, and all other names. A name that is not
             here is gone.

After this, git has no list of the files in the worktree. A rule that needs it
runs `git read-tree HEAD` 1 time.
"""
import hashlib
import os
import shutil
import zlib

from projects.put_files import put_data, put_text

MAKER = 'a <a@example.org> 1700000000 +0000'


def repository(root, branch='main'):
    for name in ('objects', 'refs/heads'):
        (root / '.git' / name).mkdir(parents=True)
    configured(root)
    pointed(root, branch, {})


def configured(root, **more):
    windows, rows = os.name == 'nt', {}
    rows['core'] = {'repositoryformatversion': 0, 'bare': 'false', 'filemode': str(not windows).lower(),
                    'ignorecase': str(windows).lower(), **more.pop('core', {})}
    text = ''.join('[%s]\n%s' % (name, ''.join('\t%s = "%s"\n' % pair for pair in table.items()))
                   for name, table in {**rows, **more}.items())
    put_text(root / '.git' / 'config', text)


def stored(root, kind, data):
    whole = b'%s %d\0' % (kind.encode(), len(data)) + data
    name = hashlib.sha1(whole).hexdigest()
    path = root / '.git' / 'objects' / name[:2] / name[2:]
    if not path.is_file():
        path.parent.mkdir(exist_ok=True)
        put_data(path, zlib.compress(whole, 1))
    return name


def stored_tree(root, rows):
    return stored(root, 'tree', b''.join(
        b'%s %s\0' % (mode, name.encode()) + bytes.fromhex(held) for _, mode, name, held in sorted(rows)))


def stored_folder(root, texts):
    rows = {'': []}
    for path, text in texts.items():
        folder, _, name = path.rpartition('/')
        above = folder
        while above not in rows:
            rows[above], above = [], above.rpartition('/')[0]
        held = stored(root, 'blob', text if isinstance(text, bytes) else text.encode())
        rows[folder].append((name, b'100644', name, held))
    for folder in sorted(filter(None, rows), key=lambda one: -one.count('/')):
        above, _, name = folder.rpartition('/')
        rows[above].append((name + '/', b'40000', name, stored_tree(root, rows[folder])))
    return stored_tree(root, rows[''])


def committed(root, message, *parents, texts=()):
    lines = ['tree ' + stored_folder(root, dict(texts)), *('parent ' + one for one in parents), 'author ' + MAKER,
             'committer ' + MAKER, '', message]
    return stored(root, 'commit', '\n'.join(lines).encode() + b'\n')


def tagged(root, name, commit, message):
    lines = ['object ' + commit, 'type commit', 'tag ' + name, 'tagger ' + MAKER, '', message]
    return stored(root, 'tag', '\n'.join(lines).encode() + b'\n')


def pointed(root, branch, names):
    shutil.rmtree(root / '.git' / 'refs')
    (root / '.git' / 'refs' / 'heads').mkdir(parents=True)
    put_text(root / '.git' / 'HEAD', 'ref: refs/heads/%s\n' % branch)
    for name, commit in names.items():
        path = root / '.git' / 'refs' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        put_text(path, commit + '\n')
