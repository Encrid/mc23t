# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_libraries gives a drawn project 2 sources of others.

LIBRARY   1 source has a top folder and 1 has none, each in an archive of its
          own. So fetch meets both. check reads no archive in tests.
STORES    fetch keeps these archives in a store of the rule that draws them.
"""
import hashlib
import io
import zipfile

from projects.toml_text import toml_text

LIBRARY, STORE = 'tests/%s.zip', 'own_archives'
STORES = {STORE: ('archives',)}


def library(name, top):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        for path in ('license', 'code.txt'):
            archive.writestr(zipfile.ZipInfo(top + path), '%s of %s\n' % (path, name))
    source = {'name': name, 'url': LIBRARY % name, 'sha256': hashlib.sha256(data.getvalue()).hexdigest(),
              'into': '{build}/third_party/%s' % name, 'license': '{%s}/license' % name}
    return {**source, 'top': top.rstrip('/')} if top else source, (LIBRARY % name, data.getvalue())


def reader(draw, sources):
    return {'name': draw.word(), 'run': ['{python}', '-c', 'import sys; print(*map(len, sys.argv[1:]))',
                                         *('{%s}/code.txt' % one['name'] for one in sources)],
            'process': 'status', 'kind': 'whole', 'catches': 'a source that no case names', 'claims': {'status': 0},
            'false': {'run': ['{python}', '-c', 'exit(1)'], 'breaks': 'status'}}


def with_libraries(draw, project):
    sources, archives = zip(*[library(draw.word(), top) for top in draw.order(('', draw.word() + '/'))])
    return project.changed(more=(
        ('.toolchain/config/sources.toml', toml_text({'source': list(sources)})),
        ('tests/cases/library.toml', toml_text({'case': [reader(draw, sources)]})), *archives))
