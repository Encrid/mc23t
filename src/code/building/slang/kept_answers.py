# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""kept_answers keeps what slangc says of a file. So all checks that need the
same answer start slangc 1 time. A later run with the same files starts none.

The key of an answer holds the command and the text of each file that slangc
can reach from the file. So an answer goes with its files. included_files finds
them. It also gives the names that lead to no file now, since a new file can
have one of them later.

OWN       The sha256 of the code that makes an answer. A change of it makes
          each kept answer old.
IMPORTS   A macro that writes an import hides its name from included_files.
key       None if the text does not name all files. Then slangc runs again.
text_of   The copy that slangc reads comes from the text that is in the key.
answers   ask gets the files that have no answer yet. A second check waits for
          the first, and takes its answers. If a file changed before slangc
          ended, no answer stays.
"""
import hashlib
import json
import re
from pathlib import Path

from core import locks
from core.file_states import Looks
from core.folders import SOURCE
from core.settings import tools_table
from syntax.c import branches, included_files
from syntax.c.syntax_tree import pruned, read_tree
from syntax.slang import text_rules

OWN = hashlib.sha256(b''.join(path.read_bytes() for path in sorted([
    *Path(__file__).parent.glob('*.py'), *(SOURCE / 'syntax' / 'slang').glob('*.py')], key=Path.as_posix))
    + branches.OWN + included_files.OWN).hexdigest()
IMPORTS = re.compile(rb'\b(?:import|__include)\b')


def by_macro(files, words, memo):
    given = {word[2:].partition('=')[0].encode() for word in words if word.startswith('-D')}
    for path in files:
        made = included_files.defines_of(path, memo)
        given |= {*made}
        if any(IMPORTS.search(value) for values in made.values() for value in values):
            return True
    texts = (included_files.facts(path, memo)[0].decode('utf-8', 'replace') for path in files)
    return any(part.encode() in given for text in texts for name in text_rules.names_in(text)
               for part in name.split('/'))


class Kept:
    def __init__(self, root):
        self.root, self.folder, self.memo = root, root / tools_table()['build']['folder'] / 'trees', {}
        self.asked = self.found = 0
        pruned(self.folder, ())

    def text_of(self, path):
        text = included_files.facts(included_files.full(self.root / path), self.memo)[0]
        return text.decode('utf-8').replace('\r\n', '\n').replace('\r', '\n')

    def key(self, kind, words, path):
        start, memo = included_files.full(self.root / path), self.memo
        dirs = [included_files.full(self.root / word[2:]) for word in words if word.startswith('-I')]
        files = included_files.reached(start, dirs, memo)
        if files is None or included_files.unscannable((start,), dirs, words, memo) or by_macro(files, words, memo):
            return None, included_files.files_held((start,), (), dirs, memo)
        looked = sorted([name, [one.as_posix() for one in places]]
                        for name, places in memo['looked', start, tuple(dirs), ()])
        texts = sorted([one.as_posix(), included_files.digest(one, memo).hex()] for one in files)
        return hashlib.sha256(json.dumps([OWN, kind, words, path, looked, texts]).encode()).hexdigest(), \
            included_files.files_held(files, (start,), dirs, memo)

    def answers(self, kind, words, paths, ask):
        rows = {path: self.key(kind, words, path) for path in sorted(paths)}
        keys = {path: key for path, (key, _) in rows.items()}
        with locks.uses_locked(['slangc'], 'the answers of slangc', self.folder / 'locks'):
            stored = {path: read_tree(self.folder / (key + '.json'), key) for path, key in keys.items() if key}
            known = {path: value for path, value in stored.items() if value is not None}
            left = [path for path in keys if path not in known]
            self.asked, self.found = self.asked + len(keys), self.found + len(known)
            made = ask(left) if left else {}
            places = {path: self.folder / (keys[path] + '.json') for path in made if keys[path]}
            with Looks() as looks:
                for path in left:
                    looks.keep_sure(rows[path][1], places.get(path), json.dumps(made.get(path)))
        return known | made

    def count_told(self):
        print('slangc: %d answers, %d of them kept from a run before' % (self.asked, self.found), flush=True)
