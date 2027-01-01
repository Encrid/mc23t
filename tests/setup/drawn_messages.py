# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""drawn_messages gives refused_commits and read_commits the message of a commit.

message_of   A good message, or one with the fault that the rule names, and with
             no other one. The words of its form come from the settings of the
             tools.
"""
import tomllib


def table_rules(world, name='commit_messages'):
    text = (world.tools.home / 'src' / 'code' / 'toolchain.toml').read_text(encoding='utf-8')
    return tomllib.loads(text)[name]


def message_of(draw, rules, wrong):
    count = draw.pick((2, rules['words'])) if wrong != 'long' else rules['words'] + 1
    verb = 'zephyr' if wrong == 'no verb' else draw.pick(rules['verbs'])
    start = {'no type': 'words', 'no scope': rules['types'][0], 'wide scope': rules['types'][0] + '(a b)',
             'other type': 'words(code)'}.get(
        wrong, '%s(%s)' % (draw.pick(rules['types']), draw.word()))
    text = '%s: %s' % (start, ' '.join([verb] + [draw.word() for _ in range(count - 1)]))
    sign = '\n# %s' % draw.word()
    ends = {'second line': '\n\nMore words.', 'no ascii': '\xe9', 'kept sign': sign, 'kept by a setting': sign}
    return '' if wrong == 'empty' else text + ends.get(wrong, '')
