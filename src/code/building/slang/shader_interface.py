# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shader_interface writes what a file of SPIR-V needs from the program that
loads it. A case of a test claims these lines.

    python shader_interface.py <file>

    entry run_all GLCompute 8 1 1
    set 0 binding 1 values

It reads the built file and not the source, so the case tests what the program
gets.

STAGES       The names of the execution models. A model that is not here stops
             the run with its number.
STARTS       The stages that the tools can start, with the bit of Vulkan. The
             build refuses each other one, since no case could run it.
OPCODES      The instructions that it reads.
Sources: the grammar in https://github.com/KhronosGroup/SPIRV-Headers.
"""
import struct
import sys
from pathlib import Path

MAGIC, START = 0x07230203, 5
OPCODES = {'name': 5, 'entry': 15, 'mode': 16, 'decorate': 71}
LOCAL_SIZE, BINDING, DESCRIPTOR_SET = 17, 33, 34
STAGES = {0: 'Vertex', 1: 'TessellationControl', 2: 'TessellationEvaluation', 3: 'Geometry', 4: 'Fragment',
          5: 'GLCompute', 5313: 'RayGenerationKHR', 5314: 'IntersectionKHR', 5315: 'AnyHitKHR',
          5316: 'ClosestHitKHR', 5317: 'MissKHR', 5318: 'CallableKHR', 5364: 'TaskEXT', 5365: 'MeshEXT'}
STARTS = {'Vertex': 1, 'Fragment': 16, 'GLCompute': 32}


def instructions(code):
    words = struct.unpack('<%dI' % (len(code) // 4), code) if len(code) % 4 == 0 else ()
    if words[:1] != (MAGIC,):
        sys.exit('shader_interface.py: the file is not SPIR-V')
    at = START
    while at < len(words):
        count = words[at] >> 16
        if not count or at + count > len(words):
            sys.exit('shader_interface.py: the file ends inside an instruction')
        yield words[at] & 0xffff, words[at + 1:at + count]
        at += count


def text_of(words):
    return struct.pack('<%dI' % len(words), *words).split(b'\0')[0].decode('utf-8')


def entries_in(code):
    for words in [words for opcode, words in instructions(code) if opcode == OPCODES['entry']]:
        if words[0] not in STAGES:
            sys.exit('shader_interface.py: the execution model %d has no name here' % words[0])
        yield words[1], text_of(words[2:]), STAGES[words[0]]


def interface_of(code):
    names, sizes, places = {}, {}, {}
    for opcode, words in instructions(code):
        if opcode == OPCODES['name']:
            names[words[0]] = text_of(words[1:])
        elif opcode == OPCODES['mode'] and words[1] == LOCAL_SIZE:
            sizes[words[0]] = ' %d %d %d' % words[2:]
        elif opcode == OPCODES['decorate'] and words[1] in (BINDING, DESCRIPTOR_SET):
            places.setdefault(words[0], {})[words[1]] = words[2]
    found = ['entry %s %s%s' % (name, stage, sizes.get(one, '')) for one, name, stage in entries_in(code)]
    return found + ['set %d binding %d %s' % (held.get(DESCRIPTOR_SET, 0), held.get(BINDING, 0), names.get(one, '?'))
                    for one, held in sorted(places.items(), key=lambda pair: sorted(pair[1].items(), reverse=True))]


def main():
    print('\n'.join(interface_of(Path(sys.argv[1]).read_bytes())))


if __name__ == '__main__':
    main()
