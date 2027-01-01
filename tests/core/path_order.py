# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""path_order: each sort of paths in the tools gives 1 order on each machine.

The check runs on a copy of the tools, and it must find nothing. Then a drawn
file of the copy gets each line of WRONG and of RIGHT, in a drawn order. The
check must name the wrong ones only.

WRONG  A sort of paths with no key. The paths come from the call itself, from a
       name, or from a list or a comprehension that keeps them.
RIGHT  A sort with a key, or of a text of each path, or of things that are no
       paths.
"""
import re

from projects.claims import claim
from projects.put_files import put_text

STATED, FOUND = 'each sort of paths in the tools has a key', 'a sort of paths with no key is a fault'
LEFT = 'a sort that has 1 order is no fault'
CLAIMS = STATED, FOUND, LEFT
OWN = '../../tools/path_order.py'
FAULTS = {
    'the files of a project have no key': (
        'core/files.py', "'**'), case_sensitive=True), key=Path.as_posix)",
        "'**'), case_sensitive=True))", STATED),
    'a name never holds paths': (OWN, 'return given.pop(node.id, [])', 'return []', FOUND),
    'a comprehension gives no paths': (OWN, 'if isinstance(node, DRAWN):', 'if False:', FOUND),
    'the text of a path is a path': (
        OWN, 'if bare_names(one.target) & bare_names(node.elt)]', 'if True]', LEFT)}
WRONG = ("sorted({root}.glob('*'))", "sorted({root}.rglob('*.py'), reverse=True)", 'min({root}.iterdir())',
         "max(list({root}.glob('*')))", 'sorted({name})', "sorted([*{root}.glob('a'), *{root}.glob('b')])",
         "sorted({name} for {name} in {root}.glob('*') if {name}.is_file())",
         "sorted(({name}, 1) for {name} in {root}.iterdir())", 'sorted(set({root}.iterdir()) | {{{root}}})')
RIGHT = ("sorted({root}.glob('*'), key=Path.as_posix)", 'min({root}.iterdir(), key=str)',
         "sorted({name}.name for {name} in {root}.glob('*'))", "sorted(map(str, {root}.rglob('*')))", 'sorted({text})',
         "sorted(['b', 'a'])", 'max(1, 2)')


def named(tools):
    said = tools.end(tools.begin(tools.home, 'check', '--only', 'tools/path_order.py'))
    found = re.findall(r'(?m)^(\S+\.py):(\d+): this sort of paths', said.text)
    return said.text, [(path, int(at)) for path, at in found]


def holds(draw, world):
    tools = world.tools.copied(world.place / 'tools')
    if world.aimed in ('', STATED):
        text, found = named(tools)
        claim(not found and 'every check passes' in text, '%s: %s' % (STATED, text[-1500:]))
    words = {one: '%s_%d' % (draw.word(), at) for at, one in enumerate(('root', 'name', 'text'))}
    lines = [line.format(**words) for line in draw.order([*WRONG, *RIGHT])]
    wrong = {line.format(**words) for line in WRONG}
    head = 'def drawn({root}):\n    {name} = {root}.glob("*")\n    {text} = "b", "a"\n'.format(**words)
    folder = draw.pick(['src/code/core', 'src/code/building', 'tools'])
    put_text(tools.home / folder / 'drawn_order.py', head + ''.join('    print(%s)\n' % line for line in lines))
    text, found = named(tools)
    said = {lines[at - 1 - head.count('\n')] for path, at in found if path == folder + '/drawn_order.py'}
    claim(wrong <= said, '%s: not %s: %s' % (FOUND, sorted(wrong - said), text[-1500:]))
    claim(said <= wrong, '%s: %s: %s' % (LEFT, sorted(said - wrong), text[-1500:]))
    return repr((folder, lines))
