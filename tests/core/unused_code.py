# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""unused_code: the tools hold no code that nothing uses.

The rule writes 2 files into a copy of the tools. The first one has a drawn
name for each way of DEAD and of LIVE. The check must name the dead ones only.

DEAD  The function calls itself, only the header has its name, only a test
      uses it, or nothing does.
LIVE  A use in the same file, by an import, as an attribute, or in a text.
"""
from projects.claims import claim

FOUND, LEFT = 'a name that no code uses is a fault', 'a name with a use is no fault'
CLAIMS = FOUND, LEFT
OWN = '../../tools/unused_code.py'
FAULTS = {
    'a call of itself is a use': (OWN, 'near[name] == (name in own)', 'not near[name]', FOUND),
    'an attribute is no use': (OWN, '            far.add(node.attr)\n', '            continue\n', LEFT),
    'a text is no use': (OWN, "far.update(re.findall(r'\\w+', node.value))", 'far.add(None)', LEFT)}
DEAD, LIVE = ('itself', 'header', 'test', 'nothing'), ('same file', 'import', 'attribute', 'text')
FORMS = {'function': 'def {name}():\n    return {inner}\n', 'constant': '{name} = {inner}\n',
         'class': 'class {name}:\n    held = {inner}\n'}


def holds(draw, world):
    tools = world.tools.copied(world.place / 'tools')
    names = {way: '%s_%s_%d' % (draw.word(), draw.word(), at) for at, way in enumerate((*DEAD, *LIVE))}
    head = '"""%s is a drawn file.\n\n%s  A name.\n"""\n'
    text = '\n\n'.join(FORMS['function' if way == 'itself' else draw.pick(list(FORMS))].format(
        name=name, inner=name + '()' if way == 'itself' else '0') for way, name in draw.order(list(names.items())))
    folder = tools.home / 'src' / 'code' / 'core'
    (folder / 'first_drawn.py').write_text(
        head % ('first_drawn', names['header']) + text + '\n\nprint(%s)\n' % names['same file'], encoding='utf-8')
    (folder / 'second_drawn.py').write_text(
        head % ('second_drawn', 'none') + 'from core import first_drawn\nfrom core.first_drawn import %s\n\n'
        "print(first_drawn.%s, getattr(first_drawn, '%s'))\n" % tuple(names[way] for way in LIVE[1:]), encoding='utf-8')
    test = tools.home / 'tests' / 'core' / 'drawn.py'
    test.parent.mkdir(parents=True)
    test.write_text('from core.first_drawn import %s\n' % names['test'], encoding='utf-8')
    said = tools.end(tools.start(tools.home, 'check', '--only', 'tools/unused_code.py'))
    claim(said.status == 1 and 'faults: ' in said.text, '%s: %d: %s' % (FOUND, said.status, said.text[-900:]))
    for way, name in names.items():
        claim(('no code uses %s:' % name in said.text) == (way in DEAD), '%s: %s, %s: %s' % (
            FOUND if way in DEAD else LEFT, name, way, said.text[-900:]))
    return text
