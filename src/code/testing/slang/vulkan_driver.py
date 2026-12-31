# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""vulkan_driver starts the pinned driver, and gives it buffers, pictures and
work. It opens the driver by its path. So it uses no loader, no registry and no
graphics card, and the machine cannot give a different one.

WAVE      The lanes of a wave. The driver takes them from the processor, and 2
          machines would get 2 results. So each one gets the smallest width.
OPTIONS   The driver reads them when it opens.
Driver    A call that does not succeed ends the run with its name.
release   Gives back the buffers and the pictures of 1 row.
recording The commands inside of it run at its end. It waits for the end, and
          lets each pass see what the one before wrote.
          A shader that never ends holds it. The time limit of the case then
          ends the process.
Source: https://docs.vulkan.org/spec/latest/, and for the options the file
lp_bld_init_common.c of Mesa.
"""
import contextlib
import ctypes
import os

from core.machine import machine_file
from testing.slang.driver_features import CORE, feature_chain
from testing.slang.row_answers import Refused
from testing.slang.vulkan_forms import STRUCTURES, structure

WAVE = 4
OPTIONS = {'LP_NATIVE_VECTOR_WIDTH': '128', 'MESA_SHADER_CACHE_DISABLE': 'true'}
START, INTERFACE, API = b'vk_icdGetInstanceProcAddr', 5, 1 << 22 | 4 << 12
PROPERTIES, PROPERTIES_11, DRIVER_PROPERTIES = 1000059001, 50, 1000196000
MEMORY_TYPES, HOST_VISIBLE, EVERY_STAGE, EVERY_USE, WHOLE = 32, 6, 0x10000, 0x18000, 1
GENERAL, CALLS = 1, machine_file('testing.slang')


class Driver:
    made = staticmethod(structure)

    def __init__(self, path):
        os.environ.update(OPTIONS)
        try:
            library = CALLS.open_library(path, OPTIONS)
            refused = library.vk_icdNegotiateLoaderICDInterfaceVersion(ctypes.byref(ctypes.c_uint32(INTERFACE)))
            self.find = library[START.decode()]
        except (OSError, AttributeError) as error:
            raise Refused('the driver %s does not start: %s' % (path, error)) from None
        if refused:
            raise Refused('the driver %s does not take the interface %d: error %d' % (path, INTERFACE, refused))
        self.find.restype, self.find.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_char_p]
        self.owned = []
        self.calls, self.instance = {}, ctypes.c_void_p()
        app = structure('ApplicationInfo', name=b'case', api=API)
        self.vk('CreateInstance', ctypes.byref(structure('InstanceCreateInfo', app=app)), None,
             ctypes.byref(self.instance))
        count, found = ctypes.c_uint32(1), ctypes.c_void_p()
        self.vk('EnumeratePhysicalDevices', self.instance, ctypes.byref(count), ctypes.byref(found))
        self.card = found
        self.told = self.properties()
        self.start_device()

    def vk(self, name, *given, gives=True):
        if name not in self.calls:
            place = self.find(self.instance or None, b'vk' + name.encode())
            if not place:
                raise Refused('the driver has no function vk%s' % name)
            self.calls[name] = ctypes.CFUNCTYPE(ctypes.c_int32 if gives else None)(place)
        result = self.calls[name](*given)
        if gives and result:
            raise Refused('the driver ends vk%s with the error %d' % (name, result))

    def properties(self):
        driver, eleven, whole = (ctypes.create_string_buffer(2048) for _ in range(3))
        for one, number, after in ((driver, DRIVER_PROPERTIES, None), (eleven, PROPERTIES_11, driver),
                                   (whole, PROPERTIES, eleven)):
            ctypes.c_uint32.from_buffer(one).value = number
            ctypes.c_void_p.from_buffer(one, 8).value = after and ctypes.addressof(after)
        self.vk('GetPhysicalDeviceProperties2', self.card, whole, gives=False)
        wave, api = ctypes.c_uint32.from_buffer(eleven, 64).value, ctypes.c_uint32.from_buffer(whole, 16).value
        if wave != WAVE:
            raise Refused('the driver runs waves of %d lanes, and each machine must have %d' % (wave, WAVE))
        texts = whole.raw[36:292], driver.raw[20 + 256:20 + 512]
        return 'driver: %s, %s, Vulkan %d.%d.%d' % (*(text.split(b'\0')[0].decode() for text in texts), api >> 22,
                                                    api >> 12 & 0x3ff, api & 0xfff)

    def start_device(self):
        self.features, chain = feature_chain()
        self.vk('GetPhysicalDeviceFeatures2', self.card, ctypes.byref(self.features[CORE]), gives=False)
        queue = structure('DeviceQueueCreateInfo', count=1, priorities=[ctypes.c_float(1)])
        self.device, self.queue, self.commands = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
        names = [ctypes.create_string_buffer(name) for name in EXTENSIONS]
        self.vk('CreateDevice', self.card, ctypes.byref(structure(
            'DeviceCreateInfo', next=chain, queue_count=1, queues=queue, extension_count=len(names),
            extensions=[ctypes.c_void_p(ctypes.addressof(name)) for name in names])), None, ctypes.byref(self.device))
        self.vk('GetDeviceQueue', self.device, 0, 0, ctypes.byref(self.queue), gives=False)
        pool = self.new('CommandPool', flags=2)
        self.vk('AllocateCommandBuffers', self.device, ctypes.byref(structure(
            'CommandBufferAllocateInfo', pool=pool, count=1)), ctypes.byref(self.commands))

    def new(self, name, form=None, **values):
        found = ctypes.c_uint64()
        self.vk('Create' + name, self.device, ctypes.byref(structure((form or name) + 'CreateInfo', **values)), None,
             ctypes.byref(found))
        return found.value

    def memory(self, name, owner, visible):
        needs, memory = STRUCTURES['Needs'](), ctypes.c_uint64()
        self.vk('Get%sMemoryRequirements' % name, self.device, ctypes.c_uint64(owner), ctypes.byref(needs), gives=False)
        types = ctypes.create_string_buffer(1024)
        self.vk('GetPhysicalDeviceMemoryProperties', self.card, types, gives=False)
        flags = [ctypes.c_uint32.from_buffer(types, 4 + 8 * at).value for at in range(MEMORY_TYPES)]
        kind = next(at for at, one in enumerate(flags) if needs.types >> at & 1 and one & visible == visible)
        self.vk('AllocateMemory', self.device, ctypes.byref(structure(
            'MemoryAllocateInfo', size=needs.size, type=kind)), None, ctypes.byref(memory))
        self.owned += [('Destroy' + name, owner), ('FreeMemory', memory.value)]
        return memory

    def bind_memory(self, name, owner, memory):
        self.vk('Bind%sMemory' % name, self.device, ctypes.c_uint64(owner), memory, ctypes.c_uint64(0))

    def buffer(self, data):
        found, place = self.new('Buffer', size=len(data), usage=0xb3), ctypes.c_void_p()
        memory = self.memory('Buffer', found, HOST_VISIBLE)
        self.bind_memory('Buffer', found, memory)
        self.vk('MapMemory', self.device, memory, ctypes.c_uint64(0), ctypes.c_uint64(len(data)), 0,
                ctypes.byref(place))
        (ctypes.c_char * len(data)).from_address(place.value).raw = data
        return found, place.value

    def picture(self, form, size, usage):
        found = self.new('Image', type=1, format=form, width=size[0], height=size[1], depth=1, levels=1, layers=1,
                         samples=1, usage=usage)
        self.bind_memory('Image', found, self.memory('Image', found, 0))
        area = structure('Range', aspect=WHOLE, levels=1, layers=1)
        view = self.new('ImageView', image=found, type=1, format=form, range=area)
        self.owned.insert(0, ('DestroyImageView', view))
        return found, view

    def release(self):
        for name, one in self.owned:
            self.vk(name, self.device, ctypes.c_uint64(one), None, gives=False)
        self.owned = []

    @contextlib.contextmanager
    def recording(self):
        self.vk('BeginCommandBuffer', self.commands, ctypes.byref(structure('CommandBufferBeginInfo', flags=1)))
        self.wait_before()
        yield
        self.wait_before()
        self.vk('EndCommandBuffer', self.commands)
        self.vk('QueueSubmit', self.queue, 1, ctypes.byref(structure('SubmitInfo', count=1, commands=[self.commands])),
             ctypes.c_uint64(0))
        self.vk('QueueWaitIdle', self.queue)

    def record_command(self, name, *given):
        self.vk('Cmd' + name, self.commands, *given, gives=False)

    def wait_before(self, pictures=()):
        ready = [structure('ImageMemoryBarrier', to=EVERY_USE, new=GENERAL, image=one,
                      range=structure('Range', aspect=WHOLE, levels=1, layers=1)) for one in pictures]
        self.vk('CmdPipelineBarrier', self.commands, EVERY_STAGE, EVERY_STAGE, 0, 1,
             ctypes.byref(structure('MemoryBarrier', **{'from': EVERY_USE, 'to': EVERY_USE})), 0, None, len(ready),
             (STRUCTURES['ImageMemoryBarrier'] * len(ready))(*ready) if ready else None, gives=False)


EXTENSIONS = (b'VK_KHR_compute_shader_derivatives', b'VK_EXT_shader_atomic_float', b'VK_EXT_shader_atomic_float2')
