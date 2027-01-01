# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""draw gives the inputs of a rule. All of them come from 1 seed and the name of
the rule, so a new rule never changes the inputs of another one.

Draw    A stream of numbers with an algorithm of its own: SplitMix64. A new
        version of Python thus changes no input.
word    A name for a program. No stream gives 1 name 2 times.
inner   A stream that depends only on its name, and not on what was drawn. A
        part that draws 1 number more then moves no other part.
"""
import hashlib

WORDS = ('alder', 'basin', 'cobalt', 'delta', 'ember', 'fjord', 'garnet', 'harbor', 'indigo', 'juniper', 'kelp',
         'lagoon', 'marble', 'nectar', 'onyx', 'pebble', 'quartz', 'raven', 'saffron', 'tundra', 'umber', 'velvet',
         'willow', 'zephyr')
MASK = (1 << 64) - 1


class Draw:
    def __init__(self, seed, name):
        self.seed, self.name, self.words = seed, name, set()
        self.state = int.from_bytes(hashlib.sha256(('%s %s' % (seed, name)).encode()).digest()[:8], 'little')

    def number(self):
        self.state = (self.state + 0x9E3779B97F4A7C15) & MASK
        mixed = ((self.state ^ (self.state >> 30)) * 0xBF58476D1CE4E5B9) & MASK
        mixed = ((mixed ^ (mixed >> 27)) * 0x94D049BB133111EB) & MASK
        return mixed ^ (mixed >> 31)

    def below(self, count):
        return self.number() % count

    def happens(self, parts=2):
        return self.below(parts) == 0

    def pick(self, items):
        items = list(items)
        return items[self.below(len(items))]

    def order(self, items):
        left, mixed = list(items), []
        while left:
            mixed.append(left.pop(self.below(len(left))))
        return mixed

    def some(self, items, least=0):
        return self.order(items)[:least + self.below(len(items) - least + 1)]

    def word(self):
        while True:
            word = '%s_%s' % (self.pick(WORDS), self.pick(WORDS))
            if word not in self.words:
                self.words.add(word)
                return word

    def inner(self, name):
        return Draw(self.seed, '%s/%s' % (self.name, name))
