# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_options gives new_project and refused_projects what a person tells `new`.

HARD      A language alone gets it. A namespace with only this name hides a
          class of .NET.
LONGEST   The most characters of a name and of a holder. A line of a source
          must still have its place.
drawn_kit
          `new` writes the commit of the tools into the project. The folder of
          the tools has that name, as in the store.
drawn_languages
          All languages that a new project can have, in a drawn order, and those
          of them with a namespace.
"""
import tomllib

from projects.claims import claim

HARD, LONGEST = 'console', (40, 48)
LICENSES = ('AGPL-3.0-only', 'PolyForm-Noncommercial-1.0.0')
ADDRESS = 'https://github.com/someone/%s'
SPACED = 'a language has a namespace, and one has none'
SIGNS = ".,'\"&()@<>{}/%$#-"


def told(options):
    return [word for pair in options for word in pair]


def drawn_kit(draw, world):
    return world.tools.copied(world.place / ('%040x' % draw.number()))


def drawn_languages(draw, world):
    code = world.tools.home / 'src' / 'code'
    table = tomllib.loads((code / 'toolchain.toml').read_text(encoding='utf-8'))
    languages = draw.order(name for name, row in table['languages'].items() if 'first_files' not in row['lacks'])
    hidden = [one for one in languages if '{title}' in (code / 'setup' / one / 'first_files.py').read_text(
        encoding='utf-8')]
    claim(hidden and len(languages) > len(hidden), '%s: %s' % (SPACED, hidden))
    return languages, hidden


def longest_name(draw):
    return (draw.word() + '_' + draw.word() * 9)[:LONGEST[0]]


def drawn_options(draw, name, license_name, languages, whole):
    signs = ''.join(draw.pick(SIGNS + 'abc XYZ09') for _ in range(LONGEST[1] - 2))
    holder = 'A%sZ' % (signs if whole else signs[:draw.below(20)])
    return [('--repository', ADDRESS % name), ('--holder', holder), ('--license', license_name),
            *(('--language', one) for one in languages)]
