# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""vulkan_forms has the structures of Vulkan that a run of a shader fills.

FORMS   The name of a structure without Vk, the number of its type, and its
        fields. A letter gives the form of a field. A name is a structure
        inside of the other one.
LETTERS u is a number of 32 bits, and i has a sign. q has 64 bits, also for a
        handle. z is a size, p an address, and f a float.
structure
        An address can come from a structure, a list of them, or some bytes.
        The result holds them, so they stay until the call is over.
Source: the header vulkan_core.h in
https://github.com/KhronosGroup/Vulkan-Headers.
"""
import ctypes

LETTERS = {'u': ctypes.c_uint32, 'i': ctypes.c_int32, 'q': ctypes.c_uint64, 'z': ctypes.c_size_t,
           'p': ctypes.c_void_p, 'f': ctypes.c_float}
FORMS = '''
ApplicationInfo 0 name:p version:u engine:p engine_version:u api:u
InstanceCreateInfo 1 flags:u app:p layer_count:u layers:p extension_count:u extensions:p
DeviceQueueCreateInfo 2 flags:u family:u count:u priorities:p
DeviceCreateInfo 3 flags:u queue_count:u queues:p layer_count:u layers:p extension_count:u extensions:p features:p
SubmitInfo 4 wait_count:u waits:p stages:p count:u commands:p signal_count:u signals:p
MemoryAllocateInfo 5 size:q type:u
BufferCreateInfo 12 flags:u size:q usage:u sharing:u family_count:u families:p
ImageCreateInfo 14 flags:u type:u format:u width:u height:u depth:u levels:u layers:u samples:u tiling:u usage:u
 sharing:u family_count:u families:p layout:u
ImageViewCreateInfo 15 flags:u image:q type:u format:u red:u green:u blue:u alpha:u range:Range
ShaderModuleCreateInfo 16 flags:u size:z code:p
PipelineShaderStageCreateInfo 18 flags:u stage:u module:q name:p special:p
PipelineVertexInputStateCreateInfo 19 flags:u binding_count:u bindings:p attribute_count:u attributes:p
PipelineInputAssemblyStateCreateInfo 20 flags:u topology:u restart:u
PipelineViewportStateCreateInfo 22 flags:u view_count:u views:p scissor_count:u scissors:p
PipelineRasterizationStateCreateInfo 23 flags:u clamp:u discard:u polygon:u cull:u front:u bias:u bias_constant:f
 bias_clamp:f bias_slope:f line_width:f
PipelineMultisampleStateCreateInfo 24 flags:u samples:u shading:u least:f mask:p alpha_coverage:u alpha_one:u
PipelineColorBlendStateCreateInfo 26 flags:u logic_on:u logic:u count:u attachments:p red:f green:f blue:f alpha:f
GraphicsPipelineCreateInfo 28 flags:u stage_count:u stages:p vertex:p assembly:p tessellation:p view:p raster:p
 samples:p depth:p blend:p dynamic:p layout:q pass:q subpass:u base:q index:i
ComputePipelineCreateInfo 29 flags:u stage:PipelineShaderStageCreateInfo layout:q base:q index:i
PipelineLayoutCreateInfo 30 flags:u set_count:u sets:p range_count:u ranges:p
SamplerCreateInfo 31 flags:u magnify:u minify:u level:u across:u down:u deep:u bias:f anisotropic:u most_anisotropy:f
 compares:u compare:u least_level:f most_level:f border:u unnormalized:u
DescriptorSetLayoutCreateInfo 32 flags:u count:u bindings:p
DescriptorPoolCreateInfo 33 flags:u sets:u count:u sizes:p
DescriptorSetAllocateInfo 34 pool:q count:u layouts:p
WriteDescriptorSet 35 set:q binding:u element:u count:u type:u image:p buffer:p texel:p
CommandPoolCreateInfo 39 flags:u family:u
CommandBufferAllocateInfo 40 pool:q level:u count:u
CommandBufferBeginInfo 42 flags:u inheritance:p
ImageMemoryBarrier 45 from:u to:u old:u new:u source:u target:u image:q range:Range
MemoryBarrier 46 from:u to:u
RenderingInfo 1000044000 flags:u x:i y:i width:u height:u layers:u mask:u count:u colors:p depth:p stencil:p
RenderingAttachmentInfo 1000044001 view:q layout:u resolve:u resolved:q resolved_layout:u load:u store:u red:f green:f
 blue:f alpha:f
PipelineRenderingCreateInfo 1000044002 mask:u count:u formats:p depth:u stencil:u
Range - aspect:u level:u levels:u layer:u layers:u
Needs - size:q align:q types:u
SetBinding - binding:u type:u count:u stages:u samplers:p
PoolSize - type:u count:u
BufferRange - buffer:q offset:q size:q
ImagePlace - sampler:q view:q layout:u
PushRange - stages:u offset:u size:u
Special - count:u entries:p size:z data:p
SpecialEntry - number:u offset:u size:z
VertexBinding - binding:u stride:u rate:u
VertexAttribute - location:u binding:u format:u offset:u
View - x:f y:f width:f height:f near:f far:f
Area - x:i y:i width:u height:u
BlendAttachment - on:u source:u target:u operation:u alpha_source:u alpha_target:u alpha_operation:u mask:u
BufferCopy - offset:q row:u rows:u aspect:u level:u layer:u layers:u x:i y:i z:i width:u height:u depth:u
'''


def forms_of(text):
    found, numbers = {}, {}
    rows = [row.split() for row in text.replace('\n ', ' ').strip().split('\n')]
    waiting = sorted(rows, key=lambda row: (row[1] != '-', row[0] == 'ComputePipelineCreateInfo'))
    for name, number, *fields in waiting:
        fields = [(field.partition(':')[0], field.partition(':')[2]) for field in fields]
        head = [] if number == '-' else [('kind', ctypes.c_uint32), ('next', ctypes.c_void_p)]
        found[name] = type(name, (ctypes.Structure,), {'_fields_': head + [
            (field, LETTERS.get(form) or found[form]) for field, form in fields]})
        numbers[name] = None if number == '-' else int(number)
    return found, numbers


STRUCTURES, NUMBERS = forms_of(FORMS)


def address(value, held):
    if isinstance(value, list):
        value = (type(value[0]) * len(value))(*value) if value else None
    elif isinstance(value, bytes):
        value = ctypes.create_string_buffer(value, len(value) + 1)
    held.append(value)
    return None if value is None else ctypes.addressof(value)


def structure(form, **values):
    one, held = STRUCTURES[form](), []
    addresses = {name for name, kind in one._fields_ if kind is ctypes.c_void_p}
    if NUMBERS[form] is not None:
        one.kind = NUMBERS[form]
    for name, value in values.items():
        held.append(value)
        setattr(one, name, address(value, held) if name in addresses and not isinstance(value, int) else value)
    one.held = held
    return one
