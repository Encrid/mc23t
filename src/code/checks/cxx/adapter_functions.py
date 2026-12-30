# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""adapter_functions checks that the functions of a class of an adapter contain
no logic: src/guidelines/code.md, The adapter of a library.

CONSTANT     A number, a text, a word of the language, a name in capitals, or a
             name with its qualifier.
DECIDES      A decision, a calculation or a new value in an argument. The words
             in < > are the arguments of a template and no comparison.
CALLEE       What stands before the first argument of a call. A conversion of
             the result of a call is no calculation.
check_held  Each statement is a call. Or the function only returns a constant.
             A macro of the project is no call, since it can hide logic.
check_builder  A constructor gives start values: a constant or a parameter.
"""
import re

from core.text_splitting import split_top

TEXT = r'"[^"]*"|\'[^\']*\''
CONSTANT = re.compile(r'-?\s*(?:\d[\w.\']*|\.\d\w*)|true|false|nullptr|(?:%s|\s)+|[A-Z][A-Z0-9_]*(?:\(\s*(?:%s)\s*\))?'
                      r'|(?:\w+\s*::\s*)+\w+|\{\s*\}' % (TEXT, TEXT))
LISTED = re.compile(r'(?<=\w)\s*<[\w\s:*&,]*(?:<[\w\s:*&,]*>[\w\s:*&,]*)*>(?=\s*[({:])')
DECIDES = re.compile(r'[?{}!~<>+/%^|]|&&|=|(?:^|[(,])\s*\[|[\w)\]]\s*[-*&]\s*(?=[\w(*&\'"])')
CALLEE = re.compile(r'(?:\w+(?:\s*::\s*|\s*\.\s*))*\w+\s*\(')
CALL = re.compile(r'\b(\w+)\s*\(')
WORDS = {'if', 'for', 'while', 'switch', 'catch', 'defined'}
CAST = ('static_cast', 'reinterpret_cast', 'sizeof', 'alignof')
RETURNED = re.compile(r'return\b\s*(.*)', re.S)
GIVEN = re.compile(r'\w+(?:\s*\.\s*\w+)*\s*=(?!=)(.*)', re.S)


def pieces_at(src, start, stop, what):
    for piece in split_top(src.names[start:stop], what):
        if piece.strip():
            yield start + len(piece) - len(piece.lstrip()), piece.strip()
        start += len(piece) + 1


def unwrapped(text):
    while text.startswith('(') and text.endswith(')'):
        text = text[1:-1].strip()
    return text


def no_templates_in(text):
    return LISTED.sub('', re.sub(TEXT, '""', text).replace('->', '.'))


def is_call(text, facts):
    names = [name for name in CALL.findall(no_templates_in(text)) if name not in CAST]
    return bool(CALLEE.match(no_templates_in(text)) and text.endswith(')') and names) \
        and not DECIDES.search(no_templates_in(text)) and not facts.macros.intersection(names) \
        and not WORDS.intersection(names)


def check_held(src, name, open_at, end, facts):
    lines = list(pieces_at(src, open_at + 1, end, ';'))
    given = [RETURNED.match(one) for _, one in lines]
    if len(lines) == 1 and given[0] and CONSTANT.fullmatch(unwrapped(given[0].group(1))):
        return
    for (at, one), value in zip(lines, given):
        if not is_call(unwrapped(value.group(1)) if value else one, facts):
            src.say('V2', src.line_of(at), "a function of '%s' does more than calls: %s"
                    % (name, ' '.join(one.split())[:40]))
            return


def is_start(text, params):
    return bool(CONSTANT.fullmatch(text.strip())) or text.strip(' *&\n') in params


def starts(text, params):
    return all(is_start(one, params) for one in split_top(text, ',') if one.strip())


def check_builder(src, name, start, body, facts):
    opened, (open_at, end) = src.names.index('(', start), body
    closed = src.names.index(')', opened)
    colon = src.names.find(':', closed, open_at)
    names = {re.findall(r'\w+', one)[-1] for one in src.names[opened + 1:closed].split(',') if re.search(r'\w', one)}
    bad = [(at, one) for at, one in pieces_at(src, colon + 1 if colon >= 0 else open_at, open_at, ',')
           if not starts(one.partition('(')[2].rpartition(')')[0], names)]
    for at, one in pieces_at(src, open_at + 1, end, ';'):
        value, call = GIVEN.fullmatch(one), re.fullmatch(r'((?:\w+\s*::\s*)*\w+)\s*\((.*)\)', one, re.S)
        name_called = call and call.group(1).split('::')[-1].strip()
        called = call and name_called not in facts.functions and name_called not in facts.macros
        if not (is_start(value.group(1), names) if value else called and starts(call.group(2), names)):
            bad.append((at, one))
    if bad:
        src.say('V2', src.line_of(bad[0][0]), "the constructor of '%s' gives more than start values: %s"
                % (name, ' '.join(bad[0][1].split())[:40]))
