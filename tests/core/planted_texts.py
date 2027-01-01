# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""planted_texts: each planted fault of a rule finds its text, and its cases run
it 1 time. They also run each thing of its good form 1 time.

The check runs on a copy of the tools with 1 drawn rule. That rule has a drawn
number of faults, some of them for 1 system. Its case runs them in a drawn number
of parts, in a drawn order, and the check must find nothing. Then the case or the
text of the tools gets each change of WRONG. The rule also has OTHER_ROWS. They have
the form of a fault, and their first text is no path that a system can answer.

WRONG  A part is not there, is there 2 times, or is past the last one. A part has
       no fault, or runs on 1 system only. A part is of another rule, or runs 1
       fault by its name. No case runs the rule. The text of a fault is not in
       the tools, or is there 2 times.
BAD    The same for the parts of the good form, which has a case for each. The word
       is wrong too if the rule has no IN_PARTS.
"""
from projects.claims import claim
from projects.put_files import put_text

GOOD_PARTS = 'parts with each fault 1 time are no fault'
LACKS, TWICE = 'a fault that no part runs is a fault', 'a fault that 2 parts run is a fault'
EMPTY, LIMITED = 'a part with no fault is a fault', 'a part that runs only on 1 system is a fault'
OTHER, UNRUN = 'a false variant that runs no part of its rule is a fault', 'a rule with no case is a fault'
LOST = 'a planted fault that does not find its text 1 time is a fault'
ABSENT, AGAIN = 'a thing that no part of the good form runs is a fault', 'a thing that 2 parts run is a fault'
NOTHING, ALONE = 'a part of the good form with nothing is a fault', 'a part of the good form for 1 system is a fault'
WHOLE = 'a part of the good form of a rule with no IN_PARTS is a fault'
CLAIMS = GOOD_PARTS, LACKS, TWICE, EMPTY, LIMITED, OTHER, UNRUN, LOST, ABSENT, AGAIN, NOTHING, ALONE, WHOLE
OWN, DIVIDES = '../../tools/planted_texts.py', 'core/shares.py'
TIMES = "if times %s:\n            yield 'the parts %%s of its cases"
FINDS = "if times %s:\n            yield '%%s: a planted fault"
FAULTS = {
    'the last part takes nothing': (
        DIVIDES, 'if at <= count else []', 'if at < count or count == 1 else []', GOOD_PARTS),
    'each part starts with the first fault': (
        DIVIDES, 'list(things)[at - 1::count]', 'list(things)[::count]', GOOD_PARTS),
    'only a thing with 2 parts counts': (OWN, TIMES % '!= 1', TIMES % '> 1', ABSENT),
    'only a thing with no part counts': (OWN, TIMES % '!= 1', TIMES % '< 1', AGAIN),
    'a part with nothing is one of the good form': (OWN, 'if things and [] in taken:', 'if False:', NOTHING),
    'a part of the good form for 1 system is one of each': (OWN, 'things and (limited or ', 'things and (', ALONE),
    'a rule with no parts can have the word': (OWN, 'if not things and not whole:', 'if False:', WHOLE),
    'only a fault with 2 parts counts': (OWN, 'if times != 1 and parts:', 'if times > 1:', LACKS),
    'only a fault with no part counts': (OWN, 'if times != 1 and parts:', 'if not times and parts:', TWICE),
    'a part past the last one starts again': (
        DIVIDES, 'if at <= count else []', 'if at <= count else list(things)[:1]', EMPTY),
    'a part of 1 system is one of each': (OWN, 'None if limited else part_named', 'part_named', LIMITED),
    'the rule of a false variant is not read': (OWN, '!= [RUNNER, name]', '== []', OTHER),
    'a rule with no case is no fault': (OWN, "        yield 'no case runs this rule'\n", '        return\n', UNRUN),
    'a text that is there 2 times is found': (OWN, FINDS % '!= 1', FINDS % '< 1', LOST)}
WORDS = '["{python}", "tests/projects/rule.py", "%s", "{seeds}", "{build}", "{case}"%s]'
SYSTEMS = 'Linux', 'Windows'
OTHER_ROWS = [(text, 'a text', 'a text') for text in ('', 'a = 1\n' * 99, 'a' * 999, 'a b/' * 999, 'a/' * 9999 + 'a')]


def rule_text(names, things=()):
    rows = ["    '%s': ('core/drawn.py', '%s = 1', '%s = 2', CLAIMS[0]),\n" % (name, name, name) for name in names]
    both, rest = rows[:-2], rows[-2:]
    more = ''.join("    '%s': {\n    %s    },\n" % (system, row) for system, row in zip(SYSTEMS, rest))
    parted = 'IN_PARTS = %r\n' % (things,) if things else ''
    return parted + "CLAIMS = 'drawn',\nFAULTS = {\n%s}\nFAULTS_OF = {\n%s}\nROWS = %r\n" % (
        ''.join(both), more, OTHER_ROWS)


def case_text(name, parts, good=(([], ''),)):
    false = ['\n[[case.false]]\nname = "%d"\nrun = %s\nbreaks = "lacks"\n%s' % (
        at, WORDS % (rule, ''.join(', "%s"' % word for word in words)), more)
             for at, (rule, words, more) in enumerate(parts)]
    return '\n'.join('[[case]]\nname = "%s %d"\nrun = %s\nseeds = [1]\nclaims = { status = 0 }\n%s%s' % (
        name, at, WORDS % (name, ''.join(', "%s"' % word for word in words)), more, ''.join(false[at::len(good)]))
                     for at, (words, more) in enumerate(good))


def wrong_parts(draw, name, parts, count):
    at, rest = draw.below(count), list(parts)
    one = rest.pop(at)
    empty = ['%d/%d' % (count + 1 + draw.below(3), count), '0/%d' % count, draw.word()]
    return [
        (LACKS, rest, ['run a fault 0 times']), (TWICE, [*parts, one], ['run a fault 2 times']),
        (EMPTY, [*parts, *((name, ['faults', part], '') for part in empty)],
         ['the part %s, and that part has no fault' % part for part in empty]),
        (LIMITED, [*rest, (*one[:2], 'systems = ["%s"]\n' % draw.pick(['windows', 'linux']))], ['on each system']),
        (OTHER, [*rest, (name + '_too', one[1], '')], ['does not run its faults']),
        (OTHER, [*rest, (name, ['a fault'], '')], ['does not run its faults']),
        (UNRUN, None, ['no case runs this rule'])]


def wrong_good(draw, parts, count):
    at, rest = draw.below(count), list(parts)
    one = rest.pop(at)
    return [
        (ABSENT, rest, 'IN_PARTS 0 times'), (AGAIN, [*parts, one], 'IN_PARTS 2 times'),
        (AGAIN, [*parts, ([], '')], 'IN_PARTS 2 times'),
        (NOTHING, [*parts, (['part', '%d/%d' % (count + 1 + draw.below(3), count)], '')], 'that part has nothing'),
        (ALONE, [*rest, (one[0], 'systems = ["%s"]\n' % draw.pick(['windows', 'linux']))], 'on each system'),
        (ALONE, [*rest, ([draw.word(), one[0][1]], '')], 'on each system')]


def good_form(draw, checked, name, false):
    count = 2 + draw.below(len(false) - 1)
    things = tuple(draw.word() for _ in range(count + draw.below(2 * count)))
    parts = draw.order([(['part', '%d/%d' % (at + 1, count)], '') for at in range(count)])
    for given in ([([], '')], parts):
        said = checked(case_text(name, false, given), things)
        claim(said.status == 0 and 'every check passes' in said.text, '%s: %s: %s' % (
            GOOD_PARTS, given, said.text[-1500:]))
    for wrong, given, words, own in (*((*one, things) for one in wrong_good(draw, parts, count)),
                                     (WHOLE, parts, 'the rule has no IN_PARTS', ())):
        said = checked(case_text(name, false, given), own)
        claim(said.status == 1 and words in said.text, '%s: %s of %s: %d: %s' % (
            wrong, given, own, said.status, said.text[-1500:]))
    return repr((things, parts))


def holds(draw, world):
    tools = world.tools.copied(world.place / 'tools')
    name = 'core/drawn_%s' % draw.word()
    count = 2 + draw.below(3)
    names = ['%s_%d' % (draw.word(), at) for at in range(count + draw.below(2 * count) + 2)]
    parts = draw.order([(name, ['faults', '%d/%d' % (at + 1, count)], '') for at in range(count)])
    case, code = tools.home / 'tests' / 'cases' / (name + '.toml'), tools.home / 'src' / 'code' / 'core' / 'drawn.py'
    for path in (case, tools.home / 'tests' / (name + '.py')):
        path.parent.mkdir(parents=True, exist_ok=True)
    lines = ['%s = 1\n' % one for one in names]
    put_text(code, ''.join(lines))

    def checked(text, things=()):
        put_text(tools.home / 'tests' / (name + '.py'), rule_text(names, things))
        if text is None:
            case.unlink()
        else:
            put_text(case, text)
        return tools.end(tools.begin(tools.home, 'check', '--only', 'tools/planted_texts.py'))

    for given in ([(name, ['faults'], '')], parts):
        said = checked(case_text(name, given))
        claim(said.status == 0 and 'every check passes' in said.text, '%s: %s: %s' % (
            GOOD_PARTS, given, said.text[-1500:]))
    for wrong, given, words in wrong_parts(draw, name, parts, count):
        said = checked(given and case_text(name, given))
        claim(said.status == 1 and all(one in said.text for one in words), '%s: %s: %d: %s' % (
            wrong, given, said.status, said.text[-1500:]))
    lost = draw.pick(lines)
    for text in (''.join([*lines, lost]), ''.join(one for one in lines if one != lost)):
        put_text(code, text)
        said = checked(case_text(name, parts))
        claim(said.status == 1 and 'finds its text %d times' % text.count(lost) in said.text, '%s: %s: %s' % (
            LOST, lost, said.text[-1500:]))
    put_text(code, ''.join(lines))
    return repr((names, parts)) + good_form(draw, checked, name, parts)
