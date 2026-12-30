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


def statements_of(src, open_at, end):
    return [one.strip() for one in split_top(src.names[open_at + 1:end], ';') if one.strip()]


def unwrapped(text):
    while text.startswith('(') and text.endswith(')'):
        text = text[1:-1].strip()
    return text


def no_templates_in(text):
    return LISTED.sub('', re.sub(TEXT, '""', text).replace('->', '.'))


def is_call(text, facts):
    names = [name for name in CALL.findall(no_templates_in(text)) if name not in CAST]
    return bool(CALLEE.match(no_templates_in(text)) and text.endswith(')') and names) \
        and not DECIDES.search(no_templates_in(text)) and not (facts.macros | WORDS).intersection(names)


def check_held(src, name, open_at, end, facts):
    lines = statements_of(src, open_at, end)
    given = [RETURNED.match(one) for one in lines]
    if len(lines) == 1 and given[0] and CONSTANT.fullmatch(unwrapped(given[0].group(1))):
        return
    for one, value in zip(lines, given):
        if not is_call(unwrapped(value.group(1)) if value else one, facts):
            src.say('V2', src.line_of(open_at), "a function of '%s' does more than calls: %s"
                    % (name, ' '.join(one.split())[:40]))
            return


def is_start(text, params):
    return bool(CONSTANT.fullmatch(text.strip())) or text.strip(' *&\n') in params


def starts(text, params):
    return all(is_start(one, params) for one in split_top(text, ',') if one.strip())


def check_builder(src, name, head, body, facts):
    opened = head.index('(')
    params, _, given = head[opened + 1:].partition(')')
    names = {re.findall(r'\w+', one)[-1] for one in params.split(',') if re.search(r'\w', one)}
    bad = [one for one in split_top(given.partition(':')[2], ',') if one.strip()
           and not starts(one.partition('(')[2].rpartition(')')[0], names)]
    for one in statements_of(src, *body):
        value, call = GIVEN.fullmatch(one), re.fullmatch(r'((?:\w+\s*::\s*)*\w+)\s*\((.*)\)', one, re.S)
        called = call and call.group(1).split('::')[-1].strip() not in facts.functions | facts.macros
        if not (is_start(value.group(1), names) if value else called and starts(call.group(2), names)):
            bad.append(one)
    if bad:
        src.say('V2', src.line_of(body[0]), "the constructor of '%s' gives more than start values: %s"
                % (name, ' '.join(bad[0].split())[:40]))
