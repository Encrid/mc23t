# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""asked_types: a C++ library of others can ask an object of ours for its type,
and the program never reads memory that is no type.

The rule makes 2 libraries, and a program for each of them. 1 library asks each
object for its type, and the other one only calls it. With the flags of the
tools, both programs write their drawn numbers. If the flags take the type away,
the program with the asking library must not be made, and the other one is good.

ASKING    The function of the library that asks, and the one that does not.
TYPELESS  The flag that takes the types away.
"""
import subprocess

from projects.claims import claim
from projects.small_projects import Project
from projects.toml_text import toml_text

UNBUILT, WRONG = 'no program builds beside a library of others', 'a program beside a library of others is wrong'
SILENT = 'a library asks for a type that is not there'
CLAIMS = UNBUILT, WRONG, SILENT
FAULTS = {
    'an object has no type beside a library': (
        'building/cxx/library_forms.py', "return {'cxx_alone': [], ", "return {'cxx_alone': ['-fno-rtti'], ", UNBUILT),
    'a library that asks for a type is not found': (
        'building/cxx/library_forms.py', '        if asks:', '        if False:', SILENT)}
TYPELESS, LICENSE = '-fno-rtti', 'Each person can use this library.\n'
HEADER = '''struct {name}_base {{
    virtual ~{name}_base();
    virtual int get() const;
}};
struct {name}_other : {name}_base {{
    int get() const override;
}};
int {name}_seen(const {name}_base *object);
'''
LIBRARY = '''#include <{name}.hpp>

{name}_base::~{name}_base() = default;
int {name}_base::get() const {{ return 0; }}
int {name}_other::get() const {{ return 1; }}
int {name}_seen(const {name}_base *object) {{ return {asked}; }}
'''
ASKING = {True: 'dynamic_cast<const {name}_other *>(object) ? -1 : object->get()', False: 'object->get()'}
MAIN = '''#include <{name}.hpp>

#include <stdio.h>

struct mine_t final : {name}_base {{
    int get() const override {{ return ({number}); }}
}};

int main()
{{
    mine_t mine = {{}};

    return (printf("seen %d\\n", {name}_seen(&mine)) < 0);
}}
'''


def artifact_of(name, kind, folder, **more):
    return {'name': name, 'kind': kind, 'sources': ['src/%s/*.cpp' % name], 'include': [folder], **more}


def libraries_of(world, names):
    files, artifacts = {}, []
    for asks, name in names.items():
        folder = 'third_party/' + name
        files['%s/%s.hpp' % (folder, name)] = HEADER.format(name=name)
        files[folder + '/license'] = LICENSE
        files['src/%s/%s.cpp' % (name, name)] = LIBRARY.format(name=name, asked=ASKING[asks].format(name=name))
        artifacts.append(artifact_of(name, 'archive', folder))
    files['.toolchain/config/artifacts.toml'] = toml_text({'artifact': artifacts})
    root = world.folder('libraries', Project('libraries', (), tuple(files.items())))
    said = world.run(root, 'build')
    claim(not said.status, '%s: the libraries: %s' % (UNBUILT, said.text[-2000:]))
    return {name: next((root / 'build').glob('*/scratch/%s.a' % name)).read_bytes() for name in names.values()}


def program_of(libraries, name, numbers, flags):
    folder = 'third_party/' + name
    return Project(name, (), (
        ('%s/%s.hpp' % (folder, name), HEADER.format(name=name)), (folder + '/license', LICENSE),
        ('%s/%s.a' % (folder, name), libraries[name]),
        ('src/user_%s/main.cpp' % name, MAIN.format(name=name, number=numbers[name])),
        ('.toolchain/config/artifacts.toml', toml_text({'artifact': [artifact_of(
            'user_' + name, 'program', folder, link=['%s/%s.a' % (folder, name)], flags=flags)]}))))


def holds(draw, world):
    names = {True: draw.word(), False: draw.word()}
    numbers, libraries = {name: 2 + draw.below(1000) for name in names.values()}, libraries_of(world, names)
    for asks, name in names.items():
        for flags in ([], [TYPELESS]):
            root = world.folder('%s_%d' % (name, len(flags)), program_of(libraries, name, numbers, flags))
            said = world.run(root, 'build')
            if asks and flags:
                claim(said.status and 'asks an object for its type' in said.text, '%s: %s' % (
                    SILENT, said.text[-2000:]))
                continue
            claim(not said.status, '%s: %s with the flags %s: %s' % (UNBUILT, name, flags, said.text[-2000:]))
            path = next(path for path in (root / 'build').glob('*/user_*') if path.suffix in ('', '.exe'))
            done = subprocess.run([str(path)], capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
            claim((done.returncode, done.stdout.split()) == (0, [b'seen', b'%d' % numbers[name]]), (
                '%s: %s with the flags %s ended with %d: %r' % (WRONG, name, flags, done.returncode, done.stdout)))
    return repr((names, numbers))
