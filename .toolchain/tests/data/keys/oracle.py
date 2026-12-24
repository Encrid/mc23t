# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import hashlib
import os
import subprocess
import tempfile

# The store of the texts of zig cc -E, for the key rule and the shape rule. It keeps each text in the build folder,
# so each world of --break and each later run reads it.


def opened(zig, folder, clean=lambda text: text):
    # clean gives the part of a text that the rule reads. The store keeps the whole text.
    version = subprocess.run([zig, 'version'], capture_output=True, text=True).stdout.strip()
    folder.mkdir(parents=True, exist_ok=True)
    return {'zig': zig, 'version': version, 'folder': folder, 'clean': clean, 'ran': 0, 'read': 0}


def home_forms(home):
    # The place of the job in a text: with each backslash doubled, as in a line marker of Windows, as it is, and
    # with forward slashes. Each form has a mark of its own.
    return [(str(home).replace('\\', '\\\\'), '<home\\>'), (str(home), '<home>'), (home.as_posix(), '<home/>')]


def inputs_digest(store, home, words):
    # The text of zig cc -E depends only on the zig, the command, and the paths and bytes of the files of the job.
    # The kept trees of the modes are under trees, and zig never reads them. The command and each file hold the place
    # of the job as a mark, as a text does, so 2 places of 1 job give 1 digest.
    line = '\0'.join(words)
    for form, mark in home_forms(home):
        line = line.replace(form, mark)
    whole = hashlib.sha256('\0'.join([store['zig'], store['version'], line]).encode())
    for path in sorted(one for one in home.rglob('*') if one.is_file() and one.relative_to(home).parts[0] != 'trees'):
        data = path.read_bytes()
        for form, mark in home_forms(home):
            data = data.replace(form.encode(), mark.encode())
        whole.update(b'\0' + path.relative_to(home).as_posix().encode() + b'\0' + data)
    return whole.hexdigest()


def read_text(path):
    # On Windows, a text that another world replaces at this moment cannot be opened: the caller then runs zig.
    try:
        return path.read_text(encoding='utf-8')
    except (FileNotFoundError, PermissionError):
        return None


def with_caches(store):
    # The caches of zig are outside the home, so the files of the home are only the files of the job. They are in the
    # folder of the store, because the guard refuses each write into the cache of the user and of the build.
    return dict(os.environ, **{'ZIG_%s_CACHE_DIR' % kind: str(store['folder'].parent / 'zig-cache' / kind)
                               for kind in ('LOCAL', 'GLOBAL')})


def stored(store, home, words, argv):
    # words is the command of the digest, and argv is the command of zig. A text holds the place of the job as a
    # mark, so 2 places of 1 job give 1 text.
    path = store['folder'] / (inputs_digest(store, home, words) + '.txt')
    text = read_text(path)
    if text is not None:
        for form, mark in reversed(home_forms(home)):
            text = text.replace(mark, form)
        return store['clean'](text), 'read'
    done = subprocess.run([store['zig'], 'cc'] + argv, cwd=home, capture_output=True, text=True,
                          env=with_caches(store))
    # A failed run of zig is a fault of the row, and the store keeps no text of it.
    if done.returncode != 0:
        return 'error: ' + done.stderr, 'ran'
    kept = done.stdout
    for form, mark in home_forms(home):
        kept = kept.replace(form, mark)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=store['folder'], suffix='.part', delete=False) as out:
        out.write(kept)
    try:
        os.replace(out.name, path)
    except PermissionError:
        os.unlink(out.name)
    return store['clean'](done.stdout), 'ran'
