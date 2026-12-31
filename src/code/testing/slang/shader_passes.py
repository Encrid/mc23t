# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shader_passes runs an entry point as a pass: a compute shader over its groups,
or a vertex and a fragment shader over a picture.

Pass        The shaders of 1 pass, with their pipeline. A table makes it 1 time
            for all rows.
places_of   2 shaders of 1 pass that put 2 things at 1 binding do not fit.
with_set    Each file has a buffer of its own for its counters. 2 files would
            put it at 1 binding, so each gets a set that no shader uses.
Draw        A list of triangles, with no depth and no blending. Each picture
            starts with 0, and gets the name target and its location.
"""
import ctypes
import dataclasses
import struct

from building.slang.shader_counters import BUFFER, with_set
from testing.slang.row_answers import Refused, number
from testing.slang.shader_inputs import FORMATS, NUMBER, is_pushed, input_bytes
from testing.slang.shader_layouts import (COMBINED, INPUT, OUTPUT, SAMPLER_KIND, STORAGE_BUFFER, UNIFORM_BUFFER)

STAGES = {'Vertex': 1, 'Fragment': 16, 'GLCompute': 32}
COMPUTE, GRAPHICS, GENERAL, CLEAR = 1, 0, 1, 1
TRIANGLES, EVERY_COLOR, KEEP = 3, 15, 0
ATTRIBUTES = {('I', 1): 98, ('i', 1): 99, ('f', 1): 100, ('I', 2): 101, ('i', 2): 102, ('f', 2): 103, ('I', 3): 104,
              ('i', 3): 105, ('f', 3): 106, ('I', 4): 107, ('i', 4): 108, ('f', 4): 109}


def counts_by_x(text, count, what):
    sizes = [int(one) if one.isdigit() else 0 for one in text.split('x')]
    if len(sizes) != count or not all(sizes):
        raise Refused('%s is no %s: write %s' % (text, what, 'x'.join(['<number>'] * count)))
    return sizes


class Pass:
    def __init__(self, driver, stages):
        self.driver, self.stages, self.pipelines, self.counted = driver, stages, {}, {}
        for shader, entry, stage in stages:
            if entry not in shader.entries or shader.entries[entry].stage != stage:
                raise Refused('%s has no entry point %s of the stage %s' % (shader.path, entry, stage))
        self.places = self.places_of()
        self.pushed = next((one for one, _ in self.places.values() if is_pushed(one)), None)
        self.sets = self.made_sets()
        ranges = [driver.made('PushRange', stages=flags, size=len(input_bytes(one, [0] * len(one.leaves))))
                  for one, flags in self.places.values() if is_pushed(one)]
        self.layout = driver.new('PipelineLayout', set_count=len(self.layouts), sets=self.layouts,
                                 range_count=len(ranges), ranges=ranges)

    def places_of(self):
        found, counted = {}, []
        for shader, entry, stage in self.stages:
            for one in shader.takes(entry):
                if one.name == BUFFER:
                    counted.append((shader, one, STAGES[stage]))
                    continue
                old, flags = found.get('pushed' if is_pushed(one) else one.place, (one, 0))
                if old.name != one.name:
                    raise Refused('%s and %s are at the same binding %d of the set %d' % (old.name, one.name,
                                                                                         one.place[1], one.place[0]))
                found['pushed' if is_pushed(one) else one.place] = (one, flags | STAGES[stage])
        free = 1 + max([one.place[0] for one, _ in found.values()], default=0)
        for shader, one, flag in counted:
            at = self.counted.setdefault(shader.path, (shader, (free + len(self.counted), one.place[1])))[1]
            found[at] = (dataclasses.replace(one, place=at), found.get(at, (one, 0))[1] | flag)
        return found

    def made_sets(self):
        driver, rows = self.driver, [(one, flags) for one, flags in self.places.values() if not is_pushed(one)]
        self.layouts = []
        for number_of in range(1 + max([one.place[0] for one, _ in rows], default=-1)):
            mine = [driver.made('SetBinding', binding=one.place[1], type=one.kind, count=1, stages=flags)
                    for one, flags in rows if one.place[0] == number_of]
            self.layouts.append(ctypes.c_uint64(driver.new('DescriptorSetLayout', count=len(mine), bindings=mine)))
        if not self.layouts:
            return None
        sizes = [driver.made('PoolSize', type=one.kind, count=1) for one, _ in rows]
        pool = driver.new('DescriptorPool', sets=len(self.layouts), count=len(sizes), sizes=sizes)
        found = (ctypes.c_uint64 * len(self.layouts))()
        driver.vk('AllocateDescriptorSets', driver.device, ctypes.byref(driver.made(
            'DescriptorSetAllocateInfo', pool=pool, count=len(self.layouts), layouts=self.layouts)), found)
        return found

    def stage_rows(self, specials):
        found = []
        for shader, entry, stage in self.stages:
            code = shader.code
            if shader.path in self.counted:
                code = with_set(code, self.counted[shader.path][1][0])
            module = self.driver.new('ShaderModule', size=len(code), code=code)
            mine = [(place, data) for name, (place, data) in specials.items() if name in shader.specials]
            rows, data = [], b''
            for place, one in mine:
                rows.append(self.driver.made('SpecialEntry', number=place, offset=len(data), size=len(one)))
                data += one
            special = self.driver.made('Special', count=len(rows), entries=rows, size=len(data), data=data)
            found.append(self.driver.made('PipelineShaderStageCreateInfo', stage=STAGES[stage], module=module,
                                          name=entry.encode(), special=special))
        return found

    def pipeline(self, inputs):
        specials = {}
        for shader, _, _ in self.stages:
            for name, (place, form) in shader.specials.items():
                if name in inputs.given:
                    specials[name] = (place, b''.join(struct.pack('<' + form, number(word, form))
                                                      for word in inputs.words(name)[:1]))
        key = tuple(sorted(specials.items()))
        if key not in self.pipelines:
            name, info = self.pipeline_info(self.stage_rows(specials))
            found = ctypes.c_uint64()
            self.driver.vk('Create%sPipelines' % name, self.driver.device, ctypes.c_uint64(0), 1, ctypes.byref(info),
                           None, ctypes.byref(found))
            self.pipelines[key] = found
        return self.pipelines[key]

    def bound(self, inputs, reached):
        for one, _ in self.places.values():
            if is_pushed(one):
                continue
            image = buffer = None
            if one.name == BUFFER:
                counted = next(shader for shader, at in self.counted.values() if at == one.place)
                handle, size = reached.buffer_of(counted)
                buffer = self.driver.made('BufferRange', buffer=handle, size=size)
            elif one.kind in (UNIFORM_BUFFER, STORAGE_BUFFER):
                held = inputs.of(one)
                buffer = self.driver.made('BufferRange', buffer=held.handle, size=held.size)
            else:
                sampler = inputs.sampler(one) if one.kind in (SAMPLER_KIND, COMBINED) else 0
                view = inputs.of(one).view if one.image else 0
                image = self.driver.made('ImagePlace', sampler=sampler, view=view, layout=GENERAL)
            self.driver.vk('UpdateDescriptorSets', self.driver.device, 1, ctypes.byref(self.driver.made(
                'WriteDescriptorSet', set=self.sets[one.place[0]], binding=one.place[1], count=1, type=one.kind,
                image=image, buffer=buffer)), 0, None, gives=False)

    def record_places(self, point, pipeline, pushed):
        self.driver.record_command('BindPipeline', point, pipeline)
        if self.sets:
            self.driver.record_command('BindDescriptorSets', point, ctypes.c_uint64(self.layout), 0, len(self.sets),
                                       self.sets, 0, None)
        if self.pushed:
            self.driver.record_command('PushConstants', ctypes.c_uint64(self.layout), self.places['pushed'][1], 0,
                                       len(pushed), pushed)

    def run_pass(self, inputs, reached):
        self.bound(inputs, reached)
        pushed, pipeline = inputs.pushed(self.pushed) if self.pushed else b'', self.pipeline(inputs)
        made = self.made_for(inputs)
        with self.driver.recording():
            self.record_pass(made, pipeline, pushed)
        reached.keep_counts()


class Compute(Pass):
    def __init__(self, driver, shader, entry, groups):
        self.groups = counts_by_x(groups, 3, 'count of groups')
        super().__init__(driver, [(shader, entry, 'GLCompute')])

    def pipeline_info(self, stages):
        return 'Compute', self.driver.made('ComputePipelineCreateInfo', stage=stages[0], layout=self.layout, index=-1)

    def made_for(self, inputs):
        return None

    def record_pass(self, made, pipeline, pushed):
        self.record_places(COMPUTE, pipeline, pushed)
        self.driver.record_command('Dispatch', *self.groups)


class Draw(Pass):
    def __init__(self, driver, vertex, fragment, count, size):
        (self.count,), self.size = counts_by_x(count, 1, 'count of vertices'), counts_by_x(size, 2, 'size of a picture')
        self.attributes = vertex[0].locations(vertex[1], INPUT) if vertex[1] in vertex[0].entries else []
        self.colors = fragment[0].locations(fragment[1], OUTPUT) if fragment[1] in fragment[0].entries else []
        if [one.place[1] for one in self.colors] != list(range(len(self.colors))):
            raise Refused('%s writes its colors to locations that do not start at 0 or leave one out'
                          % fragment[0].path)
        super().__init__(driver, [(*vertex, 'Vertex'), (*fragment, 'Fragment')])

    def pipeline_info(self, stages):
        made, (across, down) = self.driver.made, self.size
        forms = [(one.leaves[0].form, len(one.leaves)) for one in self.attributes]
        if not all(form in ATTRIBUTES for form in forms):
            raise Refused('a vertex can have only numbers of 32 bits, and 4 of them at most for 1 name')
        bindings = [made('VertexBinding', binding=at, stride=NUMBER * count) for at, (_, count) in enumerate(forms)]
        places = [made('VertexAttribute', location=one.place[1], binding=at, format=ATTRIBUTES[form])
                  for at, (one, form) in enumerate(zip(self.attributes, forms))]
        colors = [ctypes.c_uint32(FORMATS[0, one.leaves[0].form][0]) for one in self.colors]
        return 'Graphics', made(
            'GraphicsPipelineCreateInfo', stage_count=len(stages), stages=stages, layout=self.layout, index=-1,
            next=made('PipelineRenderingCreateInfo', count=len(colors), formats=colors),
            vertex=made('PipelineVertexInputStateCreateInfo', binding_count=len(bindings), bindings=bindings,
                        attribute_count=len(places), attributes=places),
            assembly=made('PipelineInputAssemblyStateCreateInfo', topology=TRIANGLES),
            view=made('PipelineViewportStateCreateInfo', view_count=1, scissor_count=1, views=made(
                'View', width=across, height=down, far=1), scissors=made('Area', width=across, height=down)),
            raster=made('PipelineRasterizationStateCreateInfo', line_width=1),
            samples=made('PipelineMultisampleStateCreateInfo', samples=1),
            blend=made('PipelineColorBlendStateCreateInfo', count=len(colors), attachments=[
                made('BlendAttachment', mask=EVERY_COLOR) for _ in colors]))

    def targets(self, inputs):
        found = []
        for one in self.colors:
            name, form = 'target%d' % one.place[1], one.leaves[0].form
            found.append(inputs.new_picture(name, (form, *FORMATS[0, form], len(one.leaves)), self.size))
            inputs.wrote(dataclasses.replace(one, name=name))
        return found

    def vertices(self, inputs):
        found = []
        for one in self.attributes:
            values = inputs.numbers_of(one)
            if len(values) != self.count * len(one.leaves):
                raise Refused('%s has %d numbers for %d vertices, and the case gives %d' % (
                    one.name, self.count * len(one.leaves), self.count, len(values)))
            found.append(self.driver.buffer(struct.pack('<%d%s' % (len(values), one.leaves[0].form), *values))[0])
        return found

    def made_for(self, inputs):
        made, vertices = self.driver.made, self.vertices(inputs)
        colors = [made('RenderingAttachmentInfo', view=one.view, layout=GENERAL, load=CLEAR, store=KEEP)
                  for one in self.targets(inputs)]
        across, down = self.size
        return made('RenderingInfo', width=across, height=down, layers=1, count=len(colors), colors=colors), vertices

    def record_pass(self, made, pipeline, pushed):
        area, vertices = made
        self.driver.record_command('BeginRendering', ctypes.byref(area))
        self.record_places(GRAPHICS, pipeline, pushed)
        if vertices:
            kind = ctypes.c_uint64 * len(vertices)
            self.driver.record_command('BindVertexBuffers', 0, len(vertices), kind(*vertices), kind())
        self.driver.record_command('Draw', self.count, 1, 0, 0)
        self.driver.record_command('EndRendering')
