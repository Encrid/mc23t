# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""line_layout checks the columns, the spaces and the base types of each line.

check_types   int has no stated width, so only main and the types of the
              system have it. signed char and unsigned char are bytes.
THREE_LEVELS  A `*` for 3 levels, in a declaration or in an expression.
"""
import re

from syntax.c.c_source import BASE, KEYWORDS, QUALIFIER

THREE_LEVELS = re.compile(r'[\w)]\s*(?:\*\s*(?:(?:const|restrict|volatile)\b\s*)*){3}')
LOOSE = re.compile(r'\b(?:short|long|int|(?:un)?signed(?!\s+char\b))\b')
MAIN = re.compile(r'\s*(?:\[\[[^\]]*\]\]\s*)?int\s+main\s*\(')


def check_lines(src):
    code_lines = src.code.split('\n')
    for n, line in enumerate(src.lines, 1):
        if len(line.expandtabs(8)) > src.limits['columns']:
            src.say('F3', n, 'the line is %d columns, and %d is the most'
                    % (len(line.expandtabs(8)), src.limits['columns']))
        if '\t' in line[:len(line) - len(line.lstrip())]:
            src.say('L2', n, 'a tabulation is used for indentation')
        if line != line.rstrip():
            src.say('L3', n, 'the line ends in white space')
        code = code_lines[n - 1]
        if not code.strip():
            continue
        if re.search(r',(?=[^\s])', code):
            src.say('L3', n, 'no space after a comma')
        if re.search(r'\b(?:if|while|for|switch)\(', code) or re.search(r'\breturn[^\s;\w]', code):
            src.say('L3', n, 'no space after a keyword')
        if re.search(r'\bsizeof\s', code):
            src.say('L3', n, 'sizeof is a unary operator: no space after it, sizeof(x)')
        call = re.search(r'\b([a-z_]\w*)\s+\((?!\s*\*)', code)
        if call and call.group(1) not in KEYWORDS and not re.match(r'(?:%s|%s)\Z' % (BASE, QUALIFIER), call.group(1)):
            src.say('L3', n, "a space between the name '%s' and its parenthesis" % call.group(1))
        if re.search(r'[!~]\s', code) or re.search(r'(?:\+\+|--)\s+[\w(*]',
                                                   code) or re.search(r'[\w)\]]\s+(?:\+\+|--)', code):
            src.say('L3', n, 'a space between a unary operator and what it is applied to')
        spaced = code.replace('->', '  ')
        for m in re.finditer(r'<<=|>>=|[=!<>+\-*/%&|^]=|&&|\|\||<<|>>|[<>?/%^]|(?<![=!<>+\-*/%&|^])=(?!=)', spaced):
            before, after = spaced[:m.start()], spaced[m.end():]
            if (before.strip() and not before.endswith(' ')) or (after.strip() and not after.startswith(' ')):
                src.say('L3', n, "no space on both sides of '%s'" % m.group(0))
                break
        if re.search(r'[\w\]][+\-*&|][\w(]|\)[+|][\w(]', re.sub(r'0[xX][0-9a-fA-F.]*[pP][+-]\d|\d[eE][+-]\d', 'x',
                                                                spaced)) and not re.search(r'\+\+|--', spaced):
            if not re.search(r'\(\s*\w[\w\s]*\*+\s*\)', spaced):
                src.say('L3', n, 'a binary operator with no space on both sides')
        check_types(src, n, code)


def check_types(src, n, code):
    if re.search(r'[A-Za-z0-9_]\*+\s+[A-Za-z_(]', code) and re.search(r'\b(?:%s)\*' % BASE, code):
        src.say('V3', n, 'the pointer symbol is attached to the type, and belongs on the name')
    if re.search(r'\b(?:%s)\s+\*+\s+[A-Za-z_]' % BASE, code):
        src.say('V3', n, 'the pointer symbol stands apart from the name it belongs to')
    if THREE_LEVELS.search(code):
        src.say('V4', n, 'more than 2 levels of pointers')
    loose = LOOSE.search(code)
    if loose and not MAIN.match(code):
        src.say('A2', n, "'%s' has no fixed width: use a type such as int32_t or size_t" % loose.group(0).strip())
