# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""refused_calls writes the layer of C that makes a call fail where a case
states it. So a test reaches the code after a failure.

layer         Writes the copy of 1 source. Each function that uses a call has
              its own wrapper of it, so a pointer and a macro have the right
              place too. The files of 1 program share 1 count of the calls.
STATE         What 1 source keeps between 2 calls. The code for it is in
              refused.h.
WRAP          A failed call never reaches the system, so it takes nothing. A
              call of a part that the case does not name has no number, else
              a sweep would end at it.
loader_body   A call can come from GetProcAddress or dlsym. The program then
              gets a function that can fail too. Its place has the function
              that asked for it.
owned_by      The folder of a file says its part, also if a program of another
              part compiles it. A file outside of all parts belongs to each
              part whose programs have it.
"""
from pathlib import Path

from building.c.syntax_tree_steps import each
from core.report import die
from core.settings import part_of_file
from instrumenting.c import code_rewriter
from instrumenting.call_results import named_results

PREFIX = 'c23b_f_'
STAND = 'c23b_ft_'
POINT = 'c23b_fp_'
LOADERS = ('GetProcAddress', 'dlsym')
STATE = r'''#pragma clang diagnostic ignored "-Wcast-function-type-mismatch"
#pragma clang diagnostic ignored "-Wshadow"
#include "%(runtime)s/refused.h"
[[gnu::weak, gnu::visibility("hidden")]] atomic_int_least64_t c23b_fh;
static c23_refused_t c23b_own = { &c23b_fh, -1, false };
static void c23b_fread(void);
'''
COUNT = ('[[gnu::weak, gnu::visibility("hidden")]] atomic_int_least64_t c23b_fc_%(n)s;\n'
         '[[gnu::weak, gnu::visibility("hidden")]] int64_t c23b_fg_%(n)s;\nstatic int64_t c23b_fs_%(n)s[%(k)d];\n')
SIDE = '    c23b_fs_%(n)s[%(i)d] = c23_plan_get_number(" %(w)s=");\n'
SAID = 'the plan of the refused calls names %s, and %s\\n'
WRONG = '    c23_plan_require(!c23_plan_is_named(" %(n)s%(o)s")%(s)s, "%(t)s");\n'
GIVEN = ('    if (c23b_fq == c23b_fs_%(n)s[%(i)d] || c23_refused_is_now("%(p)s", "%(w)s")) {\n'
         '        c23_plan_tell();\n        c23_refused_end(&c23b_own, "%(p)s", "%(n)s");\n'
         '        return (%(v)s);\n    }\n')
MINE = ('#ifndef __wasm__\n[[gnu::constructor]]\n#endif\nstatic void c23b_fread(void)\n{\n'
        '    c23b_own.is_own = c23_plan_is_for("%s");\n    if (!c23b_own.is_own)\n        return;\n')
BEGIN = '    c23_refused_begin(&c23b_own, "%(p)s", %(r)s, "%(t)s");\n'
TURN = ('    int64_t c23b_fq;\n\n    if (c23_refused_is_turn(&c23b_own))\n        c23b_fread();\n'
        '%(b)s    c23b_fq = c23_refused_count(&c23b_own, &c23b_fc_%(n)s, &c23b_fg_%(n)s);\n%(g)s')
WRAP = TURN + ('    {\n        auto c23b_fr = %(c)s;\n\n        c23_refused_end(&c23b_own, "%(p)s", "%(n)s");\n'
               '        return (c23b_fr);\n    }\n}\n')
EMPTY = '%(b)s    %(c)s;\n    c23_refused_end(&c23b_own, "%(p)s", "%(n)s");\n}\n'
LOADED = '''    if (a1 && !strcmp((const char *)a1, "%(i)s")) {
        %(p)s%(i)s = (typeof(*%(i)s) *)c23b_fp;
        if (c23b_fp)
            return ((%(r)s)%(s)s%(i)s);
    }
'''


def result_words(name, value):
    return [key.partition(':')[1:] for key, _ in named_results(name, value)]


def results_said(name, value):
    if value == '':
        return 'it gives no result'
    names = ''.join(' ' + word for _, word in result_words(name, value) if word)
    return 'its results are:' + names if names else 'its result has no name'


def wrapper_body(name, value, place, call, form=WRAP):
    words = [' ' + word if word else '' for _, word in result_words(name, value)]
    results = '"%s"' % ''.join(words) if value != '' else 'nullptr'
    given = ''.join(GIVEN % {'n': name, 'i': at, 'p': place, 'w': word, 'v': text}
                    for at, (word, (_, text)) in enumerate(zip(words, named_results(name, value))))
    begin = BEGIN % {'p': place, 'r': results, 't': SAID % (place, results_said(name, value))}
    return form % {'n': name, 'p': place, 'b': begin, 'g': given, 'c': call}


def read_of(name, value):
    sides, said = named_results(name, value), SAID % (name, results_said(name, value))
    out = ''.join(SIDE % {'n': name, 'i': at, 'w': word} for at, (word, _) in enumerate(sides))
    known = ''.join(' || c23b_fs_%s[%d]' % (name, at) for at in range(len(sides)))
    if isinstance(value, dict) or value == '':
        out += WRONG % {'n': name, 'o': '=', 's': '', 't': said}
    return out + WRONG % {'n': name, 'o': ':', 's': known if isinstance(value, dict) else '', 't': said}


def loaded_calls(calls, used, source, declared):
    return [name for name in calls if name not in used and name not in LOADERS
            and name in declared and ('"%s"' % name) in source]


def loader_body(name, value, place, call, result, stands):
    return '    void *c23b_fp;\n' + wrapper_body(name, value, place, call, TURN) \
        + '    c23b_fp = (void *)(%s);\n    c23_refused_end(&c23b_own, "%s", "%s");\n' % (call, place, name) + ''.join(
        LOADED % {'i': item, 'p': pointer, 's': stand, 'r': result} for item, pointer, stand in stands) \
        + '    return ((%s)c23b_fp);\n}\n' % result


def values_checked(path, used, declared, calls):
    if ' ' in path:
        die('%s holds a space, and the layer names each file in a key of C23_FAIL' % path)
    for name in used:
        if (declared[name][0] == 'void') != (calls[name] == ''):
            die('%s gives %s, so its value in [fail.calls] is %s' % ((name, 'no result', 'the empty text')
                if declared[name][0] == 'void' else (name, 'a result', 'not the empty text')))


def wrappers(rows, loaded, declared, calls, path):
    out, places = '', []
    for (name, owner), number in rows.items():
        place, stands = '%s:%s:%s' % (path, owner, name), []
        for item in loaded if name in LOADERS else []:
            pointer, stand = '%s%d_' % (POINT, number), '%s%d_' % (STAND, number)
            at = '%s:%s:%s' % (path, owner, item)
            head, call = code_rewriter.signed(item, declared[item], stand)
            aim = call.replace('(%s)' % item, '(%s%s)' % (pointer, item), 1)
            out += 'static typeof(*%s) *%s%s;\n' % (item, pointer, item) + head
            out += wrapper_body(item, calls[item], at, aim, EMPTY if calls[item] == '' else WRAP)
            stands.append((item, pointer, stand))
            places.append((at, item))
        signed = code_rewriter.each_signed(name, declared, code_rewriter.prefix_of(PREFIX, number))
        places.append((place, name))
        if stands:
            result = code_rewriter.spelled(declared[name][0])
            out += ''.join(head + loader_body(name, calls[name], place, call, result, stands) for head, call in signed)
        else:
            form = EMPTY if calls[name] == '' else WRAP
            out += ''.join(head + wrapper_body(name, calls[name], place, call, form) for head, call in signed)
    return out, {place + end for place, name in places
                 for end in ('', *(''.join(one) for one in result_words(name, calls[name])))}


def layer(text, declared, calls, parts, path, places, counted=()):
    rows = code_rewriter.numbered(places)
    used = sorted({name for name, _ in rows})
    if not used:
        return [], '', set()
    values_checked(path, used, declared, calls)
    source = text.decode('utf-8', 'replace')
    loaded = loaded_calls(calls, used, source, declared) if any(name in LOADERS for name in used) else []
    every = used + loaded
    tail = ''.join('#pragma pop_macro("%s")\n' % name for name in used)
    tail += STATE.replace('%(runtime)s', code_rewriter.RUNTIME)
    tail += ''.join(COUNT % {'n': name, 'k': len(named_results(name, calls[name]))} for name in every)
    tail += MINE % ' '.join([''] + parts + ['']) + ''.join(read_of(name, calls[name]) for name in every) + '}\n'
    text_of_all, named = wrappers(rows, loaded, declared, calls, path)
    return code_rewriter.switched(text, places, rows, PREFIX, counted), tail + text_of_all, named


def refused_of(values, change, file, parts, forms):
    path, _, declared, _, places = file
    blocks, tail, named = layer((Path(values['root']) / path).read_bytes(), declared, change.calls, parts,
                                Path(path).as_posix(), places)
    change.places.update(named)
    return forms.worded((blocks, tail), declared)


def refusing_layers(config, values, change, forms):
    root, calls = Path(values['root']), change.calls
    files = code_rewriter.united(root, each(
        config, values, lambda top, path, tree: forms.found(top, path, tree, calls),
        mark=code_rewriter.mark_of(calls, own=forms.own), names=calls, language=forms.language))
    return {file[0]: refused_of(values, change, file, owned_by(config, file[0], parts), forms)
            for file, parts in files if file[1]}


def owned_by(config, path, parts):
    own = part_of_file(config, Path(path).as_posix())
    return [own] if own else parts
