# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import sys

from core.shared import arguments, config_of


def release_mode(root):
    return 'project' if config_of(root).get('project', {}).get('name') else 'template'


def main():
    sys.stdout.write('mode=%s\n' % release_mode(arguments().root))


if __name__ == '__main__':
    main()
