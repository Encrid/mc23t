# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""failing_calls makes the call of a system function fail at the place that a case
states, so a test reaches the code after a failure.

layer         Writes the copy of 1 source. The files of 1 program share 1 count
              of the calls.
STATE         A program can change its plan while it runs, for a sweep over all
              calls.
WRAP          A failed call never reaches the system, so it takes nothing.
loader_wrap   A call can come from GetProcAddress or dlsym. The program then
              gets a function that can fail too.
"""
import re
from pathlib import Path

from building.syntax_tree_steps import each
from core.file_classes import languages_in
from core.report import die
from core.settings import tables
from instrumenting import code_rewriter, csharp_rewriter
from instrumenting.csharp_rewriter import is_csharp

BUILT = {'malloc': 'nullptr', 'calloc': 'nullptr', 'realloc': 'nullptr', 'aligned_alloc': 'nullptr',
         'strdup': 'nullptr', 'strndup': 'nullptr', 'GetProcAddress': 'nullptr', 'dlsym': 'nullptr'}
PREFIX = 'c23b_f_'
STAND = 'c23b_ft_'
POINT = 'c23b_fp_'
LOADERS = ('GetProcAddress', 'dlsym')
STATE = r'''#pragma clang diagnostic ignored "-Wcast-function-type-mismatch"
#include <stddef.h>
#ifdef __wasm__
extern char c23b_plan[];
static const char *c23b_ffind(const char *all, const char *key)
{
    for (; *all; all++) {
        size_t n = 0;

        while (key[n] && all[n] == key[n])
            n++;
        if (!key[n])
            return (all);
    }
    return (nullptr);
}
static bool c23b_fhas(const char *key)
{
    return (c23b_ffind(c23b_plan, key) != nullptr);
}
static void c23b_fstop(const char *said)
{
    (void)said;
    __builtin_trap();
}
static long long c23b_fget(const char *key)
{
    const char *at = c23b_ffind(c23b_plan, key);
    long long n = 0;

    while (at && *key) {
        at++;
        key++;
    }
    while (at && *at >= '0' && *at <= '9')
        n = 10 * n + (*at++ - '0');
    return (n);
}
static int c23b_fmine(const char *parts)
{
    const char *part = c23b_plan;

    while (*part)
        part++;
    return (!part[1] || c23b_ffind(parts, part + 1) != nullptr);
}
static long long c23b_ft = -1;
static void c23b_ftold(void)
{
    const char *at = c23b_ffind(c23b_plan, " told=0");

    if (at)
        c23b_plan[at - c23b_plan + 6] = '1';
}
#else
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static bool c23b_fhas(const char *key)
{
    const char *all = getenv("C23_FAIL");

    return (all && strstr(all, key) != nullptr);
}
static void c23b_fstop(const char *said)
{
    fputs(said, stderr);
    abort();
}
static long long c23b_fget(const char *key)
{
    const char *all = getenv("C23_FAIL");
    const char *at = all ? strstr(all, key) : nullptr;

    return (at ? atoll(at + strlen(key)) : 0);
}
static int c23b_fmine(const char *parts)
{
    const char *at = getenv("C23_FAIL_PART");
    char want[130];
    size_t len = 0;

    if (!at)
        return (1);
    for (at += strspn(at, " "); *at; at += len + strspn(at + len, " ")) {
        len = strcspn(at, " ");
        if (len + 3 > sizeof(want))
            continue;
        want[0] = ' ';
        memcpy(want + 1, at, len);
        want[len + 1] = ' ';
        want[len + 2] = '\0';
        if (strstr(parts, want))
            return (1);
    }
    return (0);
}
static long long c23b_ft;
static void c23b_ftold(void)
{
    char *all = getenv("C23_FAIL");
    char *at = all ? strstr(all, " told=0") : nullptr;

    if (at)
        at[6] = '1';
}
#endif
[[gnu::weak, gnu::visibility("hidden")]] _Atomic long long c23b_fh;
static long long c23b_fn;
#if defined(__wasm__)
static void c23b_fwait(long long *calls, long long at)
{
    (void)calls;
    (void)at;
}
#else
#if defined(_WIN32)
[[gnu::dllimport]] int __stdcall SwitchToThread(void);
#else
#include <sched.h>
#endif
static void c23b_fwait(long long *calls, long long at)
{
    if (!at || ++*calls != at)
        return;
    while (c23b_fh < c23b_fn) {
#if defined(_WIN32)
        SwitchToThread();
#else
        sched_yield();
#endif
    }
}
#endif
static void c23b_fread(void);
static void c23b_fturn(_Atomic long long *count, long long *counted)
{
    long long now = c23b_fget(" turn=");

    if (now != c23b_ft) {
        c23b_ft = now;
        c23b_fread();
    }
    if (now != *counted) {
        *counted = now;
        *count = 0;
    }
}
'''
COUNT = ('[[gnu::weak, gnu::visibility("hidden")]] _Atomic long long c23b_fc_%(n)s;\n'
         '[[gnu::weak, gnu::visibility("hidden")]] long long c23b_fg_%(n)s;\nstatic long long c23b_fs_%(n)s[%(k)d];\n'
         'static long long c23b_fa_%(n)s;\nstatic long long c23b_fk_%(n)s;\nstatic long long c23b_fu_%(n)s;\n')
READ = ('    c23b_fa_%(n)s = c23b_fget(" hold@%(p)s@%(n)s=");\n'
        '    c23b_fu_%(n)s = c23b_fget(" until@%(n)s=");\n')
SIDE = '    c23b_fs_%(n)s[%(i)d] = c23b_fget(" %(w)s=");\n'
WRONG = ('    if (c23b_fhas(" %(n)s%(o)s")%(s)s)\n        c23b_fstop("the plan of the refused calls names %(n)s, '
         'and its results are:%(r)s\\n");\n')
GIVEN = '    if (c23b_fq == c23b_fs_%(n)s[%(i)d]) {\n        c23b_ftold();\n        return (%(v)s);\n    }\n'
MINE = ('#ifndef __wasm__\n[[gnu::constructor]]\n#endif\nstatic void c23b_fread(void)\n{\n    if (!c23b_fmine("%s"))\n'
        '        return;\n    c23b_fn = c23b_fget(" @times=");\n')
WRAP = ('    long long c23b_fq;\n\n    c23b_fturn(&c23b_fc_%(n)s, &c23b_fg_%(n)s);\n'
        '    c23b_fwait(&c23b_fk_%(n)s, c23b_fa_%(n)s);\n'
        '    c23b_fq = ++c23b_fc_%(n)s;\n%(g)s'
        '    if (c23b_fu_%(n)s) {\n        auto c23b_fr = %(c)s;\n\n'
        '        c23b_fh++;\n        return (c23b_fr);\n    }\n'
        '    return (%(c)s);\n}\n')
EMPTY = ('    c23b_fturn(&c23b_fc_%(n)s, &c23b_fg_%(n)s);\n    c23b_fwait(&c23b_fk_%(n)s, c23b_fa_%(n)s);\n'
         '    %(c)s;\n    if (c23b_fu_%(n)s)\n        c23b_fh++;\n}\n')


def failing_calls(config, values):
    calls = dict(BUILT if 'c' in languages_in(Path(values['root'])) else {})
    calls.update(csharp_rewriter.BUILT if is_csharp(values) else {})
    for table in tables(config, values, 'fail'):
        for name, value in table.get('calls', {}).items():
            if name in calls:
                die('[fail.calls] lists %s two times' % name)
            calls[name] = value
    return calls


def named_results(name, value):
    if not isinstance(value, dict):
        return [(name, value)]
    if not value or not all(re.fullmatch(r'[a-z]\w*', label) and isinstance(text, str) and text
                            for label, text in value.items()):
        die('[fail.calls] %s: each result has a name in lower case and a text of C' % name)
    return [('%s:%s' % (name, label), text) for label, text in value.items()]


def results_of_calls(calls):
    return {name: named_results(name, value) for name, value in calls.items()}


def given_of(name, value):
    return ''.join(GIVEN % {'n': name, 'i': at, 'v': text} for at, (_, text) in enumerate(named_results(name, value)))


def read_of(name, value, path):
    sides = named_results(name, value)
    out = ''.join(SIDE % {'n': name, 'i': at, 'w': word} for at, (word, _) in enumerate(sides))
    known = ''.join(' && !c23b_fs_%s[%d]' % (name, at) for at in range(len(sides)))
    names = ''.join(' ' + word for word, _ in sides)
    if isinstance(value, dict):
        out += WRONG % {'n': name, 'o': '=', 's': '', 'r': names}
    out += WRONG % {'n': name, 'o': ':', 's': known if isinstance(value, dict) else '', 'r': names}
    return out + READ % {'n': name, 'p': path}


def loaded_calls(calls, used, source, declared):
    return [name for name in calls if name not in used and name not in LOADERS
            and name in declared and ('"%s"' % name) in source]


def loader_wrap(name, call, result, loaded, declared):
    out = ['    void *c23b_fp;',
           '    c23b_fturn(&c23b_fc_%s, &c23b_fg_%s);' % (name, name),
           '    c23b_fwait(&c23b_fk_%s, c23b_fa_%s);' % (name, name),
           '    if (++c23b_fc_%s == c23b_fs_%s[0]) {' % (name, name),
           '        c23b_ftold();',
           '        return (nullptr);',
           '    }',
           '    c23b_fp = (void *)(%s);' % call,
           '    if (c23b_fu_%s)' % name,
           '        c23b_fh++;']
    for item in loaded:
        out += ['    if (a1 && !strcmp((const char *)a1, "%s")) {' % item,
                '        %s%s = (typeof(*%s) *)c23b_fp;' % (POINT, item, item),
                '        if (c23b_fp)',
                '            return ((%s)%s%s);' % (result, STAND, item),
                '    }']
    out += ['    return ((%s)c23b_fp);' % result, '}']
    return '\n'.join(out) + '\n'


def layer(text, used, declared, calls, parts, path):
    if not used:
        return [], ''
    if ' ' in path:
        die('%s holds a space, and the layer names each file in a key of C23_FAIL' % path)
    at = code_rewriter.included(text)
    source = text.decode('utf-8', 'replace')
    loaded = loaded_calls(calls, used, source, declared) if any(name in LOADERS for name in used) else []
    every = list(used) + loaded
    block = ''.join(code_rewriter.RENAME % {'p': PREFIX, 'n': name} for name in used)
    tail = ''.join('#pragma pop_macro("%s")\n' % name for name in used) + STATE
    tail += ''.join(COUNT % {'n': name, 'k': len(named_results(name, calls[name]))} for name in every)
    tail += MINE % ' '.join([''] + parts + ['']) + ''.join(read_of(name, calls[name], path) for name in every) + '}\n'
    for name in loaded:
        tail += 'static typeof(*%s) *%s%s;\n' % (name, POINT, name)
        head, call = code_rewriter.signed(name, declared[name], STAND)
        aim = call.replace('(%s)' % name, '(%s%s)' % (POINT, name), 1)
        tail += head + WRAP % {'n': name, 'g': given_of(name, calls[name]), 'c': aim}
    for name in used:
        head, call = code_rewriter.signed(name, declared[name], PREFIX)
        if (declared[name][0] == 'void') != (calls[name] == ''):
            die('%s gives %s, so its value in [fail.calls] is %s' % ((name, 'no result', 'the empty text')
                if declared[name][0] == 'void' else (name, 'a result', 'not the empty text')))
        if declared[name][0] == 'void':
            tail += head + EMPTY % {'n': name, 'c': call}
        elif name in LOADERS and loaded:
            tail += head + loader_wrap(name, call, code_rewriter.spelled(declared[name][0]), loaded, declared)
        else:
            tail += head + WRAP % {'n': name, 'g': given_of(name, calls[name]), 'c': call}
    return [(at, block)], tail


def failed(config, values):
    calls = failing_calls(config, values)
    root, where = Path(values['root']), code_rewriter.new_tree(values, 'fail')
    files = code_rewriter.united(each(config, values, lambda top, path, tree: code_rewriter.found(
        top, path, tree, calls), mark=code_rewriter.mark_of(calls), names=calls))
    code_rewriter.copy_area(root, where)
    for (path, used, declared, _), parts in files:
        if not used:
            continue
        text = (root / path).read_bytes()
        mine = layer(text, used, declared, calls, parts, Path(path).as_posix())
        (where / path).write_bytes(code_rewriter.layered(text, mine))
    csharp_rewriter.copied_csharp(config, values, 'fail', results_of_calls(calls))
