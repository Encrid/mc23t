# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""driver_features compares what a shader needs with what the driver can do.

A driver need not refuse a shader that it cannot run, so nobody would see a
wrong result. A capability that is not in the table is refused too.

CHAIN     The number of each structure of features, and how many it has.
NEEDS     A capability of SPIR-V: its number, its name, and the features that
          give it, each as <structure>:<place>. No feature: Vulkan 1.4 always
          has it.
COMPARES  The instructions that compare a depth. A case has no such picture.
Sources: https://docs.vulkan.org/spec/latest/appendices/spirvenv.html, the
table of the capabilities, and the header vulkan_core.h of Vulkan-Headers.
"""
import ctypes

from building.slang.shader_interface import instructions
from testing.slang.row_answers import Refused

CORE, FLOATS, MORE_FLOATS, SLOPES = 1000059000, 1000260000, 1000273000, 1000201000
NAMES = {'core': CORE, '11': 49, '12': 51, '13': 53, '14': 55, 'floats': FLOATS, 'more': MORE_FLOATS, 'slopes': SLOPES}
CHAIN = {CORE: 55, 49: 12, 51: 47, 53: 15, 55: 21, FLOATS: 12, MORE_FLOATS: 12, SLOPES: 2}
COMPARES = (89, 90, 93, 94, 97)
NEEDS = '''
0 Matrix; 1 Shader; 50 ImageQuery; 51 DerivativeControl; 49 StorageImageExtendedFormats; 61 GroupNonUniform;
62 GroupNonUniformVote; 63 GroupNonUniformArithmetic; 64 GroupNonUniformBallot; 65 GroupNonUniformShuffle;
66 GroupNonUniformShuffleRelative; 67 GroupNonUniformClustered; 68 GroupNonUniformQuad; 5301 ShaderNonUniform;
10 Float64 core:39; 11 Int64 core:40; 12 Int64Atomics 12:5 12:6; 22 Int16 core:41; 9 Float16 12:7; 39 Int8 12:8;
6033 AtomicFloat32Add floats:1 floats:5; 6034 AtomicFloat64Add floats:3 floats:7; 6095 AtomicFloat16Add more:1 more:6;
5612 AtomicFloat32MinMax more:3 more:8; 5613 AtomicFloat64MinMax more:4 more:9; 5616 AtomicFloat16MinMax more:2 more:7;
25 ImageGatherExtended core:28; 32 ClipDistance core:37; 33 CullDistance core:38; 35 SampleRateShading core:6;
41 SparseResidency core:42; 42 MinLod core:43; 52 InterpolationFunction core:6;
55 StorageImageReadWithoutFormat core:31; 56 StorageImageWriteWithoutFormat core:32;
4427 DrawParameters 11:11; 4441 VariablePointersStorageBuffer 11:7;
4442 VariablePointers 11:8; 4433 StorageBuffer16BitAccess 11:0; 4434 UniformAndStorageBuffer16BitAccess 11:1;
4435 StoragePushConstant16 11:2; 4436 StorageInputOutput16 11:3; 4448 StorageBuffer8BitAccess 12:2;
4449 UniformAndStorageBuffer8BitAccess 12:3; 4450 StoragePushConstant8 12:4; 5345 VulkanMemoryModel 12:41;
5346 VulkanMemoryModelDeviceScope 12:42; 5288 ComputeDerivativeGroupQuads slopes:0;
5350 ComputeDerivativeGroupLinear slopes:1; 5379 DemoteToHelperInvocation 13:5; 6016 DotProductInputAll 13:13;
6017 DotProductInput4x8Bit 13:13; 6018 DotProductInput4x8BitPacked 13:13; 6019 DotProduct 13:13;
6026 GroupNonUniformRotate 14:1; 5629 ExpectAssume 14:4; 6029 FloatControls2 14:3
'''


def needs_of(text):
    rows = [row.split() for row in text.split(';')]
    return {int(row[0]): (row[1], [(NAMES[one.split(':')[0]], int(one.split(':')[1])) for one in row[2:]])
            for row in rows}


KNOWN = needs_of(NEEDS)


def feature_chain():
    found, following = {}, None
    for number, count in reversed(CHAIN.items()):
        form = type('Features', (ctypes.Structure,), {'_fields_': [
            ('kind', ctypes.c_uint32), ('next', ctypes.c_void_p), ('has', ctypes.c_uint32 * count)]})
        found[number] = form(number, following)
        following = ctypes.addressof(found[number])
    return found, following


def lacking_in(shader, features):
    for number in shader.capabilities:
        if number not in KNOWN:
            raise Refused('%s needs the capability %d of SPIR-V, and driver_features.py does not know it'
                          % (shader.path, number))
        name, asked = KNOWN[number]
        if not all(features[form].has[at] for form, at in asked):
            raise Refused('%s needs the capability %s, and the driver has it not' % (shader.path, name))
    if any(opcode in COMPARES for opcode, _ in instructions(shader.code)):
        raise Refused('%s compares a depth with a picture, and a case can give no such picture' % shader.path)
