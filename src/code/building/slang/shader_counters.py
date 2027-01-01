# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""shader_counters reads what slangc says about the counters of the branches, and
keeps it inside of the SPIR-V. Thus the 2 can never come from different builds.

slangc writes the counters as a buffer of the shader, and a file that tells the
place of each one. Its makers can change that form, so this reads only what it
knows. A form, a key or a count that is new stops the build.

KEYS        The keys of each table. A new one can change what the others say.
FLAGS       What a compile gets to count. The optimizer never reads the file
            before the counters of case_counters are right, so it is off.
SIDES       The name of slangc for the way of a condition, and our own.
Counter     1 counter: its file, line and column, and the way that it counts.
manifest    The text of slangc in parts, since an instruction has a limit.
with_set    The same shader, with its counters in a different set.
counters_in None: the shader has no counters, so it is the file that ships.
Source: the page a3-01-shader-coverage of the user guide in
https://github.com/shader-slang/slang.
"""
import dataclasses
import json
import struct
import sys
from pathlib import Path

from building.slang.case_counters import with_moved_cases
from building.slang.shader_interface import DESCRIPTOR_SET, OPCODES, START, instructions, text_of

BUFFER = '__slang_coverage'
FLAGS = ('-trace-branch-coverage', '-trace-function-coverage', '-trace-coverage-counter-width', '32', '-O0', '-g0')
END = '.coverage-manifest.json'
FORM = {'format': 'slang-coverage', 'version': 2}
SPOT = {'kind', 'mode', 'counter', 'file', 'line', 'start_column'}
KEYS = {'file of the counters': {*FORM, 'counter_count', 'buffer', 'entries'},
        'buffer': {'name', 'element_type', 'element_stride', 'space', 'binding'},
        'branch': SPOT | {'branch_site', 'branch_arm', 'branch_arm_kind'},
        'function': SPOT | {'function', 'function_mangled'}}
SIDES = {'true': 'true', 'false': 'false', 'case': 'case', 'default': 'case', 'function': 'function'}
MEMBER_NAME, PROCESSED, MARK, PART = 6, 330, 'counters ', 200000


@dataclasses.dataclass(frozen=True)
class Counter:
    number: int
    file: str
    line: int
    column: int
    side: str
    name: str = ''


def unknown_form(why):
    sys.exit('shader_counters.py: slangc writes the counters in a form that this does not know: ' + why)


def keys_known(table, what):
    if set(table) != KEYS[what]:
        unknown_form('the keys of the %s: %s' % (what, ', '.join(sorted(set(table) ^ KEYS[what]))))


def counter_from(entry):
    kind = entry.get('kind')
    if kind not in ('branch', 'function') or entry.get('mode') != 'count':
        unknown_form('the counter %s' % entry)
    keys_known(entry, kind)
    side = entry['branch_arm_kind'] if kind == 'branch' else kind
    if side not in SIDES or not all(isinstance(entry[key], int) for key in ('counter', 'line', 'start_column')):
        unknown_form('the counter %s' % entry)
    return Counter(entry['counter'], entry['file'].replace('\\', '/'), entry['line'], entry['start_column'],
                   SIDES[side], entry.get('function', ''))


def need_counters(table):
    if {key: table.get(key) for key in FORM} != FORM:
        unknown_form('the format %s, version %s' % (table.get('format'), table.get('version')))
    keys_known(table, 'file of the counters')
    held = table['buffer']
    keys_known(held, 'buffer')
    if held.get('name') != BUFFER or held.get('element_stride') != 4:
        unknown_form('the buffer %s' % held)
    found = [counter_from(entry) for entry in table['entries']]
    if sorted(one.number for one in found) != list(range(table['counter_count'])):
        unknown_form('%d counters for %d places' % (table['counter_count'], len(found)))


def counters_of(text):
    table = json.loads(text)
    need_counters(table)
    return [counter_from(entry) for entry in table['entries']]


def written_code(head, bound, found):
    words = [*head[:3], bound, *head[4:]]
    for opcode, given in found:
        words += [(len(given) + 1) << 16 | opcode, *given]
    return struct.pack('<%dI' % len(words), *words)


def counted_code(code, manifest):
    table = json.loads(manifest)
    need_counters(table)
    head = struct.unpack('<%dI' % START, code[:4 * START])
    bound, found = with_moved_cases(head[3], list(instructions(code)))
    text = json.dumps(table, separators=(',', ':'))
    parts = [(MARK + text[at:at + PART]).encode('ascii') for at in range(0, len(text), PART)]
    last = max(at for at, (opcode, _) in enumerate(found) if opcode in (OPCODES['name'], MEMBER_NAME))
    notes = [(PROCESSED, struct.unpack('<%dI' % (len(part) // 4 + 1), part.ljust(len(part) // 4 * 4 + 4, b'\0')))
             for part in parts]
    return written_code(head, bound, found[:last + 1] + notes + found[last + 1:])


def with_set(code, number):
    head, found = struct.unpack('<%dI' % START, code[:4 * START]), list(instructions(code))
    mine = {words[0] for opcode, words in found if opcode == OPCODES['name'] and text_of(words[1:]) == BUFFER}
    return written_code(head, head[3], [(opcode, (*words[:2], number)) if opcode == OPCODES['decorate']
                                        and words[0] in mine and words[1] == DESCRIPTOR_SET else (opcode, words)
                                        for opcode, words in found])


def counters_in(code):
    found = [text_of(words) for opcode, words in instructions(code) if opcode == PROCESSED]
    text = ''.join(one.removeprefix(MARK) for one in found if one.startswith(MARK))
    return counters_of(text) if text else None


def own_file(file, tops):
    path = Path(file).resolve().as_posix()
    return next((path[len(top) + 1:] for top in tops if path.startswith(top + '/')), path)
