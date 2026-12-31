# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shader_inputs holds the buffers and the pictures of a run by their names. 2
passes that use 1 name use 1 thing, so the second one reads what the first one
wrote.

A case states each input. A shader that reads a binding with nothing in it ends
the driver, and it would give no reason.

FORMATS     The format of a picture in SPIR-V, the one of Vulkan and the count
            of its numbers. 0 is a picture whose shader names no format.
member_words
            A case can state each member of a block by its own name.
input_bytes The bytes of a buffer. A buffer with no fixed length gets as
            many elements as the case states.
Inputs      The same name can have a different layout in the next pass, for
            example as a block and as a buffer. Then the numbers move.
shown_lines 1 line for a buffer, and 1 line for each pixel of a picture.
"""
import ctypes
import dataclasses
import struct

from testing.slang.row_answers import Refused, numbers, shown
from testing.slang.shader_layouts import COMBINED, PUSHED, SAMPLER_KIND, UNIFORM_BUFFER

FORMATS = {(0, 'f'): (109, 4), (0, 'i'): (108, 4), (0, 'I'): (107, 4), (1, 'f'): (109, 4), (3, 'f'): (100, 1),
           (6, 'f'): (103, 2), (21, 'i'): (108, 4), (24, 'i'): (99, 1), (25, 'i'): (102, 2), (30, 'I'): (107, 4),
           (33, 'I'): (98, 1), (35, 'I'): (101, 2)}
FILTERS, EDGES = {'nearest': 0, 'linear': 1}, {'repeat': 0, 'clamp': 2}
USAGE, ROUND, NUMBER = 0x1f, 16, 4


@dataclasses.dataclass
class Buffer:
    resource: object
    handle: int
    place: int
    size: int

    def data(self):
        return ctypes.string_at(self.place, self.size)


@dataclasses.dataclass
class Picture:
    form: str
    format: int
    count: int
    shows: int
    size: tuple
    image: int
    view: int


def member_words(resource, given):
    found, left = [None] * len(resource.leaves), dict(given)
    for path, words in given.items():
        places = [at for at, leaf in enumerate(resource.leaves) if (leaf.path + '.').startswith(path + '.')]
        forms = [resource.leaves[at].form for at in places]
        values = numbers(words, lambda count, forms=forms: forms[min(count, len(forms) - 1)]) if forms else []
        if len(values) != len(places) or not places or any(found[at] is not None for at in places):
            raise Refused('%s.%s has %d numbers, and the case gives %d'
                          % (resource.name, path, len(places), len(words)))
        for at, value in zip(places, values):
            found[at] = value
    missing = [leaf.path for leaf, value in zip(resource.leaves, found) if value is None]
    if missing or resource.tail or not left:
        raise Refused('the case gives no number for %s.%s' % (resource.name, missing[0] if missing else '*'))
    return found


def form_at(resource):
    fixed, tail = resource.leaves, resource.tail or resource.leaves[-1:]
    return lambda at: (fixed[at] if at < len(fixed) else tail[(at - len(fixed)) % len(tail)]).form


def input_bytes(resource, values):
    fixed, tail = resource.leaves, resource.tail
    more = len(values) - len(fixed)
    if more < 0 or not tail and more or tail and (not more or more % len(tail)):
        raise Refused('%s has %d numbers%s, and the case gives %d' % (
            resource.name, len(fixed), ' and then %d in each element' % len(tail) if tail else '', len(values)))
    size = resource.start + more // len(tail) * resource.stride if tail else max(
        leaf.offset + struct.calcsize(leaf.form) for leaf in fixed)
    data = bytearray((size + ROUND - 1) // ROUND * ROUND if resource.kind == UNIFORM_BUFFER else size)
    for (form, offset), value in zip(places_of(resource, size), values):
        struct.pack_into('<' + form, data, offset, value)
    return bytes(data)


def places_of(resource, size):
    yield from ((leaf.form, leaf.offset) for leaf in resource.leaves)
    for start in range(resource.start, size, resource.stride) if resource.tail else ():
        yield from ((leaf.form, start + leaf.offset) for leaf in resource.tail)


def numbers_held(resource, data):
    return [struct.unpack_from('<' + form, data, offset)[0] for form, offset in places_of(resource, len(data))]


def size_of_picture(name, words):
    across, _, down = (words or [''])[0].partition('x')
    if not (across.isdigit() and down.isdigit() and int(across) and int(down)):
        raise Refused('%s is a picture, and its input starts with its size as <width>x<height>' % name)
    return int(across), int(down)


class Inputs:
    def __init__(self, driver, given):
        self.driver, self.given, self.held, self.used, self.writes = driver, given, {}, set(), []

    def words(self, name):
        self.used.add(name)
        if name not in self.given:
            raise Refused('the case gives no %s, and the shader uses it' % name)
        return self.given[name]

    def numbers_of(self, resource):
        mine = {name[len(resource.name) + 1:]: words for name, words in self.given.items()
                if name.startswith(resource.name + '.')}
        if resource.name in self.held:
            old = self.held[resource.name]
            return numbers_held(old.resource, old.data())
        if mine and resource.name not in self.given:
            self.used.update('%s.%s' % (resource.name, name) for name in mine)
            return member_words(resource, mine)
        return numbers(self.words(resource.name), form_at(resource))

    def wrote(self, resource):
        if resource.writes and resource.name not in self.writes:
            self.writes.append(resource.name)

    def of(self, resource):
        self.wrote(resource)
        if resource.image:
            return self.picture_of(resource)
        old = self.held.get(resource.name)
        layout = (resource.leaves, resource.tail, resource.start, resource.stride)
        if old and (old.resource.leaves, old.resource.tail, old.resource.start, old.resource.stride) == layout:
            return old
        data = input_bytes(resource, self.numbers_of(resource))
        self.held[resource.name] = Buffer(resource, *self.driver.buffer(data), len(data))
        return self.held[resource.name]

    def pushed(self, resource):
        return input_bytes(resource, self.numbers_of(resource))

    def picture_of(self, resource):
        form = resource.image.form
        if (resource.image.format, form) not in FORMATS:
            raise Refused('%s has the picture format %d of SPIR-V, and a case can give only numbers of 32 bits'
                          % (resource.name, resource.image.format))
        number, count = FORMATS[resource.image.format, form]
        old = self.held.get(resource.name)
        if old and old.format == number:
            return old
        if old:
            raise Refused('2 passes use %s with a different format' % resource.name)
        words = self.words(resource.name)
        size, skip = size_of_picture(resource.name, words), 3 if resource.kind == COMBINED else 1
        values = numbers(words[skip:], lambda _: form)
        if len(values) != size[0] * size[1] * count:
            raise Refused('%s has %d numbers, and the case gives %d' % (resource.name, size[0] * size[1] * count,
                                                                        len(values)))
        return self.new_picture(resource.name, (form, number, count, count), size, values)

    def new_picture(self, name, form, size, values=None):
        image, view = self.driver.picture(form[1], size, USAGE)
        found = self.held[name] = Picture(*form, size, image, view)
        staged = self.driver.buffer(struct.pack('<%d%s' % (len(values), form[0]), *values))[0] if values else None
        with self.driver.recording():
            self.driver.wait_before([image])
            if staged:
                self.driver.record_command('CopyBufferToImage', ctypes.c_uint64(staged), ctypes.c_uint64(image), 1, 1,
                                           self.whole(size))
        return found

    def whole(self, size):
        return ctypes.byref(self.driver.made('BufferCopy', aspect=1, layers=1, width=size[0], height=size[1], depth=1))

    def sampler(self, resource):
        words = self.words(resource.name)
        words = words if resource.kind == SAMPLER_KIND else words[1:3]
        if len(words) != 2 or words[0] not in FILTERS or words[1] not in EDGES:
            raise Refused('%s is a sampler, and its input is %s, then %s' % (resource.name, ' or '.join(FILTERS),
                                                                             ' or '.join(EDGES)))
        filters, edges = FILTERS[words[0]], EDGES[words[1]]
        found = self.driver.new('Sampler', magnify=filters, minify=filters, across=edges, down=edges, deep=edges)
        self.driver.owned.append(('DestroySampler', found))
        return found

    def unused(self):
        left = sorted(set(self.given) - self.used)
        if left:
            raise Refused('the case gives %s, and no shader of the run uses it' % left[0])

    def pixels(self, picture):
        across, down = picture.size
        size = across * down * picture.count
        staged, place = self.driver.buffer(bytes(NUMBER * size))
        with self.driver.recording():
            self.driver.record_command('CopyImageToBuffer', ctypes.c_uint64(picture.image), 1, ctypes.c_uint64(staged),
                                       1, self.whole(picture.size))
        return struct.unpack('<%d%s' % (size, picture.form), ctypes.string_at(place, NUMBER * size))

    def shown_lines(self):
        for name in self.writes:
            held = self.held[name]
            if isinstance(held, Buffer):
                data = held.data()
                forms = [form for form, _ in places_of(held.resource, len(data))]
                yield ' '.join([name] + [shown(*one) for one in zip(numbers_held(held.resource, data), forms)])
                continue
            values, (across, _) = self.pixels(held), held.size
            for at in range(0, len(values), held.count):
                pixel = [shown(value, held.form) for value in values[at:at + held.shows]]
                yield ' '.join([name, str(at // held.count % across), str(at // held.count // across), *pixel])

    def bytes_of(self, name):
        held = self.held[name]
        return held.data() if isinstance(held, Buffer) else struct.pack(
            '<%d%s' % (held.size[0] * held.size[1] * held.count, held.form), *self.pixels(held))


def is_pushed(resource):
    return resource.storage == PUSHED
