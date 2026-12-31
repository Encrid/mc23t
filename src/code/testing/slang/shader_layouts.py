# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shader_layouts reads from a file of SPIR-V what an entry point takes and gives,
and where each value of it stands. So a case names no size and no binding.

Shader        1 file: its types, its names and its entry points.
Resource      1 input or output of an entry point. leaves are its values in
              their order in the code. tail are those of 1 element, if the
              buffer has no fixed length.
Leaf          1 number: its path below the resource, its place and its form.
HIDDEN        slangc puts some members into a struct that no code names.
matrix_leaves A matrix of SPIR-V has the rows of Slang as its columns.
Source: the grammar in https://github.com/KhronosGroup/SPIRV-Headers.
"""
import dataclasses
import re
import struct
from pathlib import Path

from building.slang.shader_interface import BINDING, DESCRIPTOR_SET, OPCODES, STAGES, instructions, text_of
from testing.slang.row_answers import Refused

TYPE_INT, TYPE_FLOAT, VECTOR, MATRIX, IMAGE, SAMPLER, SAMPLED = 21, 22, 23, 24, 25, 26, 27
ARRAY, RUNTIME, STRUCT, POINTER, CONSTANT, SPEC, VARIABLE = 28, 29, 30, 32, 43, 50, 59
MEMBER_NAME, CAPABILITY, MEMBER_DECORATE = 6, 17, 72
SPEC_ID, ROW_MAJOR, ARRAY_STRIDE, MATRIX_STRIDE, FIXED, READ_ONLY, LOCATION, OFFSET = 1, 4, 6, 7, 11, 24, 30, 35
VALUES, INPUT, UNIFORM, OUTPUT, PUSHED, STORAGE = 0, 1, 2, 3, 9, 12
SAMPLER_KIND, COMBINED, SAMPLED_IMAGE, STORAGE_IMAGE, UNIFORM_BUFFER, STORAGE_BUFFER = 0, 1, 2, 3, 6, 7
CLASSES = {UNIFORM: UNIFORM_BUFFER, STORAGE: STORAGE_BUFFER, PUSHED: None, INPUT: None, OUTPUT: None}
HIDDEN = re.compile(r'__member\d+|data')
FORMS = {(TYPE_INT, 8): 'Bb', (TYPE_INT, 16): 'Hh', (TYPE_INT, 32): 'Ii', (TYPE_INT, 64): 'Qq',
         (TYPE_FLOAT, 16): 'e', (TYPE_FLOAT, 32): 'f', (TYPE_FLOAT, 64): 'd'}
FLAT, USED, FREE = 1, 1, 2
GIVEN = (VALUES, UNIFORM, PUSHED, STORAGE)


@dataclasses.dataclass(frozen=True)
class Leaf:
    path: str
    offset: int
    form: str


@dataclasses.dataclass(frozen=True)
class Image:
    form: str
    format: int


@dataclasses.dataclass(frozen=True)
class Resource:
    name: str
    storage: int
    kind: object
    place: tuple
    writes: bool
    leaves: tuple = ()
    tail: tuple = ()
    start: int = 0
    stride: int = 0
    image: object = None


@dataclasses.dataclass(frozen=True)
class Entry:
    name: str
    stage: str
    uses: tuple


class Shader:
    def __init__(self, path):
        self.path, self.code = path, Path(path).read_bytes()
        self.types, self.names, self.notes, self.constants, self.variables = {}, {}, {}, {}, {}
        self.entries, self.capabilities, self.specials = {}, [], {}
        for opcode, words in instructions(self.code):
            self.read(opcode, words)
        self.specials = {self.names.get(name, '?'): (notes[SPEC_ID][0], self.form_of(self.constants[name][0]))
                         for name, notes in self.notes.items() if SPEC_ID in notes and name in self.constants}

    def read(self, opcode, words):
        if TYPE_INT <= opcode <= POINTER:
            self.types[words[0]] = (opcode, words[1:])
        elif opcode in (CONSTANT, SPEC):
            self.constants[words[1]] = (words[0], words[2])
        elif opcode == VARIABLE:
            self.variables[words[1]] = (self.types[words[0]][1][1], words[2])
        elif opcode in (OPCODES['name'], MEMBER_NAME):
            at = opcode == MEMBER_NAME and 1
            self.names[words[:2] if at else words[0]] = text_of(words[1 + at:])
        elif opcode == OPCODES['decorate']:
            self.notes.setdefault(words[0], {})[words[1]] = words[2:]
        elif opcode == MEMBER_DECORATE:
            self.notes.setdefault(words[:2], {})[words[2]] = words[3:]
        elif opcode == CAPABILITY:
            self.capabilities.append(words[0])
        elif opcode == OPCODES['entry']:
            name, used = text_of(words[2:]), words[2:]
            self.entries[name] = Entry(name, STAGES.get(words[0], str(words[0])), used[len(name) // 4 + 1:])

    def form_of(self, kind):
        opcode, words = self.types[kind]
        forms = FORMS.get((opcode, words[0])) if words else None
        if not forms:
            raise Refused('%s has a value of the type %s, and a case cannot give it' % (self.path, (opcode, words)))
        return forms[words[1] if opcode == TYPE_INT and len(forms) > 1 else 0]

    def leaves_of(self, kind, path, offset, notes):
        left, found = [(kind, path, offset, notes)], []
        while left:
            row = left.pop()
            if self.types[row[0]][0] in (ARRAY, STRUCT):
                left += reversed(self.members_of(*row))
            else:
                found += self.numbers_of(*row)
        return found

    def members_of(self, kind, path, offset, notes):
        opcode, words = self.types[kind]
        if opcode == ARRAY:
            stride, count = self.notes[kind][ARRAY_STRIDE][0], self.constants[words[1]][1]
            return [(words[0], path, offset + at * stride, notes) for at in range(count)]
        return [(one, self.path_of(path, kind, at), offset + self.notes[kind, at][OFFSET][0], self.notes[kind, at])
                for at, one in enumerate(words)]

    def numbers_of(self, kind, path, offset, notes):
        opcode, words = self.types[kind]
        if opcode == VECTOR:
            form = self.form_of(words[0])
            return [Leaf(path, offset + at * struct.calcsize(form), form) for at in range(words[1])]
        if opcode == MATRIX:
            return self.matrix_leaves(words, path, offset, notes)
        return [Leaf(path, offset, self.form_of(kind))]

    def path_of(self, path, kind, at):
        name = self.names.get((kind, at), '?')
        return path if HIDDEN.fullmatch(name) else (path + '.' + name).lstrip('.')

    def matrix_leaves(self, words, path, offset, notes):
        (_, (one, count)), stride = self.types[words[0]], notes[MATRIX_STRIDE][0]
        form = self.form_of(one)
        across, down = (struct.calcsize(form), stride) if ROW_MAJOR in notes else (stride, struct.calcsize(form))
        return [Leaf(path, offset + row * across + at * down, form) for row in range(words[1]) for at in range(count)]

    def resource(self, name):
        kind, storage = self.variables[name]
        notes, title = self.notes.get(name, {}), self.names.get(name, '?')
        place = (notes.get(DESCRIPTOR_SET, (0,))[0], notes.get(BINDING, (0,))[0])
        opcode, words = self.types.get(kind, (None, ()))
        if storage == VALUES:
            return self.picture(title, place, kind, notes)
        if storage in (INPUT, OUTPUT):
            return Resource(title, storage, None, (0, notes.get(LOCATION, (0,))[0]), storage == OUTPUT,
                            tuple(self.leaves_of(kind, '', 0, notes)))
        if opcode != STRUCT:
            raise Refused('%s: %s is an array of resources, and a case cannot give it' % (self.path, title))
        found = Resource(title, storage, CLASSES[storage], place, False)
        ends = self.types[words[-1]]
        fixed = words[:-1] if ends[0] == RUNTIME else words
        leaves = [leaf for at, one in enumerate(fixed) for leaf in self.leaves_of(
            one, self.path_of('', kind, at), self.notes[kind, at][OFFSET][0], self.notes[kind, at])]
        writes = storage == STORAGE and READ_ONLY not in notes and READ_ONLY not in self.notes[kind, len(words) - 1]
        more = {}
        if ends[0] == RUNTIME:
            last = self.notes[kind, len(words) - 1]
            more = {'start': last[OFFSET][0], 'stride': self.notes[words[-1]][ARRAY_STRIDE][0],
                    'tail': tuple(self.leaves_of(ends[1][0], self.path_of('', kind, len(words) - 1), 0, last))}
        return dataclasses.replace(found, leaves=tuple(leaves), writes=writes, **more)

    def picture(self, title, place, kind, notes):
        opcode, words = self.types.get(kind, (None, ()))
        if opcode == SAMPLER:
            return Resource(title, VALUES, SAMPLER_KIND, place, False)
        combined = opcode == SAMPLED
        opcode, words = self.types[words[0]] if combined else (opcode, words)
        if opcode != IMAGE or words[1] != FLAT or words[2] == 1 or words[3] or words[4] or words[5] not in (USED, FREE):
            raise Refused('%s: a case can give no picture as %s: only 1 picture of 2 dimensions, with no layers, '
                          'no samples and no comparison' % (self.path, title))
        free = words[5] == FREE
        return Resource(title, VALUES, COMBINED if combined else STORAGE_IMAGE if free else SAMPLED_IMAGE, place,
                        free and READ_ONLY not in notes, image=Image(self.form_of(words[0]), words[6] if free else 0))

    def takes(self, entry):
        return [self.resource(name) for name in self.entries[entry].uses
                if self.variables[name][1] in GIVEN]

    def locations(self, entry, storage):
        found = [self.resource(name) for name in self.entries[entry].uses if self.variables[name][1] == storage
                 and FIXED not in self.notes.get(name, {}) and self.types[self.variables[name][0]][0] != STRUCT]
        return sorted(found, key=lambda one: one.place)
