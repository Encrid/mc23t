# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""public_names: each name that others can use has its document, and the check
names each one that has none.

The rule makes public headers with each form of a name, and a page for each one.
Then it takes some names out of the pages. The check must name those, and no
other.

KINDS   A form of a declaration, and the names in it that others can use. A
        letter in braces stands for a drawn name.
CXX     Forms that only a header of C++ can have.
FORMS   The forms of each header, by its ending.
HIDDEN  Forms that give no public name.
left    The ways of a name that has no document: it is not in the page, it is
        there with no code span, or it is there only as a part of a longer name.
pages   A header with each name in its page, one with 1 name of each form that is
        missing, and one with no page.
"""
import re

from projects.claims import claim
from projects.small_projects import draw_project

FOUND, NONE = 'a public name with no document is found', 'a name with its document is no fault'
CLAIMS = FOUND, NONE, 'the check ends with 1 for a missing name'
FAULTS = {
    'a part of a longer name counts': (
        'checks/c/documented_names.py', "    while at >= 0 and WORDED.search(", "    while False and WORDED.search(",
        FOUND),
    'a name counts also outside of a code span': (
        'checks/c/documented_names.py', "re.findall(r'`([^`\\n]+)`',", "re.findall(r'(?m)^(.+)$',", FOUND),
    'the fields of a type have no names': (
        'checks/c/documented_names.py', 'found += [name or tag] + inside(body)', 'found += [name or tag]', FOUND),
    'only the headers of C have names': (
        'checks/c/documented_names.py', 'path.endswith(HEADERS)', "path.endswith('.h')", FOUND),
    'a comment gives names': (
        'checks/c/documented_names.py', 'without_inner(Source(path, text).plain)', 'without_inner(text)', NONE),
    'a size with an array hides the name before it': (
        'checks/c/documented_names.py', 'without_inner(Source(path, text).plain)', 'Source(path, text).plain', FOUND),
    'a name in its page is a fault': (
        'checks/c/documented_names.py', 'if not has_word(name, text)]', 'if True]', NONE)}
KINDS = (
    ('int32_t {a}(int32_t count);', 'a'),
    ('[[nodiscard]] const char *{a}(void);', 'a'),
    ('#define {a}(text) take(text)', 'a'),
    ('#define {a} {{ {b}, {c} = 4 }}', 'abc'),
    ('#define {a} {{ \\\n    int32_t {b}; \\\n    void (*{c})(void); \\\n}}', 'abc'),
    ('PART_TYPE({a})', 'a'),
    ('constexpr int32_t {a} = 4;', 'a'),
    ('constexpr int32_t {a}[2] = {{1, 2}};', 'a'),
    ('constexpr int32_t {a}[sizeof(int32_t[2])] = {{1, 2}};', 'a'),
    ('enum {{ {a}, {b} = 2 }};', 'ab'),
    ('typedef struct {b}_tag {{\n    int32_t {a};\n    int32_t {c}[sizeof(char[4])];\n'
     '    void (*{d})(int32_t);\n}} {b};', 'abcd'),
    ('struct {a} {{\n    int32_t {b};\n}};', 'ab'),
    ('typedef union {{\n    int32_t {a};\n    float {b};\n}} {c};', 'abc'),
    ('enum {a} : uint32_t {{ {b}, {c} = 2 }};', 'abc'),
    ('typedef enum {{ {a}, {b} }} {c};', 'abc'))
CXX = (
    ('enum class {a} : uint32_t {{\n    {b} = 0,\n    {c},\n}};', 'abc'),
    ('template <typename item_t>\nconcept {a} = requires (item_t one) {{\n    one.at;\n}};', 'a'),
    ('template <typename item_t>\n    requires sized<item_t>\nstruct {a} {{\n    item_t *{b};\n}};', 'ab'),
    ('template <typename item_t>\n    requires sized<item_t>\nvoid {a}(item_t *one);', 'a'),
    ('namespace {b} {{\n\n[[nodiscard]] bool {a}(int32_t one);\n\n}}', 'a'))
FORMS = {'h': KINDS, 'hpp': KINDS[:8] + CXX}
HIDDEN = ('/*\n{c} reads 1 {d} (at most 80 bytes)\n*/\n\n'
          '#ifndef {a}\n    #define {a}\n#endif\n\ntypedef int32_t (*{b})(int32_t);\n')
LINE = re.compile(r'include/(\w+)\.\w+: (\w+) is not in ')
LEFT = ('', 'The {name} is here.\n', '`{name}_more` is another one.\n')


def declared(draw, kinds):
    texts, names = [], []
    for form, letters in kinds:
        words = {letter: draw.word() for letter in 'abcd'}
        texts.append(form.format(**words))
        names.append([words[letter] for letter in letters])
    return HIDDEN.format(**{letter: draw.word() for letter in 'abcd'}) + '\n' + '\n\n'.join(texts) + '\n', names


def page(draw, names, missing):
    ways = draw.order(LEFT * len(missing))
    return '# The page\n\n' + ''.join('`%s` has a use.\n\n' % name for name in names if name not in missing) + ''.join(
        way.replace('{name}', name) + '\n' for name, way in zip(missing, ways) if way)


def holds(draw, world):
    texts, wanted = {}, set()
    for at, end in [(at, end) for end in FORMS for at in range(3)]:
        header = draw.word()
        text, names = declared(draw, draw.order(FORMS[end]))
        every = [name for group in names for name in group]
        missing = [[], [draw.pick(group) for group in names], every][at]
        texts['include/%s.%s' % (header, end)] = text
        texts['src/%s.%s' % (header, end)] = declared(draw, KINDS[:1])[0]
        if at < 2:
            texts['docs/%s.%s.md' % (header, end)] = page(draw, every, missing)
        wanted |= {(header, name) for name in missing}
    said = world.checked(world.folder('project', draw_project(draw).changed(more=tuple(texts.items()))),
                         'documented_names')
    found = {match.groups() for match in LINE.finditer(said.text)}
    claim(found >= wanted, '%s: not %s: %s' % (FOUND, sorted(wanted - found), said.text[-2000:]))
    claim(found <= wanted, '%s: %s: %s' % (NONE, sorted(found - wanted), said.text[-2000:]))
    claim(said.status == 1, 'the check ends with 1 for a missing name: %d' % said.status)
    return repr(sorted(wanted))
