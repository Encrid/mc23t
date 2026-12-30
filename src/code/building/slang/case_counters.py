# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""case_counters moves the counters of a `case` that shares its code with another
one, in the SPIR-V of the copy that counts the branches.

slangc puts the counter of each label into a block of its own. If 2 labels run
the same code, or if one goes on into the next, both blocks enter that code.
SPIR-V lets only the switch and the case before it do that, so the file is not
valid. Here the block of the switch counts such a label: it adds 1 if the value
is that of the label, and else 0. The rest of the shader stays as it is.

Made          What the file gets: names, constants and the type of a truth.
Moved         A block that goes away: the block of its switch, the code that it
              entered, and the test that is true for its label.
entered_once  The shared code can take a different value from each label. Now
              the block of the switch selects the value.
shared_cases  A block that only counts, and whose next block has a second way
              in. The end of a loop or of a switch can have many ways in.
result_type   An instruction with a result has the type first and then the
              name, and no use stands before it.
switch_labels A value of 64 bits has 2 words in each label.
Source: https://registry.khronos.org/SPIR-V/specs/unified1/SPIRV.html, chapter
2.11, Structured Control Flow, and chapter 3, Instructions.
"""
import dataclasses

NAME, FUNCTION, FUNCTION_END, TYPE_BOOL, TYPE_INT, CONSTANT, NULL = 5, 54, 56, 20, 21, 43, 46
ACCESS, ADD, OR, NOT, SELECT, EQUAL, PHI = 65, 234, 166, 168, 169, 170, 245
LOOP_MERGE, MERGE, LABEL, BRANCH, BRANCH_IF, SWITCH = 246, 247, 248, 249, 250, 251
LONG = 64


@dataclasses.dataclass
class Made:
    bound: int
    found: list
    constants: list

    def new(self):
        self.bound += 1
        return self.bound - 1

    def constant(self, opcode, *words):
        name = self.new()
        self.constants.append((opcode, (words[0], name, *words[1:])))
        return name


@dataclasses.dataclass(frozen=True)
class Moved:
    header: int
    after: int
    test: int


def labelled_blocks(body):
    found = {}
    for opcode, words in body:
        if opcode == LABEL:
            mine = found.setdefault(words[0], [])
        elif found:
            mine.append((opcode, words))
    return found


def switch_labels(words, found):
    size = 3 if result_type(found, words[0])[1] == LONG else 2
    return [(words[at:at + size - 1], words[at + size - 1]) for at in range(2, len(words), size)]


def next_of(block):
    opcode, words = block[-1]
    if opcode == SWITCH:
        return {words[1]}
    return {BRANCH: {words[0]} if words else set(), BRANCH_IF: set(words[1:3])}.get(opcode, set())


def shared_cases(blocks, targets):
    ends = {name for block in blocks.values() for opcode, words in block if opcode in (MERGE, LOOP_MERGE)
            for name in words[:2 if opcode == LOOP_MERGE else 1]}
    ways = [name for block in blocks.values() for name in next_of(block)]
    return [name for name in dict.fromkeys(targets) if blocks[name][-1][0] == BRANCH and len(blocks[name]) > 1
            and all(opcode in (ACCESS, ADD) for opcode, _ in blocks[name][:-1])
            and blocks[name][-1][1][0] not in ends and ways.count(blocks[name][-1][1][0]) > 1]


def result_type(found, name):
    ints = {words[0]: words[1] for opcode, words in found if opcode == TYPE_INT}
    return next((words[0], ints[words[0]]) for opcode, words in found if opcode != TYPE_INT
                and len(words) > 1 and words[1] == name and words[0] in ints)


def counted_before(made, switch, rows, block, name):
    kind, _ = result_type(made.found, switch[0])
    truth = next((words[0] for opcode, words in made.found + made.constants if opcode == TYPE_BOOL), None)
    if truth is None:
        truth = made.new()
        made.constants.append((TYPE_BOOL, (truth,)))
    out, held = [], []

    def one(opcode, *words):
        out.append((opcode, (truth, made.new(), *words)))
        return out[-1][1][1]
    asked = [(target, one(EQUAL, switch[0], made.constant(CONSTANT, kind, *value))) for value, target in rows]
    if switch[1] == name:
        every = [test for _, test in asked]
        while len(every) > 1:
            every = [one(OR, every[0], every[1])] + every[2:]
        held += [one(NOT, every[0])] if every else []
    held += [test for target, test in asked if target == name]
    while len(held) > 1:
        held = [one(OR, held[0], held[1])] + held[2:]
    for opcode, words in block[:-1]:
        if opcode == ADD:
            amount = made.new()
            out.append((SELECT, (words[0], amount, held[0], words[5], made.constant(NULL, words[0]))))
            words = (*words[:5], amount)
        out.append((opcode, words))
    return out, held[0]


def entered_once(words, gone, made, before):
    rows = list(zip(words[2::2], words[3::2]))
    kept, mine = [row for row in rows if row[1] not in gone], [row for row in rows if row[1] in gone]
    value = mine[-1][0]
    for other, name in mine[:-1]:
        if other != value:
            picked = made.new()
            before.append((SELECT, (words[0], picked, gone[name].test, other, value)))
            value = picked
    return (*words[:2], *(word for row in kept for word in row), value, gone[mine[-1][1]].header)


def moved_of(blocks, made):
    gone, before = {}, {}
    for header, block in blocks.items():
        opcode, words = block[-1]
        rows = switch_labels(words, made.found) if opcode == SWITCH else []
        for name in shared_cases(blocks, [target for _, target in rows] + [words[1]]) if rows else []:
            more, test = counted_before(made, words, rows, blocks[name], name)
            gone[name] = Moved(header, blocks[name][-1][1][0], test)
            before.setdefault(header, []).extend(more)
    return gone, before


def moved_cases(body, made):
    blocks = labelled_blocks(body)
    gone, before = moved_of(blocks, made)
    joins = {words[1]: entered_once(words, gone, made, before[gone[name].header]) for block in blocks.values()
             for opcode, words in block if opcode == PHI for name in words[3::2] if name in gone}
    out, here = [], None
    for opcode, words in body:
        here = words[0] if opcode == LABEL else here
        if here in gone and opcode != FUNCTION_END:
            continue
        if opcode == MERGE:
            out += before.get(here, [])
        if opcode == SWITCH:
            rows = [(value, gone[name].after if name in gone else name)
                    for value, name in switch_labels(words, made.found)]
            first = gone[words[1]].after if words[1] in gone else words[1]
            words = (words[0], first, *(word for value, name in rows for word in (*value, name)))
        out.append((opcode, joins.get(words[1], words) if opcode == PHI else words))
    return out, set(gone)


def with_moved_cases(bound, found):
    made, start, out, lost = Made(bound, found, []), [], [], set()
    first = next((at for at, (opcode, _) in enumerate(found) if opcode == FUNCTION), len(found))
    for opcode, words in found[first:]:
        start.append((opcode, words))
        if opcode == FUNCTION_END:
            body, gone = moved_cases(start, made)
            out, lost, start = out + body, lost | gone, []
    head = [(opcode, words) for opcode, words in found[:first] if not (opcode == NAME and words[0] in lost)]
    return made.bound, head + made.constants + out
