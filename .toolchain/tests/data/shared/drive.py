# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'tools'))
import shared

kind, value = sys.argv[1], sys.argv[2]
if kind == 'config':
    print('words %d' % shared.config_of(Path(value))['commits']['words'])
elif kind == 'repository':
    print('a repository: %s' % bool(shared.repository(Path(value))))
elif kind in ('folded', 'kept'):
    shared.FOLD = kind == 'folded'
    print('%s %s' % (kind, shared.folded(Path(value))))
elif kind == 'tag':
    sys.argv = [sys.argv[0], '--tag', value]
    print('part %s' % ' '.join(shared.arguments().part or ['none']))
else:
    print('|'.join(shared.split_top(value, ',')))
