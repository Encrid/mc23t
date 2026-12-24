# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import hashlib
import zlib

WHO = 'c23 <c23@example.com> %d +0000'


class Repository:
    # The files of a repository that no git makes: its objects and its references. A commit knows all commits before it.
    def __init__(self):
        self.files, self.commits, self.refs = {'.git/refs/tags/none': '', '.git/HEAD': 'ref: refs/heads/topic\n'}, [], {}
        self.empty = self.kept('tree', b'')

    def kept(self, kind, data):
        whole = ('%s %d\0' % (kind, len(data))).encode() + data
        name = hashlib.sha1(whole).hexdigest()
        self.files['.git/objects/%s/%s' % (name[:2], name[2:])] = zlib.compress(whole)
        return name

    def tree(self, files):
        # The names of the files hold / between the folders. The order of a tree reads a folder as its name with /.
        items = {}
        for path, text in files.items():
            head, _, rest = path.partition('/')
            items.setdefault(head, {})[rest] = text
        rows = [(name + '/' * ('' not in one), name, one) for name, one in items.items()]
        return self.kept('tree', b''.join(
            ('40000 %s\0' % name).encode() + bytes.fromhex(self.tree(one)) if '' not in one else
            ('100644 %s\0' % name).encode() + bytes.fromhex(self.kept('blob', one[''].encode('utf-8')))
            for _, name, one in sorted(rows, key=lambda row: row[0])))

    def commit(self, message, *parents, tree=None):
        at = 1700000000 + len(self.commits)
        lines = ['tree ' + (tree or self.empty), *('parent ' + self.commits[one][0] for one in parents),
                 'author ' + WHO % at, 'committer ' + WHO % at, '', message + '\n']
        before = set().union(*(self.commits[one][2] for one in parents)) | {len(self.commits)}
        self.commits.append((self.kept('commit', '\n'.join(lines).encode('utf-8')), message, before))
        return len(self.commits) - 1

    def ref(self, name, commit):
        self.refs[name] = commit
        folder = 'remotes' if name.startswith('origin/') else 'heads'
        self.files['.git/refs/%s/%s' % (folder, name)] = self.commits[commit][0] + '\n'
