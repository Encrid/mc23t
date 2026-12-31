# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""clean_outputs: an output holds nothing that nobody asked for: no code, and no
place on the disk.

The rule builds programs of several languages and a library with 1 small
function, for a drawn target. No output may hold a folder of this PC, in the
text of 1 or of 2 bytes for each letter. The code of the library must stay small.

If the code itself asks for its own place, only a package can tell. So the rule
also packs a library whose header asks for its file. The output then holds no
place, or `pack` names the output.

TARGETS  The bytes of code that a library with 1 small function may have. On
         2026-12-30 it had 4150, 4120, 42 and 52, in this order. The start of a
         library of Windows takes 1 page of its own.
code_of  The bytes of the sections with code, from the table of the binary.
targets  A run with a planted fault builds only for the target of its claim. A fault
         with no target of its own shows on Linux, where the symbols of C are in
         the output. On Windows they are in a file beside it.
"""
import struct
from pathlib import Path

from projects.claims import claim
from projects.small_projects import Project, draw_project, files_of
from projects.toml_text import toml_text

ARTIFACTS = '.toolchain/config/artifacts.toml'
PLACE, CODE = 'holds a place of this PC', 'a library has code of the compiler for '
WINDOWS, LINUX = 'x86_64-windows-gnu', ('x86_64-linux-gnu', 'aarch64-linux-gnu')
TARGETS = {'x86_64-windows-gnu': 4608, 'aarch64-windows-gnu': 4608,
           'x86_64-linux-gnu': 512, 'aarch64-linux-gnu': 512}
FEWER, UNTOLD = 'the build makes each output', 'pack names a library with a place of this PC'
CLAIMS = (*('an output of %s %s' % (one, PLACE) for one in ('c', 'cxx', 'csharp', 'slang')),
          *(CODE + one for one in TARGETS), FEWER, UNTOLD)
FAULTS = {
    'an output of C keeps where it was made': (
        'toolchain.toml', '"-g0", "-s", "-fno-sanitize=undefined"', '"-g", "-fno-sanitize=undefined"',
        'an output of c ' + PLACE),
    'an output of C# keeps where it was made': (
        'toolchain.toml', '["-optimize+", "-debug-"]', '["-optimize+", "-debug:portable"]',
        'an output of csharp ' + PLACE),
    'a library of x86_64 Windows holds the runtime of the compiler': (
        'toolchain.toml', 'runtime = ["{toolchain}/building/runtime/windows_x86_64_move.c", '
        '"{toolchain}/building/runtime/windows_x86_64_fill.c", "{work}.imports.a"]', 'runtime = []',
        CODE + WINDOWS)}
SMALL = '''#include <string.h>

#ifdef _WIN32
#define SHARED [[gnu::dllexport]]
#else
#define SHARED [[gnu::visibility("default")]]
#endif

SHARED void *{name}_copy(void *to, const void *from, size_t len);

void *{name}_copy(void *to, const void *from, size_t len)
{{
    return (memcpy(to, from, len));
}}
'''
ASKS = '''#ifndef {upper}_H
#define {upper}_H

static inline const char *{name}_place(void)
{{
    return (__FILE__);
}}

#endif
'''
ASKED = '''#include "{name}.h"

const char *{name}_told(void);
const char *{name}_told(void)
{{
    return ({name}_place());
}}
'''


def code_of(data):
    if data[:2] == b'MZ':
        at = struct.unpack_from('<I', data, 0x3C)[0]
        count, more = struct.unpack_from('<H', data, at + 6)[0], struct.unpack_from('<H', data, at + 20)[0]
        rows = [struct.unpack_from('<8sI24xI', data, at + 24 + more + 40 * one) for one in range(count)]
        return sum(size for _, size, flags in rows if flags & 0x20)
    start, width, count = struct.unpack_from('<Q', data, 0x28)[0], *struct.unpack_from('<HH', data, 0x3A)
    rows = [struct.unpack_from('<IIQQQQ', data, start + width * one) for one in range(count)]
    return sum(row[5] for row in rows if row[2] & 4)


def places_in(data, folders):
    forms = {form for folder in folders for form in (folder.as_posix(), str(folder))}
    lower, codes = data.lower(), ('utf-8', 'utf-16-le')
    return [form for form in sorted(forms) if any(form.lower().encode(code) in lower for code in codes)]


def with_library(project, name, files, include=()):
    texts = dict(files_of(project))
    source = next(path for path in files if path.endswith('.c'))
    library = {'name': name, 'kind': 'library', 'sources': [source], 'include': list(include)}
    return project.changed(more=(*files.items(), (ARTIFACTS, '%s\n%s' % (
        texts[ARTIFACTS], toml_text({'artifact': [library]})))))


def holds(draw, world):
    name, languages = draw.word(), ('c', 'csharp', draw.pick(('cxx', 'slang')))
    project = draw_project(draw.inner('project'), least=len(languages), languages=languages)
    texts = with_library(project, name, {'src/%s/%s.c' % (name, name): SMALL.format(name=name)})
    targets = [WINDOWS, draw.pick(LINUX)] + ['aarch64-windows-gnu'] * draw.happens()
    targets = [one for one in targets if one in world.aimed] or (targets[1:2] if world.aimed else targets)
    wrong = [text for target in targets for text in judged(world, world.folder(target, texts), project, name, target)]
    claim(not wrong, *wrong)
    if world.aimed in ('', UNTOLD):
        told_by_pack(draw, world, draw.pick(targets))
    return repr((targets, sorted(files_of(project)), name))


def judged(world, root, project, name, target):
    world.need_good(root, 'build', '--target', target)
    of = {name: 'c', **{program.name: program.language for program in project.programs}}
    folders = [root.resolve(), world.tools.home, Path(world.tools.store).resolve(), Path.home()]
    outputs = {path: data for path, data in world.outputs(root).items()
               if Path(path).suffix in ('', '.exe', '.dll', '.so', '.a', '.spv')}
    claim(len(outputs) > len(project.programs), '%s: only %s' % (FEWER, sorted(outputs)))
    found = {path: places_in(data, folders) for path, data in outputs.items()}
    wrong = ['an output of %s %s: %s: %s' % (of.get(Path(path).stem), PLACE, path, places)
             for path, places in found.items() if places]
    size = code_of(next(data for path, data in outputs.items() if Path(path).stem == name))
    if not 0 < size <= TARGETS[target]:
        wrong.append('%s%s: %s has %d bytes of code, and %d are enough' % (CODE, target, name, size, TARGETS[target]))
    return wrong


def told_by_pack(draw, world, target):
    asking = draw.word()
    folder, words = 'src/%s' % asking, {'name': asking, 'upper': asking.upper()}
    other = Project(draw.word(), ())
    files = {'%s/%s.h' % (folder, asking): ASKS.format(**words), '%s/%s.c' % (folder, asking): ASKED.format(**words)}
    second = world.folder('asking', with_library(other, asking, files, [folder]))
    said = world.run(second, 'pack', '--target', target)
    told = [path for path, data in world.outputs(second).items() if Path(path).stem == asking
            and Path(path).suffix in ('.dll', '.so') and places_in(data, [second.resolve()])]
    claim(not told or (said.status and asking in said.text), '%s: %s: %d %s' % (
        UNTOLD, told, said.status, said.text[-2000:]))
