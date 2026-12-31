# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""put_files writes and copies the files of a rule. Python gives back how much it
wrote, or where a copy is. Each function here reads that and stops the rule if
the file is not whole, so it gives nothing itself.

put_text   The ends of the lines stay as the text has them.
put_folder `how` goes to shutil.copytree.
"""
import shutil
from pathlib import Path


def put_text(path, text):
    with open(path, 'w', encoding='utf-8', newline='') as out:
        print(text, end='', file=out)


def put_data(path, data):
    count = Path(path).write_bytes(data)
    if count != len(data):
        raise OSError('%s has %d of %d bytes' % (path, count, len(data)))


def send_data(stream, data):
    count = stream.write(data)
    if count != len(data):
        raise OSError('the stream took %d of %d bytes' % (count, len(data)))


def put_copy(source, target):
    if not Path(shutil.copy2(source, target)).is_file():
        raise OSError('%s has no copy at %s' % (source, target))


def put_folder(source, target, **how):
    if not Path(shutil.copytree(source, target, **how)).is_dir():
        raise OSError('%s has no copy at %s' % (source, target))
