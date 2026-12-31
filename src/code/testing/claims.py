# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""claims judges the output of a run against what the case claims.

unclaimed  A program that refuses its input can also make a claim false. So a
           refusal that no claim names is a fault, also of a false variant.
unproved   A command that did not start, or that did not know its input, makes
           each claim false. So it is no proof, though the claim fails.
crashed    A crash proves nothing about a claim, so it never counts as the
           answer that a false variant must give.
answered   Gives each row its own verdict. The first row with no answer is the
           one that ended the program.
TESTS      What each claim asks. untrue gives the name of each one that is
           false.
broken_as_stated
           A false variant that breaks only another claim shows that one, and
           says nothing about its own. The run prints the others too.
FAULT      The fault of a seed: its line, and those after it.
varied     A rule shows for each seed what its generator made. If all are
           the same, the generator ignores its seed.
inputs_differ
           Each copy of a rule has a share of the seeds. So only all copies
           together show if 2 inputs differ.
said_by_all
           For the same reason, the output of each failed copy names seeds that
           no other one names. The status is that of the first one.
"""
import re
from pathlib import Path

from core.tool_commands import status
from core.variables import expand, located
from testing.case_files import claims_named, each_claim
from testing.case_seeds import SHARES
from testing.cases import flipped_of
from testing.near_numbers import near_lines

ANSWER = re.compile(r'row (\d+):')
DONE = re.compile(r'row (\d+) done')
DIGEST = re.compile(r'(?!0+\Z|e3b0c442|d41d8cd9|cbf29ce484222325|811c9dc5)[0-9a-f]{8,}')
SELF = -1
KILLED = (128 + 1, 128 + 2, 128 + 9, 128 + 15)
SHELL_CRASHES = tuple(128 + signal for signal in (4, 5, 6, 7, 8, 10, 11, 31))
FATAL_EXIT = 0x40000015
PANIC_EXIT = 3
PANIC = re.compile(r'thread \d+ panic: ')
UNSTARTED_ENDS = (126, 127, 0xC000007B, 0xC0000135, 0xC0000139)
UNSTARTED = re.compile(r"error while loading shared libraries:|can't open file .+: \[Errno ")
USAGE = 2
NONE = 'has no result'
UNMADE = ': not claimed: '
UNENDED = 'did not end in '


def ordered(wanted, lines):
    rest = iter(lines)
    return all(any(line == one.strip() for one in rest) for line in wanted)


def holding(path, text):
    return path.is_file() and text in path.read_text(encoding='utf-8')


def same(path, said):
    return path.is_file() and path.read_text(encoding='utf-8') == said


TESTS = {
    'status': lambda value, code, said, values: code == value,
    'status_not': lambda value, code, said, values: code != value,
    'line': lambda line, code, said, values: expand(line, values) in said.split('\n'),
    'near': lambda claim, code, said, values: near_lines(claim, said.split('\n'), values),
    'has': lambda text, code, said, values: expand(text, values) in said,
    'refused': lambda text, code, said, values: expand(text, values) in said,
    'lacks': lambda text, code, said, values: expand(text, values) not in said,
    'matches': lambda text, code, said, values: re.search(expand(text, values), said, re.S),
    'matches_not': lambda text, code, said, values: not re.search(expand(text, values), said, re.S),
    'order': lambda lines, code, said, values: ordered([expand(line, values) for line in lines], said.split('\n')),
    'output': lambda path, code, said, values: same(located(path, values), said),
    'files': lambda pair, code, said, values: holding(located(pair[0], values), expand(pair[1], values))}


def untrue(claims, code, said, values):
    return ['%s %s' % (key, name) for key, name, item in each_claim(claims)
            if key in TESTS and not TESTS[key](item, code, said, values)]


def holds(claims, code, said, values):
    return not untrue(claims, code, said, values)


def untrue_row(claims, code, answer, values):
    rest = {key: claim for key, claim in claims.items() if key != 'output'}
    whole = {'output': claims['output']} if 'output' in claims else {}
    return untrue(rest, code, answer, values) + untrue(whole, code, answer + '\n', values)


REFUSED = (r'^Traceback \(most recent call last\):|ERROR: AddressSanitizer|ERROR: LeakSanitizer|runtime error:'
           r'|Assertion failed:|Assertion .+ failed\.|c23 stopped this program')


def refusal_of(config):
    found = config['test'].get('refusal', '')
    return re.compile('%s|(?:%s)' % (REFUSED, found) if found else REFUSED)


def named_of(claims, values):
    return [expand(text, values).strip() for claim in claims for text in claim.get('refused', [])]


def named_by(text, line, found):
    at = line.find(text) if text and found else -1
    return 0 <= at <= found.end()


def unclaimed(config, said, texts):
    pattern = refusal_of(config)
    found = [(line, pattern.search(line)) for line in said.split('\n')]
    return list(dict.fromkeys(line.strip() for line, match in found
                              if match and not any(named_by(text, line, match) for text in texts)))


def abnormal(code):
    return code is not None and (code < 0 or code > 255)


def killed_by(code):
    return code in KILLED or 128 - code in KILLED


def crashed(code, said):
    return code < 0 or code in SHELL_CRASHES or code == FATAL_EXIT or 0x80000000 <= code < 0xF0000000 \
        or code == PANIC_EXIT and bool(PANIC.search(said))


def unstarted(code, said):
    return code in UNSTARTED_ENDS or code != 0 and bool(UNSTARTED.search(said))


def absent(ends):
    found = [status(code) for code, said in ends if unstarted(code, said)]
    return 'proves no claim: a command did not start, and ended with %s' % ', '.join(found) if found else None


def unproved(ends, claims, crashes):
    code = ends[0][0]
    if code == USAGE and claims.get('status') != USAGE:
        return UNKNOWN
    if code and not crashes and not any(said.strip() for _, said in ends):
        return 'proves no claim: the command ended with %s and wrote nothing' % status(code)
    return None


def crash_of(run):
    ends, claims, mine = run
    for at, (name, claim, (code, said)) in enumerate(zip(mine[RAN], claims, ends)):
        if at == 0 and mine[CRASHES]:
            if not crashed(code, said):
                return 'states a crash, and the program %s ended with %s' % (name, status(code))
        elif crashed_unstated(claim, code, said):
            return 'crashed: the program %s ended with %s' % (name, status(code))
    return None


def crashed_unstated(claim, code, said):
    return crashed(code, said) and claim.get('status') != code


def end_claimed(claims, code):
    asked = {key: claims[key] for key in ('status', 'status_not') if key in claims}
    return bool(asked) and holds(asked, code, '', {})


def no_result(claims, code, reached, rows, order):
    if not (abnormal(code) or code in KILLED) or end_claimed(claims, code):
        return None
    last = 'at row %d of %d, %s' % (reached, len(rows), rows[order[reached - 1]]['name']) if reached else 'before row 1'
    return '%s: the command ended with %s %s' % (NONE, status(code), last)


def answers_of(said, code):
    tail, blocks, numbers, done = [], [], [], []
    for line in said.split('\n'):
        started, closed = ANSWER.fullmatch(line.strip()), DONE.fullmatch(line.strip())
        if started:
            numbers.append(int(started.group(1)))
            blocks.append([])
            done.append(False)
        elif closed and done and not done[-1] and int(closed.group(1)) == numbers[-1]:
            done[-1] = True
        else:
            (blocks[-1] if done and not done[-1] else tail).append(line)
    count = done.index(False) if False in done else len(done)
    count -= 1 if count and count == len(done) and abnormal(code) else 0
    tail += [line for lines in blocks[count:] for line in lines]
    return '\n'.join(tail), ['\n'.join(lines).rstrip('\n') for lines in blocks[:count]], numbers


def meant_of(use, broken, order, values):
    if order is None:
        return [expand(text, values).strip() for text in use.get('refused', [])] if broken else []
    return {at: [expand(text, values).strip() for text in use['rows'][at].get('refused', [])]
            for at in order if flipped_of(broken, at)}


def run_refusal(config, run):
    ends, _, mine = run
    if mine[WROTE]:
        return 'wrote into the build output %s' % ', '.join(mine[WROTE])
    if any(code is None for code, _ in ends):
        return UNENDED + '%d seconds' % config['test']['timeout']
    if mine[ALIVE]:
        return 'leaves programs that still run: %s' % ', '.join(mine[ALIVE])
    return mine[UNMET]


def broken_as_stated(breaks, claims, false, said):
    named = claims_named(breaks, claims)
    if named and named[0] in false or not named and any(breaks in line for line in FAULT.findall(said)):
        more = [name for name in false if name not in named]
        return True, MUST + (', and breaks also: %s' % ', '.join(more) if more else '')
    return False, 'breaks %s, and not what it states: %s' % (', '.join(false), breaks)


def digests_of(said, seeds=None):
    count = len(Path(seeds).read_text(encoding='utf-8').split()) if seeds else None
    lines = [line.split()[1:] for line in said.split('\n') if line.startswith('inputs: ')]
    return lines if all(count in (None, len(line)) and all(map(DIGEST.fullmatch, line)) for line in lines) else []


def digests_differ(lines):
    return bool(lines) and all(len(set(line)) > 1 for line in lines)


def inputs_differ(run, claim):
    of_copies = run[2].get(SHARES, {}).get(id(claim))
    return of_copies is None or digests_differ([sum(lines, []) for lines in zip(*of_copies)])


def varied(held, claims, said, mine):
    if held and any(claim.get('inputs') for claim in claims):
        lines = digests_of(said, mine.get('seeds'))
        if SHARES in mine:
            mine[SHARES].setdefault(id(claims[-1]), []).append(lines)
        if not lines or SHARES not in mine and not digests_differ(lines):
            return False, UNVARIED
    return held, 'as written' if held else 'differs'


def judged(config, group, broken, run):
    ends, claims, mine = run
    why = run_refusal(config, run)
    if why:
        return False, why, ends
    code = ends[0][0]
    if killed_by(code) and not end_claimed(claims[0], code):
        return False, '%s: the command ended with %s' % (NONE, status(code)), ends
    why = broken and absent(ends) or crash_of(run)
    if why:
        return False, why, ends
    false = [name for claim, (code, said) in zip(claims, ends) for name in untrue(claim, code, said, mine)]
    false += mine[TRAPS]
    held = not false
    refused = unclaimed(config, '\n'.join(said for _, said in ends), named_of(claims, mine) + mine[MEANT])
    if refused and not (broken and held):
        return False, (ONLY if broken else UNNAMED) % refused[0], ends
    why = broken and not held and unproved(ends, claims[0], mine[CRASHES])
    if why:
        return False, why, ends
    if not broken and mine[TRAPS]:
        return False, TRAPPED % ', '.join(mine[TRAPS]), ends
    if not broken:
        return varied(held, claims[:1], ends[0][1], mine) + (ends,)
    if held:
        return False, 'still as written', ends
    every = [one for claim in claims for one in each_claim(claim)] + [('trap', name[5:], None) for name in mine[TRAPS]]
    return broken_as_stated(mine[BREAKS], every, false, '\n'.join(said for _, said in ends)) + (ends,)


def unended(claims):
    return {key: claim for key, claim in claims.items() if key not in ('status', 'status_not')}


def answered(config, group, broken, run, rows, order):
    ends, claims, mine = run
    code, said = ends[0]
    head, blocks, numbers = answers_of(said, code)
    why = stop = run_refusal(config, run)
    if not why and len(numbers) > len(rows):
        why = 'is one of %d rows, and the command gave %d answers' % (len(rows), len(numbers))
    if not why and numbers != list(range(1, len(numbers) + 1)):
        why = 'is in a run whose answers are not row 1: to row %d: in order' % len(numbers)
    why = why or no_result(claims[0], code, len(numbers), rows, order)
    crash = None if why else crash_of(run)
    early = crash if crash and len(blocks) < len(rows) and crashed_unstated(claims[0], code, said) else None
    why = why or (None if early else crash)
    of_run = [unended(claims[0]) if early else claims[0]] + claims[1:]
    if not why and not all(holds(claim, end, text, mine) for claim, (end, text) in zip(of_run, ends)):
        why = 'is in a run that differs'
    if not why and mine[TRAPS]:
        why = TRAPPED % ', '.join(mine[TRAPS])
    outer = named_of(claims, mine)
    tail = unclaimed(config, '\n'.join([head] + [text for _, text in ends[1:]]), outer)
    own = {at: unclaimed(config, blocks[place], outer + named_of([rows[at]['claims']], mine) + mine[MEANT].get(at, []))
           for place, at in enumerate(order[:len(blocks)])}
    refused = tail + [line for lines in own.values() for line in lines]
    if not why and refused and not broken:
        why = 'is in a run that refused, and no claim names it: %s' % refused[0]
    pattern = refusal_of(config)
    tail = [(line, frozenset(at for at, texts in mine[MEANT].items()
                             if any(named_by(text, line, pattern.search(line)) for text in texts)))
            for line in tail] if broken is not False else tail
    if why:
        return [(False, why)] * len(rows), [] if stop else tail
    found = [(False, 'has no answer')] * len(rows)
    for place, at in enumerate(order[:len(blocks) + 1]):
        if place == len(blocks):
            found[at] = (False, 'has no answer: ' + (early or 'the command ended at this row'))
            continue
        found[at] = row_verdict(rows[at], flipped_of(broken, at), own[at], (code, blocks[place]), run)
    return found, tail


def row_verdict(row, false, refused, end, run):
    (code, answer), (_, claims, mine) = end, run
    untold, usage = untrue_row(row['claims'], code, answer, mine), 'status %d' % USAGE
    held = not untold
    if false and not held and usage in answer.split('\n') and usage not in str(row['claims']):
        return False, UNKNOWN
    if refused and not (false and held):
        return False, (ONLY if false else UNNAMED) % refused[0]
    if not false:
        return varied(held, [claims[0], row['claims']], answer, mine)
    if held:
        return False, 'still as written'
    return broken_as_stated(row['false']['breaks'], each_claim(row['claims']), untold, answer)


def owned(found, tail, owner, flipped):
    line, namers = tail
    if owner in namers:
        return found
    if owner == SELF:
        return [(False, UNNAMED % line) if ok else (ok, how) for ok, how in found]
    blamed = flipped - namers if owner is None else {owner} - namers
    return [(False, ONLY % line) if at in blamed and one[0] and one[1].startswith(MUST) else one
            for at, one in enumerate(found)]


def said_by_all(runs):
    first, *others = runs
    return [(code, '\nanother copy printed:\n'.join(dict.fromkeys([said, *(ends[at][1] for ends in others if at < len(
        ends))]))) for at, (code, said) in enumerate(first)]


def table_verdicts(founds, count):
    rows = []
    for verdicts in zip(*founds):
        bad = [one for one in verdicts if not one[0]]
        bad = [one for one in bad if not one[1].startswith(NONE)] or bad
        several = bad and count > 1
        rows.append((False, '%s in %d of %d copies' % (bad[0][1], len(bad),
                                                       count)) if several else (bad or verdicts)[0])
    return rows


MUST = 'fails, as it must'
UNVARIED = 'differs: its line inputs: must give a digest of the inputs of each seed, and 2 must differ'
BREAKS = 'the claim that the false variant breaks'
FAULT = re.compile(r'^seed \d+: .*(?:\n(?!seed \d+|inputs: ).*)*', re.M)
LOST = ('differs', 'has no answer', 'refused, and no claim names it')
WROTE = 'the outputs that a case wrote'
ALIVE = 'the programs that a case left behind'
UNMET = 'a place of the case that the run did not meet'
TRAPS = 'the traps that a call came to'
TRAPPED = 'differs: a call came to the %s'
MEANT = 'the refusals that the false inputs of a run cause'
RAN = 'the programs of a run'
CRASHES = 'if the false variant of a run states a crash'
ONLY = 'fails only by a refusal, not by its claim: %s'
UNKNOWN = 'proves no claim: the command ended with status 2, so it did not know its input'
UNNAMED = 'refused, and no claim names it: %s'
