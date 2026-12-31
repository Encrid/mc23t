# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""first_files is a small program of Python for `new`. Nothing compiles it, so the
build puts the source itself into the deliverable, with the name of the
program. The case runs that file.

ARTIFACT  The kind file copies 1 source as it is.
"""
SOURCE = 'src/main.py'
RUN = ('{python}', '{out}/{name}.py')
ARTIFACT = '''[[artifact]]
name = "{name}.py"
kind = "file"
sources = ["{source}"]
'''
TEXT = '''# SPDX-FileCopyrightText: {year} {holder}
#
# SPDX-License-Identifier: {license}
"""main writes the name of the project."""


def main():
    print('{name}')


if __name__ == '__main__':
    main()
'''
