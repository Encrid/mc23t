# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""refused_words finds each feature that the guide of C++ refuses, if a word or a
sign shows it. cxx_constructs finds the others in the syntax tree.

WORDS       The rule, the form of the text, and what to write. The lines of
            each #define count too, or a macro could hide a word.
ATTRIBUTES  Each other attribute with no prefix is refused.
BYTES       reinterpret_cast reads the bytes of a value. An intrinsic can take
            a pointer to the vector of its processor.
PLACING     This header declares the form of `new` that takes no memory.
HEAD        A class of an adapter can hold it, since the library demands
            the head of the type and of its functions.
"""
import re

from syntax.c.c_source import closing

HEAD = 'head'
WORDS = (
    ('A2', r'\bauto\b|\bdecltype\b', 'write the type'),
    ('A2', r'\b(?:typeof|typeof_unqual|__typeof__|__typeof|__auto_type)\b', 'write the type'),
    ('G5', r'\busing\b', 'write the qualifier at each use, and typedef for a type'),
    ('G5', r'\bnamespace\s*\{', 'a namespace with no name: use static'),
    ('G5', r'\binline\s+namespace\b|\bnamespace\s+\w+\s*=', 'each namespace has 1 name'),
    ('G5', r'(?<!static )\binline\b(?!\s+namespace)', 'inline belongs only to a function static inline'),
    ('V2', r'(?<!enum )\bclass\b', 'write struct, and typename in a template', HEAD),
    ('V2', r'\b(?:public|private|protected|friend|mutable|explicit)\b', 'a structure holds fields only', HEAD),
    ('V2', r'\bvirtual\b|\boverride\b|\bfinal\b', 'use an interface, V4', HEAD),
    ('V2', r'=\s*(?:default|delete)\s*[;,]', 'write nothing'),
    ('A5', r'\boperator\b', 'call a function with a name'),
    ('A5', r'<=>', 'compare with < and =='),
    ('A6', r'\bconst_cast\b|\bdynamic_cast\b|\btypeid\b', 'write static_cast, or keep the kind in a field'),
    ('A7', r'\bdelete\b(?!\s*[;,])|(?<!= )\bdelete\b', 'give an allocator'),
    ('A7', r'\bnew\b(?!\s*\()', 'give an allocator'),
    ('A8', r'\b(?:throw|try|catch)\b', 'give the error as a value'),
    ('A8', r'\bnoexcept\b', 'write nothing, since no code throws', HEAD),
    ('A8', r'\bstatic_cast<\s*void\s*>', 'examine the result'),
    ('A7', r'\b(?:atexit|at_quick_exit)\b', 'before main returns, call the functions that release'),
    ('F2', r'(?:[(,=:{;?]|\breturn)\s*\[(?!\[)',
     'a lambda or a place of an array: write a static function, or each value'),
    ('F5', r'[\w>]\s?\.\.\.|\.\.\.(?!\s*\))|\bsizeof\s*\.\.\.', 'a pack: use the ... of C, or an array and its count'),
    ('V3', r'(?<!\breturn)(?<!\bcase)(?<=[\w>*])\s+&&?(?=\w)', 'a reference: use a pointer', HEAD),
    ('V3', r'(?<=[\w>])&&?(?=[\s),>])|(?<=[\w>])\s+&&?\s*(?=[),>])', 'a reference: use a pointer', HEAD),
    ('V4', r'::\s*\*|\.\*|->\*', 'a pointer to a member: use offsetof, or an interface'),
    ('L5', r'\b(?:if|switch)\s*(?:constexpr\s*)?\([^();{}]*(?:\([^()]*\)[^();{}]*)*;',
     'declare the variable at the start'),
    ('L5', r'\bfor\s*\([^();{}]*;[^();{}]*(?<!:):(?!:)[^();{}]*\)\s', 'declare the variable at the start'),
    ('C3', r'\bif\s*!?\s*consteval\b', 'write a consteval function and another one for run time'),
    ('C3', r'\bco_(?:await|yield|return)\b', 'keep the state in a structure'),
    ('A9', r'\brestrict\b|\b_Generic\b|\b_Decimal\d+\b',
     'write nothing'),
    ('A2', r'\bchar(?:8|16|32)_t\b|\b(?:u8|u|U)["\']', 'a text is UTF-8 in char'),
    ('H5', r'\bextern\s*"', 'only a shared header has it'),
    ('H1', r'(?m)^[ \t]*(?:export\b|(?:import|module)\b(?!\s*[=(\[.,)*-]))', 'a header does the same as a module'),
)
FOUND = [(row[0], re.compile(row[1]), row[2], HEAD in row[3:]) for row in WORDS]
ATTRIBUTES = ('nodiscard', 'maybe_unused', 'fallthrough', 'noreturn', 'likely', 'unlikely')
PLACING = re.compile(r'\s*#\s*include\s*[<"]new[>"]')
NEW = re.compile(r'\bnew\s*(\()')
BYTES = re.compile(r'\s*(?:const\s+)?(?:(?:unsigned\s+)?char|uint8_t|__m\d+\w*|\w+x\d+(?:x\d+)?_t)'
                   r'(?:\s+const)?\s*\*\s*\Z')


def check_attributes(src):
    for m in re.finditer(r'\[\[(.*?)\]\]', src.words, re.S):
        for name in re.sub(r'\([^()]*(?:\([^()]*\)[^()]*)*\)', '', m.group(1)).split(','):
            if '::' not in name and name.strip() and name.strip() not in ATTRIBUTES:
                src.say('A9', src.line_of(m.start()), 'the attribute %s is not in the list of the guide' % name.strip())


def check_bytes(src):
    for m in re.finditer(r'\breinterpret_cast\s*<([^<>]*)>', src.words):
        if not BYTES.match(m.group(1)):
            src.say('A6', src.line_of(m.start()), 'reinterpret_cast to %s: only a pointer to bytes, or memcpy'
                    % ' '.join(m.group(1).split()))


def check_words(src):
    for rule, form, what, of_head in FOUND:
        for m in form.finditer(src.words):
            if of_head and any(start <= m.end() <= end for start, end in src.demanded):
                continue
            line = src.line_of(m.start() + len(m.group()) - len(m.group().lstrip()))
            src.say(rule, line, '%s: %s' % (' '.join(m.group().split()), what))
    check_attributes(src)
    check_bytes(src)
    placed = [is_placed(src, m) for m in NEW.finditer(src.words)]
    for m, right in zip(NEW.finditer(src.words), placed):
        if not right:
            src.say('A7', src.line_of(m.start()), 'new: only for a class of an adapter, in memory of an allocator')
    for line, text in src.directives.items():
        if PLACING.match(text) and not any(placed):
            src.say('H1', line, 'the header <new> is only for a source that places a class of an adapter')


def is_placed(src, m):
    word = re.match(r'\s*(?:\w+\s*::\s*)*(\w+)', src.words[closing(src.words, m.start(1)) + 1:])
    return bool(word) and word.group(1) in src.bases
