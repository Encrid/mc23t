# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""row_answers reads what a case gives to a shader, and writes what the shader
gives back. A table has 1 input on each line, as for each other language.

    settings.gain 3; values 1 2 3; sums 0*3

Refused     The case and the shader do not fit, or this machine cannot run the
            shader. It is never an answer of the shader, so the run ends with
            2 and proves no claim.
named_inputs      Each resource with its words. A name can come 1 time.
numbers     0*3 is 3 times the number 0.
number      A number that its form cannot hold is refused, and never cut.
shown       The shortest text that gives the same bits again.
answer_rows Writes the lines around the answer of a row, and flushes them. It
            gives the count of the rows.
"""
import struct
import sys

USAGE = 2
DIGITS = {'e': 5, 'f': 9}


class Refused(Exception):
    pass


def said(text):
    print(text, flush=True)


def named_inputs(text):
    found = {}
    for part in text.split(';'):
        name, *words = part.split() or ['']
        if name in found:
            raise Refused('the case gives %s 2 times' % name)
        if name:
            found[name] = words
    return found


def number(word, form):
    try:
        value = float(word) if form in 'efd' else int(word, 0)
        return struct.unpack('<' + form, struct.pack('<' + form, value))[0]
    except (ValueError, OverflowError, struct.error):
        raise Refused('%s is no number of the form that the shader reads' % word) from None


def numbers(words, form_at):
    found = []
    for word in words:
        value, _, count = word.partition('*')
        if count and not count.isdigit():
            raise Refused('%s is no number and no <number>*<count>' % word)
        found += [number(value, form_at(len(found)))] * (int(count) if count else 1)
    return found


def shown(value, form):
    if form not in DIGITS:
        return repr(value).removesuffix('.0')
    bits = struct.pack('<' + form, value)
    texts = ('%.*g' % (digits, value) for digits in range(1, DIGITS[form] + 1))
    text = next((text for text in texts if struct.pack('<' + form, float(text)) == bits), 'nan')
    return repr(float(text)).removesuffix('.0')


def answer_rows(answer):
    row = 0
    for row, line in enumerate(sys.stdin, 1):
        said('row %d:' % row)
        try:
            status = answer(line)
        except Refused as why:
            said('run_shader: %s' % why)
            status = USAGE
        said('status %d\nrow %d done' % (status, row))
    return row
