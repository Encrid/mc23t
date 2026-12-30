# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""wasm_modules: the branches, the leaks and the refused calls of a WebAssembly
module reach the report through the memory that the module shows its host.

The project has a kind of its own for a module, and a host. The host does what
the header branches.h asks of each host. It writes the plan into the area, calls
the module, and then gives each chunk of the area to the files of the run. The
module takes a block for each number that it gets. It drops the block only for a
number over a drawn limit.

HOST     The host in Python. It starts the module with the engine wasmtime, which
         is a source of the project.
KEEPER   A library with the 3 functions of the headers that write the files.
cases    `high` and `low` reach the 2 sides, and `low` leaves blocks. In some
         seeds there is no `high`. `refused` makes the call fail, and `trapped`
         must be red.
STORES   The guard lets no fetch write into the usual archives, so the engine is
         in a store of its own.
area     A module of a plain build shows no area.
"""
import hashlib
import json
import re

from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

MODULE = '''#include "{name}_heap.h"

[[clang::export_name("pick")]] int {name}_pick(int number)
{{
    int *kept = malloc(sizeof(*kept));

    if (!kept)
        return (-1);
    *kept = number;
    if (*kept > {limit}) {{
        free(kept);
        return (1);
    }}
    return (0);
}}
'''
HEAP = '''#include "{name}_heap.h"

void *malloc(size_t size)
{{
    static unsigned char heap[4096];
    static size_t used;

    used += size;
    return (heap + used - size);
}}

void free(void *at)
{{
    (void)at;
}}
'''
HEADER = '#pragma once\n\n#include <stddef.h>\n\nvoid *malloc(size_t size);\nvoid free(void *at);\n'
KEEPER = '''#include "branches.h"
#include "counts.h"
#include "places.h"
#include "places_told.h"

int keep_branches(const unsigned char *bytes, size_t start, size_t count)
{
    return (c23_branches_keep(bytes, start, count) != nullptr);
}

int keep_counts(char *line, const char *path, const int64_t *counts, size_t slots)
{
    return (c23_counts_keep(line, path, counts, slots));
}

int give_plan(char *plan, size_t room)
{
    return (c23_places_give(plan, room));
}

int tell_places(char *plan)
{
    c23_places_tell(plan);
    return (1);
}
'''
HOST = '''import ctypes
import struct
import sys
from pathlib import Path


class Vector(ctypes.Structure):
    _fields_ = [('size', ctypes.c_size_t), ('data', ctypes.c_void_p)]


class Value(ctypes.Structure):
    _fields_ = [('kind', ctypes.c_uint8), ('of', ctypes.c_int64)]


class Module:
    def __init__(self, engine, path):
        self.engine = ctypes.CDLL(str(next(one for one in sorted(Path(engine).glob('lib/*wasmtime*'))
                                           if one.suffix in ('.dll', '.so'))))
        data = Path(path).read_bytes()
        store = self.asked('wasm_store_new', self.asked('wasm_engine_new'))
        binary = ctypes.create_string_buffer(data, len(data))
        module = self.asked('wasm_module_new', store, ctypes.byref(Vector(len(data), ctypes.addressof(binary))))
        made = self.asked('wasm_instance_new', store, module, ctypes.byref(Vector(0, None)), None)
        types, externs = Vector(), Vector()
        self.asked('wasm_module_exports', module, ctypes.byref(types))
        self.asked('wasm_instance_exports', made, ctypes.byref(externs))
        kinds, items = ((ctypes.c_void_p * one.size).from_address(one.data) for one in (types, externs))
        self.named = {self.name_of(kinds[at]): items[at] for at in range(types.size)}
        held = self.asked('wasm_extern_as_memory', self.named['memory'])
        self.bytes = (ctypes.c_ubyte * self.asked('wasm_memory_data_size', held)).from_address(
            self.asked('wasm_memory_data', held))

    def asked(self, name, *given):
        call = getattr(self.engine, name)
        call.restype = ctypes.c_void_p
        return call(*(ctypes.c_void_p(one) if isinstance(one, int) else one for one in given))

    def name_of(self, kind):
        name = Vector.from_address(self.asked('wasm_exporttype_name', kind))
        return ctypes.string_at(name.data, name.size).decode()

    def words(self, at, count):
        return struct.unpack_from('<%dI' % count, bytes(self.bytes[at:at + 4 * count]))

    def area(self):
        value = Value()
        self.asked('wasm_global_get', self.asked('wasm_extern_as_global', self.named['c23b_branches']),
                   ctypes.byref(value))
        return self.words(value.of & 0xffffffff, 7)

    def pick(self, number):
        given, got = Value(0, number), Value()
        self.asked('wasm_func_call', self.asked('wasm_extern_as_func', self.named['pick']),
                   ctypes.byref(Vector(1, ctypes.addressof(given))), ctypes.byref(Vector(1, ctypes.addressof(got))))
        return ctypes.c_int32(got.of).value


def kept(module, keeper, branches, branches_end, counts, counts_end):
    while branches < branches_end:
        bits, start = module.words(branches, 2)
        if not bits:
            branches += 4
            continue
        assert keeper.keep_branches(bytes(module.bytes[branches + 8:branches + 8 + bits]), ctypes.c_size_t(start),
                                    ctypes.c_size_t(bits))
        branches += (8 + bits + 3) // 4 * 4
    while counts < counts_end:
        slots, length = module.words(counts, 2)
        if not slots:
            counts += 4
            continue
        path = bytes(module.bytes[counts + 8 + 8 * slots:counts + 8 + 8 * slots + length])
        room = ctypes.create_string_buffer(length + 2 + 22 * slots)
        assert keeper.keep_counts(room, path, bytes(module.bytes[counts + 8:counts + 8 + 8 * slots]),
                                  ctypes.c_size_t(slots))
        counts += (8 + 8 * slots + length + 1 + 7) // 8 * 8


def main():
    module, keeper = Module(sys.argv[1], sys.argv[2]), ctypes.CDLL(sys.argv[3])
    if 'c23b_branches' not in module.named:
        print('no area')
        return print(*(module.pick(int(one)) for one in sys.argv[4:]))
    version, *chunks, plan, room = module.area()
    text = (ctypes.c_char * room).from_buffer(module.bytes, plan)
    assert version == 1 and keeper.give_plan(text, ctypes.c_size_t(room))
    print(*(module.pick(int(one)) for one in sys.argv[4:]))
    kept(module, keeper, *chunks)
    keeper.tell_places(text)


main()
'''
KIND = '''
[variables]
module = ["-target", "wasm32-freestanding", "-O2", "-nostdlib", "-Wl,--no-entry", "{c}",
          "-Wno-unused-command-line-argument"]
[kinds.wasm_module]
output = "{name}.wasm"
probed = ["-Wl,--export=c23b_branches", "{tree}/c23b_area.c"]
each = { run = ["{zig}", "cc", "-c", "{module}", "{defines}", "{include}", "{source}",
                "-MD", "-MF", "{deps}", "-o", "{object}"] }
steps = [
    { run = ["{zig}", "cc", "{module}", "-o", "{output}", "{objects}", "{probed}"] },
]
'''
ENGINE = '''
[[source]]
name = "wasmtime"
url = "https://github.com/bytecodealliance/wasmtime/releases/download/v48.0.5/{wasmtime_archive}"
sha256 = "{wasmtime_sha256}"
into = "{build}/third_party/wasmtime"
top = "{wasmtime_top}"
license = "{wasmtime}/LICENSE"
'''
ARCHIVES = {
    'x86_64-windows-gnu': (
        'x86_64-mingw-c-api', 'zip', '7842335b4199bb5cdf3031c0d9084db17ab3d0619829726ed19576d48b5b8ead'),
    'x86_64-linux-gnu': (
        'x86_64-linux-c-api', 'tar.xz', '81fffe5fe895c7f8f84a744f4d4d165dda28793d00ee943ee71fcfb6ab5ed923'),
    'aarch64-linux-gnu': (
        'aarch64-linux-c-api', 'tar.xz', '3fd35813cf4a922b968fa3dbd12a300ecea032181a895c4ffe7b1f6f2824fca6'),
    'aarch64-windows-gnu': (
        'aarch64-windows-c-api', 'zip', 'a1b598234681cc04f56f7cb79bcd83f8e001f5545c26ad51363c38102c0065d8')}
SIDES, KEPT = 'the branches of a module reach the report', 'the counts of a module reach the report'
REFUSED, TRAPPED = 'a call of a module fails at its place', 'a call of a module at a trap makes the case red'
PLAIN, NOBODY = 'a module of a plain build shows no area', 'the run judges each case'
STORES = {'engine': ('archives',)}
CLAIMS = SIDES, KEPT, REFUSED, TRAPPED, PLAIN, NOBODY
AREA = '__start_c23b, __stop_c23b, __start_c23l, __stop_c23l, c23b_plan, sizeof'
FAULTS = {
    'the area names no branches': (
        'instrumenting/c/code_rewriter.py', AREA, AREA.replace('__stop_c23b', '__start_c23b'), SIDES),
    'the area names no counts': (
        'instrumenting/c/code_rewriter.py', AREA, AREA.replace('__stop_c23l', '__start_c23l'), KEPT),
    'the area names a wrong place for the plan': (
        'instrumenting/c/code_rewriter.py', AREA, AREA.replace('c23b_plan', 'c23b_plan + 2000'), REFUSED)}
SIDE = re.compile(r'^(src/\S+?):(\d+):\d+: (no case .+)$', re.M)
LEAK = re.compile(r'^leaks: (\w+ (?:keeps|gives back) .+)$', re.M)


def case(name, module, numbers, said, **more):
    return {'name': name, 'run': [
        '{python}', 'tests/host.py', '{wasmtime}', '{out}/%s.wasm' % module, '{out}/%s_keeper{library}' % module,
        *map(str, numbers)], 'process': 'command', 'kind': 'whole', 'catches': 'a result that stays in the module',
        'claims': {'status': 0, 'line': [said]}, 'false': {'run': ['{python}', '-c', 'print()'], 'breaks': 'line'},
        **more}


def files_for(name, limit):
    top, words = 'src/%s/%s' % (name, name), {'name': name, 'limit': limit}
    artifacts = [
        {'name': name, 'kind': 'wasm_module', 'sources': [top + '.c', top + '_heap.c'], 'include': ['src/' + name]},
        {'name': name + '_keeper', 'kind': 'library', 'test': True, 'sources': ['tests/keeper.c'],
         'include': ['{toolchain}/instrumenting/runtime/c']}]
    targets = {target: {'wasmtime_archive': 'wasmtime-v48.0.5-%s.%s' % (kind, ending), 'wasmtime_sha256': digest,
                        'wasmtime_top': 'wasmtime-v48.0.5-' + kind}
               for target, (kind, ending, digest) in ARCHIVES.items()}
    return {top + '.c': MODULE.format(**words), top + '_heap.c': HEAP.format(**words), top + '_heap.h': HEADER,
            'tests/keeper.c': KEEPER, 'tests/host.py': HOST, '.toolchain/config/kinds.toml': KIND + ENGINE,
            '.toolchain/config/targets.toml': toml_text({'targets': targets}),
            '.toolchain/config/artifacts.toml': toml_text({'artifact': artifacts})}


def tested(world, name, files, cases, *more):
    text = 'code = ["src/*/*"]\n' + toml_text({'case': cases})
    root = world.folder('project', Project(name, (), tuple({**files, 'tests/cases/main.toml': text}.items())))
    tools = world.tools.with_store('engine')
    if not more:
        fetched = tools.run(root, 'fetch')
        claim(not fetched.status, '%s: %s' % (PLAIN, fetched.text[-2000:]))
    return tools.run(root, 'test', *more)


def holds(draw, world):
    name, limit, with_high = draw.word(), 5 + draw.below(50), int(draw.seed) % 2 == 0
    files, place = files_for(name, limit), 'src/%s/%s.c:%s_pick:malloc' % (name, name, name)
    high, low = [limit + 1 + draw.below(9) for _ in range(2)], [draw.below(limit) for _ in range(1 + draw.below(4))]
    cases = [case('low', name, low, ' '.join('0' for _ in low))] + [case('high', name, high, '1 1')] * with_high
    plain = tested(world, name, files, [case('plain', name, high, 'no area')])
    claim('plain: as written' in plain.text, '%s: %s' % (PLAIN, plain.text[-2000:]))
    failed = case('refused', name, high, '-1 -1', fail=[{'at': place}])
    said = tested(world, name, files, [*cases, failed], '--branches', '--leaks')
    tail = said.text[-3000:]
    claim('branches: ' in said.text, '%s: %s' % (NOBODY, tail))
    claim('refused: as written' in said.text, '%s: %s' % (REFUSED, tail))
    lines = [files['src/%s/%s%s.c' % (name, name, one)].split('\n') for one in ('', '_heap')]
    left = set() if with_high else {
        ('src/%s/%s.c' % (name, name), str(lines[0].index('    if (*kept > %d) {' % limit) + 1),
         'no case makes this condition true'),
        ('src/%s/%s_heap.c' % (name, name), str(lines[1].index('void free(void *at)') + 1),
         'no case calls this function')}
    claim(set(SIDE.findall(said.text)) == left, '%s: left are %s: %s' % (SIDES, sorted(left), tail))
    kept = ['low keeps %d memory' % len(low)]
    claim(LEAK.findall(said.text) == kept, '%s: %s: %s' % (KEPT, kept, tail))
    trapped = tested(world, name, files, [case('trapped', name, high, '1 1', fail=[{'trap': place}])], '--leaks')
    claim(trapped.status and place in trapped.text, '%s: %s' % (TRAPPED, trapped.text[-2000:]))
    return hashlib.sha256(json.dumps([name, limit, high, low]).encode()).hexdigest()
