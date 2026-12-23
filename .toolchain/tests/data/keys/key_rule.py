# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import concurrent.futures
import hashlib
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path

# The rule of the key of a tree. For drawn pairs of dump commands, the compiler is the oracle: zig cc -E of the
# 2 commands, with the line markers that the tree reads. kept_tree of rewrite.py keeps the tree of the first job, and
# serves the second job: the rule cuts only the dump, which gives the oracle text. The safety claim: the tree that
# kept_tree serves for the second job has the text of the second job. A tree that is dumped again for the same text
# is a cost, not a fault: the rule counts it.
# kept_tree also keeps 2 promises of rewrite.py.md. It serves the kept tree when only a -D or -U that no file names,
# a -D that no paste can make, a flag of the code only, a -fPIC flag whose macro no file names, the order of folders
# with no name of 2 files, a new folder with no clash, or a file that no job reads changes. It dumps again when
# rewrite.py changes.
# Each pair changes 1 thing, of 1 kind. A kind with 2 edges draws each edge: a change that the text shows, and a
# change that it does not. The rule counts its reach: for each kind, the pairs with the same and with other text.
# Each edge that names a text must reach it.
# The rows share the drawn pairs and the texts of zig: each mode keys the pairs with its own import of rewrite.py
# and scan.py, in a thread of its own.
# Each line of the input names a mode. kept runs rewrite.py as it is. Each other mode cuts 1 part:
# looked keeps no name of the scan and no file that it finds, own reads no rewrite.py, macro does not see an
# #include of a macro, defines counts each -D, pastes sees no paste, first takes only the first file of a name,
# reached reads no included file, counted counts each flag, prefix gives no key the mark of UNSCANNED, again lets
# kept_tree serve a key of UNSCANNED, probed looks for no name of __has_include, next does not follow #include_next,
# pic never counts a flag of MACROS, spelled sees no %:include and no #include that a backslash splits, system
# counts no -D for the headers of zig, leading counts only a name with a leading _ and NDEBUG for them, forced finds
# no forced header, forms finds only -include, after reads no -idirafter folder, embed sees no #embed, embeddir
# reads no --embed-dir folder, probesize keeps no digest of a file of __has_embed, literal finds no value of a macro,
# quoted reads a comment mark in quotes, given sees no -D of a macro, blind checks the values of a macro against
# all the files that include it and not each file, comments finds no comment, and pch reads no -include-pch.
MACRO_NAMES = ('M1', 'M2', 'M3')
UNUSED = ('U0', 'U1', 'U2')
CODE = ('-fvisibility=hidden', '-falign-functions=16', '-falign-loops=16')
PIC = ('-fPIC', '-fpic', '-fPIE', '-fpie')
TARGET = ['-target', 'x86_64-linux-gnu']
# This target makes no code that is independent of its place unless a flag asks for it, so __PIC__ comes from -fPIC.
FREE = ['-target', 'x86_64-freestanding']
# The headers of this target read NOMINMAX, a name with no leading _ that no file of the project names.
WINDOWS = ['-target', 'x86_64-windows-gnu']
# An edit of a file adds a line. The file of -imacros gives only its macros, so its edit adds a macro.
EDITS = {'macros.h': '#define EDITED 1\n'}
BUILT_IN = re.compile(r'# [0-9]+ "<(built-in|command line)>"')
# Each kind with its edges. An edge names the text that it must reach, and the promise that it holds, if any.
KINDS = {
    'define': {'same': ('same', 'share'), 'other': ('other', None)},
    'undef': {'same': ('same', 'share'), 'other': ('other', None)},
    'paste': {'same': ('same', 'share'), 'other': ('other', None)},
    'order': {'same': ('same', 'share'), 'other': ('other', None), 'category': ('other', None)},
    'header': {'same': ('same', 'share'), 'other': ('other', None), 'second': ('same', None)},
    'system': {'same': ('same', None), 'other': ('other', None)},
    'code': {'same': ('same', 'share')},
    'pic': {'same': ('same', 'share'), 'named': ('other', None)},
    'probe': {'same': ('same', 'share'), 'has': ('other', None), 'next': ('other', None), 'created': ('other', None),
              'nextname': ('other', None)},
    'quote': {'same': ('same', None), 'other': ('other', None)},
    'folder': {'same': ('same', 'share'), 'other': ('other', None)},
    'forced': {'other': ('other', None), 'edited': ('other', None), 'joined': ('other', None),
               'long': ('other', None), 'macros': ('other', None)},
    'after': {'other': ('other', None)},
    'embed': {'quote': ('other', None), 'dir': ('other', None), 'has': ('other', None), 'empty': ('other', None)},
    'assert': {'other': ('other', None)},
    'winapi': {'other': ('other', None)},
    'macro': {'other': ('other', None), 'given': ('other', None), 'unset': ('same', 'share'),
              'twice': ('other', None), 'blind': ('other', None), 'guarded': ('other', None)},
    'pch': {'header': ('other', None)},
    'spelled': {'digraph': ('other', None), 'spliced': ('other', None)},
    'own': {'same': ('same', 'split')},
    'mixed': {'any': (None, None)},
}


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def header(draw, name, others, pastes):
    lines = ['#pragma once', 'int %s_here;' % name[:-2]]
    for at in range(draw.randint(1, 3)):
        pick = draw.randrange(4)
        tag = '%s_%d' % (name[:-2], at)
        if pick == 0 and others:
            lines.append(('#include "%s"' if draw.random() < 0.5 else '#include <%s>') % draw.choice(others))
        elif pick == 1:
            lines += ['#ifdef %s' % draw.choice(MACRO_NAMES), 'int v_%s;' % tag, '#endif']
        elif pick == 2 and pastes:
            lines += ['#define MAKE_%s(x) x##_TAIL' % tag, 'int p_%s = MAKE_%s(P);' % (tag, tag)]
        else:
            lines.append('int plain_%s;' % tag)
    return '\n'.join(lines) + '\n'


def drawn(draw, home, kind, edge):
    shutil.rmtree(home, ignore_errors=True)
    pastes = not (kind == 'paste' and edge == 'same')
    # A drawn clash would void the promise of a kind that changes the folders, so those kinds draw none.
    folders = ('order', 'header', 'probe', 'folder')
    clash = kind in ('order', 'header') and edge != 'same' or draw.random() < 0.2 and kind not in folders
    write(home / 'inc' / 'h0.h', header(draw, 'h0.h', ['h1.h'], pastes) + 'int h0_inc;\n')
    if clash:
        write(home / 'alt' / 'h0.h', header(draw, 'h0.h', ['h1.h'], pastes) + 'int h0_alt;\n')
    for name in ('h1.h', 'h2.h'):
        write(home / draw.choice(('inc', 'alt')) / name, header(draw, name, ['h2.h'] if name == 'h1.h' else [], pastes))
    write(home / 'sys' / 'orphan.h', 'int orphan;\n')
    write(home / 'sys' / 's0.h', 'int s0_sys;\n')
    write(home / 'forced.h', 'int forced;\n')
    write(home / 'macros.h', '#define FORCED_M 1\n')
    write(home / 'quo' / 'q.h', 'int q_quo;\n')
    write(home / 'inc' / 'q.h', 'int q_inc;\n')
    if not (kind == 'probe' and edge == 'created'):
        write(home / 'extra' / 'p.h', 'int p_extra;\n')
    write(home / 'extra' / 'n.h', 'int n_extra;\n')
    if kind == 'folder' and edge == 'other':
        write(home / 'new' / 'h1.h', 'int h1_new;\n')
    write(home / 'new' / 'other.h', 'int other_new;\n')
    write(home / 'inc' / 'named.h', 'int named;\n')
    source = ['#include "h0.h"', '#include <h1.h>', '#ifdef M0', 'int m0;', '#endif']
    if kind == 'system':
        write(home / 'inc' / 's0.h', 'int s0_inc;\n')
        source.append('#include <s0.h>')
    if kind == 'paste' and edge == 'other':
        source += ['#define MAKE_S(x) x##_TAIL', 'int k = MAKE_S(K);']
    if kind == 'pic' and edge == 'named':
        source += ['#ifdef __PIC__', 'int pic = __PIC__;', '#endif', '#ifdef __PIE__', 'int pie = __PIE__;', '#endif']
    if kind == 'probe' and edge in ('has', 'created'):
        source += ['#if __has_include(<p.h>)', 'int has;', '#endif']
    if kind == 'probe' and edge == 'next':
        write(home / 'inc' / 'n.h', '#include_next <n.h>\nint n_inc;\n')
        write(home / 'alt' / 'n.h', 'int n_alt;\n')
        source.append('#include <n.h>')
    if kind == 'probe' and edge == 'nextname':
        write(home / 'inc' / 'w.h', '#include_next <x.h>\nint w_inc;\n')
        write(home / 'alt' / 'x.h', 'int x_alt;\n')
        source.append('#include <w.h>')
    if kind == 'quote' and edge == 'other':
        source.append('#include "q.h"')
    if kind == 'macro':
        write(home / 'inc' / 'given.h', 'int given;\n')
        write(home / 'inc' / 'tw.h', 'int tw_inc;\n')
        write(home / 'alt' / 'tw.h', 'int tw_alt;\n')
        source += {'other': ['const char *glob = "/*";', '#define NAMED "named.h"', '#include NAMED', '/* end */'],
                   'given': ['#ifndef NAMED', '#define NAMED "named.h"', '#endif', '#include NAMED'],
                   'unset': ['/*', '#define UNSET_H OTHER_H', '*/', '#ifdef UNSET_H', '#include UNSET_H', '#endif'],
                   'twice': ['#define TWICE "tw.h"', '#include TWICE'],
                   'blind': ['#define BLIND "b.h"', '#include BLIND', '#include "deep/x.h"'],
                   'guarded': ['#define BLIND "b.h"', '#include BLIND', '#include "deep/x.h"']}[edge]
    if kind == 'macro' and edge in ('blind', 'guarded'):
        # deep/x.h includes BLIND of the source, so its "b.h" is deep/b.h, from its own folder. With guarded, it
        # has a value of its own too, in a branch that the compile skips.
        write(home / 'inc' / 'b.h', 'int b_inc;\n')
        guard = '#ifndef BLIND\n#define BLIND "a.h"\n#endif\n' if edge == 'guarded' else ''
        write(home / 'src' / 'deep' / 'x.h', guard + '#include BLIND\n')
        write(home / 'src' / 'deep' / 'b.h', 'int b_deep;\n')
    if kind == 'pch':
        write(home / 'pre.h', '#define PRE 1\nint pre_h;\n')
        source.append('int pre = PRE;')
    if kind == 'spelled':
        write(home / 'inc' / 'd.h', 'int d_inc;\n')
        source.append('%:include <d.h>' if edge == 'digraph' else '#inc\\\nlude <d.h>')
    if kind == 'forced' and edge == 'macros':
        source += ['int forced_m = FORCED_M;', '#ifdef EDITED', 'int was_edited;', '#endif']
    if kind == 'after':
        write(home / 'late' / 'late.h', 'int late;\n')
        source.append('#include <late.h>')
    if kind == 'embed':
        write(home / 'src' / 'blob.bin', 'AB')
        write(home / 'emb' / 'blob.bin', 'CD')
        write(home / 'emb' / 'empty.bin', '')
        source += {'quote': ['const unsigned char e[] = {', '#embed "blob.bin"', '};'],
                   'dir': ['const unsigned char e[] = {', '#embed <blob.bin>', '};'],
                   'has': ['#if __has_embed(<new.bin>)', 'int has;', '#endif'],
                   'empty': ['#if __has_embed(<empty.bin>) == __STDC_EMBED_EMPTY__', 'int empty;', '#endif']}[edge]
    if kind == 'assert':
        source += ['#include <assert.h>', 'void checked(int x) { assert(x); }']
    if kind == 'winapi':
        source += ['#include <minwindef.h>', 'int larger = max(1, 2);']
    write(home / 'src' / 's.c', '\n'.join(source) + '\n')


def command(draw, kind, edge):
    line = ['cc'] + (FREE if kind == 'pic' else WINDOWS if kind == 'winapi' else TARGET)
    if kind == 'system':
        line += ['-isystem', 'sys']
    if kind == 'forced' and edge != 'other':
        line += {'edited': ['-include', 'forced.h'], 'joined': ['-includeforced.h'], 'long': ['--include=forced.h'],
                 'macros': ['-imacros', 'macros.h']}[edge]
    if kind == 'after':
        line += ['-idirafter', 'late']
    if kind == 'macro' and edge == 'given':
        line.append('-DNAMED="given.h"')
    if kind == 'pch':
        line += ['-include-pch', 'pre.pch']
    if kind == 'embed':
        line += ['-std=c23', '--embed-dir=emb']
    line += ['-Iinc', '-Ialt']
    if kind == 'probe' and edge == 'created':
        line.append('-Iextra')
    if kind != 'system' and draw.random() < 0.5:
        line += ['-isystem', 'sys']
    if kind == 'probe' and draw.random() < 0.5:
        line.append('-Inew')
    line += ['-D%s=%d' % (one, draw.randint(1, 3)) for one in MACRO_NAMES + UNUSED if draw.random() < 0.4]
    if kind == 'undef':
        line.append('-DM0=1')
    if draw.random() < 0.3:
        line.append('-DK_TAIL=1' if kind != 'paste' else '-DP_TAIL=1')
    if kind != 'code' and draw.random() < 0.4:
        line.append(draw.choice(CODE))
    return line + ['-fsyntax-only', '-o', 'out.dump', 'src/s.c']


def added(line, *flags):
    at = line.index('-fsyntax-only')
    return line[:at] + list(flags) + line[at:]


def changed(draw, home, kind, edge, line):
    if kind == 'define':
        return added(line, '-D%s=7' % ('M0' if edge == 'other' else draw.choice(UNUSED) + 'x')), None
    if kind == 'undef':
        return added(line, '-U%s' % ('M0' if edge == 'other' else draw.choice(UNUSED) + 'x')), None
    if kind == 'paste':
        return added([one for one in line if not one.startswith('-DK_TAIL')], '-DK_TAIL=7'), None
    if kind == 'order' and edge == 'category':
        at = line.index('-Iinc')
        return line[:at] + ['-isystem', 'inc'] + line[at + 1:], None
    if kind == 'order':
        at = line.index('-Iinc')
        return line[:at] + ['-Ialt', '-Iinc'] + line[at + 2:], None
    if kind == 'header':
        return line, {'same': 'sys/orphan.h', 'other': 'inc/h0.h', 'second': 'alt/h0.h'}[edge]
    if kind == 'system':
        return line, 'inc/s0.h' if edge == 'other' else 'sys/s0.h'
    if kind == 'code':
        return added([one for one in line if not one.startswith(CODE)], draw.choice(CODE)), None
    if kind == 'pic':
        return added(line, draw.choice(PIC)), None
    if kind == 'probe' and edge in ('created', 'nextname'):
        return line, 'extra/p.h' if edge == 'created' else 'alt/x.h'
    if kind == 'probe':
        at = line.index('-Iinc')
        return line[:at + 1] + ['-Iextra'] + line[at + 1:], None
    if kind == 'quote':
        at = line.index('-Iinc')
        return line[:at] + ['-iquote', 'quo'] + line[at:], None
    if kind == 'folder':
        at = line.index('-Iinc')
        return line[:at] + ['-Inew'] + line[at:], 'new/other.h' if edge == 'same' else None
    if kind == 'forced' and edge == 'other':
        return added(line, '-include', 'forced.h'), None
    if kind == 'forced':
        return line, 'macros.h' if edge == 'macros' else 'forced.h'
    if kind == 'after':
        return line, 'late/late.h'
    if kind == 'embed':
        return line, {'quote': 'src/blob.bin', 'dir': 'emb/blob.bin', 'has': 'emb/new.bin',
                      'empty': 'emb/empty.bin'}[edge]
    if kind == 'assert':
        return added(line, '-DNDEBUG'), None
    if kind == 'winapi':
        return added(line, '-DNOMINMAX'), None
    if kind == 'macro' and edge == 'twice':
        at = line.index('-Iinc')
        return line[:at] + ['-Ialt', '-Iinc'] + line[at + 2:], None
    if kind == 'macro':
        return line, {'other': 'inc/named.h', 'given': 'inc/given.h', 'unset': 'sys/orphan.h',
                      'blind': 'src/deep/b.h', 'guarded': 'src/deep/b.h'}[edge]
    if kind == 'pch':
        return line, 'pre.h'
    if kind == 'spelled':
        return line, 'inc/d.h'
    return line, None


class Blind(dict):
    def get(self, key, default=None):
        return default if isinstance(key, tuple) and key[0] == 'looked' else super().get(key, default)


def keyed(rewrite, home, line, own, mode):
    kept = rewrite.OWN
    if mode != 'own':
        rewrite.OWN = own
    try:
        return rewrite.tree_key(home, line, Blind() if mode == 'looked' else {})
    finally:
        rewrite.OWN = kept


def served(rewrite, trees, key, line, text, dumps):
    # kept_tree dumps through dumped, which the rule cuts: it gives the oracle text of the job.
    rewrite.dumped = lambda command, root: dumps.append(command) or {'text': text}
    return rewrite.kept_tree(trees.parent.parent, trees, key, line)['text']


def oracle(zig, home, line, cache):
    at = line.index('-o')
    argv = [zig, 'cc'] + [one for one in line[1:at] if one != '-fsyntax-only'] + ['-E', line[-1]]
    # The local cache of zig is outside the home, so the files of the home are only the files of the job.
    done = subprocess.run(argv, cwd=home, capture_output=True, text=True,
                          env=dict(os.environ, ZIG_LOCAL_CACHE_DIR=str(cache)))
    if done.returncode != 0:
        return 'error: ' + done.stderr, False
    # The tree reads the markers of the files, and not those of the built-in macros or of the command line, whose
    # lines move with a flag such as -fPIC.
    return ''.join(one for one in done.stdout.splitlines(keepends=True) if not BUILT_IN.match(one)), True


def inputs_digest(store, home, line):
    # The text of zig cc -E depends only on the zig, the command, and the paths and bytes of the files of the job.
    # The kept trees of the modes are under trees, and zig never reads them. A file holds the place of the job as
    # a mark, as a text does, so 2 places of 1 job give 1 digest.
    whole = hashlib.sha256('\0'.join([store['zig'], store['version']] + line[1:]).encode())
    for path in sorted(one for one in home.rglob('*') if one.is_file() and one.relative_to(home).parts[0] != 'trees'):
        data = path.read_bytes()
        for form, mark in home_forms(home):
            data = data.replace(form.encode(), mark.encode())
        whole.update(b'\0' + path.relative_to(home).as_posix().encode() + b'\0' + data)
    return whole.hexdigest()


def home_forms(home):
    # The place of the job in a text: with each backslash doubled, as in a line marker of Windows, as it is, and
    # with forward slashes. Each form has a mark of its own.
    return [(str(home).replace('\\', '\\\\'), '<home\\>'), (str(home), '<home>'), (home.as_posix(), '<home/>')]


def stored(store, home, line):
    # The store keeps each text of zig in the build folder, so each world of --break and each later run reads it.
    # A text holds the place of the job as a mark, so 2 places of 1 job give 1 text.
    path = store['folder'] / (inputs_digest(store, home, line) + '.txt')
    if path.is_file():
        text = path.read_text(encoding='utf-8')
        for form, mark in reversed(home_forms(home)):
            text = text.replace(mark, form)
        return text, 'read'
    text, good = oracle(store['zig'], home, line, store['folder'].parent / 'zig-cache')
    # A failed run of zig is a fault of the row, and the store keeps no text of it.
    if not good:
        return text, 'ran'
    kept = text
    for form, mark in home_forms(home):
        kept = kept.replace(form, mark)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=store['folder'], suffix='.part', delete=False) as out:
        out.write(kept)
    try:
        os.replace(out.name, path)
    except PermissionError:
        os.unlink(out.name)
    return text, 'ran'


def texts(store, jobs, memo):
    todo = [(name, home, line) for name, home, line in jobs if name not in memo]
    with concurrent.futures.ThreadPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
        for name, (text, how) in zip([one[0] for one in todo], pool.map(lambda job: stored(store, *job[1:]), todo)):
            memo[name] = text
            store[how] += 1
    return [memo[name] for name, _, _ in jobs]


def precompiled(store, home):
    # The precompiled header of the kind pch, kept by the zig, the place and the bytes of pre.h. A copy has the same
    # bytes in each run, so the store finds the texts of the job.
    whole = hashlib.sha256('\0'.join([store['zig'], store['version'], str(home)]).encode() + b'\0' +
                           (home / 'pre.h').read_bytes())
    kept = store['folder'].parent / 'pch' / (whole.hexdigest() + '.pch')
    if kept.is_file():
        shutil.copyfile(kept, home / 'pre.pch')
        return
    subprocess.run([store['zig'], 'cc'] + TARGET + ['-x', 'c-header', 'pre.h', '-o', 'pre.pch'], cwd=home,
                   capture_output=True, env=dict(os.environ, ZIG_LOCAL_CACHE_DIR=str(kept.parent.parent / 'zig-cache')))
    if not (home / 'pre.pch').is_file():
        return
    kept.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('wb', dir=kept.parent, suffix='.part', delete=False) as out:
        out.write((home / 'pre.pch').read_bytes())
    try:
        os.replace(out.name, kept)
    except PermissionError:
        os.unlink(out.name)


def each_mode(pool, modes, job):
    # The modes share the drawn files, and each mode keys them with its own rewrite.py in a thread of its own.
    return dict(zip(modes, pool.map(lambda mode: job(mode, modes[mode]), modes)))


def judged(seed, one, text, tree, dumps, found):
    kind, edge = one['kind'], one['edge']
    want, promise = KINDS[kind][edge]
    same_text = one['text'] == text
    found['same' if same_text else 'other'] += 1
    found['over'] += bool(dumps) and same_text
    if want is None or want == ('same' if same_text else 'other'):
        found['edges'].add(edge)
    where = 'seed %d: %s %s, for %s' % (seed, kind, edge, ' '.join(one['after']))
    if text.startswith('error: ') or one['text'].startswith('error: '):
        said = text if text.startswith('error') else one['text']
        return [('error', '%s: zig cc -E failed: %s' % (where, said[:200]))]
    if tree != text:
        return [('text', '%s: kept_tree serves the tree of another text' % where)]
    if promise == 'share' and dumps:
        return [('promise', '%s: kept_tree dumps again, where rewrite.py.md promises the kept tree' % where)]
    if promise == 'split' and not dumps:
        return [('promise', '%s: kept_tree serves the kept tree, where rewrite.py.md promises a dump' % where)]
    return []


def checked(modes, store, seed, work, reach, memo, pool):
    draw = random.Random(seed)
    pairs = []
    for kind, edges in KINDS.items():
        # The precompiled header holds the place of its job, so each place needs a build of zig: 1 seed has it.
        for edge in edges if kind != 'pch' or seed == store['first'] else ():
            home = work / str(seed) / ('%s-%s' % (kind, edge))
            drawn(draw, home, kind, edge)
            if kind == 'pch':
                precompiled(store, home)
            # The first word is the zig of the case, as in a dump: key_counted reads the names of its headers.
            line = [store['zig']] + command(draw, kind, edge)[1:]
            pairs.append({'kind': kind, 'edge': edge, 'home': home, 'line': line})
    befores = each_mode(pool, modes, lambda mode, rewrite: [keyed(rewrite, one['home'], one['line'], b'rewrite.py',
                                                                    mode) for one in pairs])
    firsts = texts(store, [((seed, one['kind'], one['edge'], 0, tuple(one['line'])), one['home'], one['line'])
                         for one in pairs], memo)
    each_mode(pool, modes, lambda mode, rewrite: [served(rewrite, one['home'] / 'trees' / mode, key, one['line'], text,
                                                         []) for one, key, text in zip(pairs, befores[mode], firsts)])
    for one, text in zip(pairs, firsts):
        kind, edge, home = one['kind'], one['edge'], one['home']
        own, after = b'rewrite.py', one['line']
        steps = ([kind] if kind != 'mixed'
                 else draw.sample(('define', 'code', 'own', 'header', 'order'), draw.randint(1, 3)))
        for step in steps:
            if step == 'own':
                own = b'another rewrite.py'
                continue
            after, path = changed(draw, home, step, 'other' if kind == 'mixed' else edge, after)
            if path:
                write(home / path, ((home / path).read_text(encoding='utf-8') if (home / path).is_file() else '')
                      + EDITS.get(path, 'int edited;\n'))
        one.update(text=text, after=after, own=own)
    thens = each_mode(pool, modes, lambda mode, rewrite: [keyed(rewrite, one['home'], one['after'], one['own'], mode)
                                                          for one in pairs])
    seconds = texts(store, [((seed, one['kind'], one['edge'], 1, tuple(one['after'])), one['home'], one['after'])
                          for one in pairs], memo)

    def finished(mode, rewrite):
        failed = []
        for one, key, text in zip(pairs, thens[mode], seconds):
            dumps = []
            tree = served(rewrite, one['home'] / 'trees' / mode, key, one['after'], text, dumps)
            failed += judged(seed, one, text, tree, dumps, reach[mode][one['kind']])
        return failed
    return each_mode(pool, modes, finished)


def cut(rewrite, scan, mode):
    if mode == 'macro':
        scan.INCLUDE = re.compile(rb'^[ \t]*(?:#|%:)[ \t]*include(?:_next)?\b[ \t]*([<"])([^>"\n]+)[>"]', re.M)
    if mode == 'defines':
        scan.macro_used = lambda flag, files, memo: True
    if mode == 'pastes':
        scan.pastes = lambda text: (set(), set())
    if mode == 'first':
        every = scan.located_in
        scan.located_in = lambda name, places, memo: every(name, places, memo)[:1]
    if mode == 'reached':
        scan.reached = lambda source, dirs, memo, embeds=(): {source}
    if mode == 'counted':
        rewrite.key_counted = lambda flag, files, memo, zig=None: True
    if mode == 'prefix':
        tree_key, mark = rewrite.tree_key, rewrite.UNSCANNED
        rewrite.tree_key = lambda root, command, memo: tree_key(root, command, memo).replace(mark, '', 1)
    if mode == 'again':
        kept_tree, mark = rewrite.kept_tree, rewrite.UNSCANNED
        rewrite.kept_tree = lambda root, folder, key, command: kept_tree(root, folder, key.replace(mark, 'x', 1),
                                                                         command)
    if mode == 'probed':
        scan.PROBED = re.compile(rb'(?!)')
    if mode == 'next':
        scan.INCLUDE = re.compile(rb'^[ \t]*(?:#|%:)[ \t]*include\b[ \t]*(?:([<"])([^>"\n]+)[>"])?', re.M)
    if mode == 'pic':
        rewrite.MACROS = {flag: () for flag in rewrite.MACROS}
    if mode == 'spelled':
        scan.INCLUDE = re.compile(rb'^[ \t]*#[ \t]*include(?:_next)?\b[ \t]*(?:([<"])([^>"\n]+)[>"])?', re.M)
        scan.SPLICE = re.compile(rb'(?!)')
    if mode == 'system':
        scan.system_read = lambda flag, zig: False
    if mode == 'leading':
        scan.system_read = lambda flag, zig: flag[2:].split('=', 1)[0].startswith('_') or flag[2:] == 'NDEBUG'
    if mode == 'forced':
        scan.FORCED, scan.FORCED_LONG = (), ()
    if mode == 'forms':
        scan.FORCED, scan.FORCED_LONG = ('-include',), ()
    if mode == 'after':
        scan.FOLDERS = ('-isystem', '-iquote')
    if mode == 'embed':
        scan.EMBED = re.compile(rb'(?!)')
    if mode == 'embeddir':
        split = scan.split
        scan.split = lambda root, flags: split(root, flags)[:3] + ([],)
    if mode == 'probesize':
        rewrite.scan = replaced(scan, '                elif embed:\n', '                elif how == \'embed\':\n')
    if mode == 'literal':
        scan.values_of = lambda name, path, memo: []
    if mode == 'quoted':
        scan.COMMENT = re.compile(rb'((?!))|/\*.*?\*/|//[^\n]*', re.S)
    if mode == 'given':
        rewrite.scan = replaced(scan, '    if names.keys() & {one.group()',
                                '    if False and names.keys() & {one.group()')
    if mode == 'blind':
        rewrite.scan = replaced(scan, 'for own in owns for path', 'for own in [frozenset().union(*owns)] for path')
    if mode == 'comments':
        scan.COMMENT = re.compile(rb'((?!))')
    if mode == 'pch':
        rewrite.scan = replaced(scan, '    if any(flag.startswith(PRECOMPILED) for flag in flags):', '    if False:')


def replaced(module, old, new):
    # A cut: the module again, from its text with 1 exact replace. A text that is not there gives a line.
    path = Path(module.__file__)
    text = path.read_text(encoding='utf-8')
    if old not in text:
        print('the cut text is not in %s: %s' % (path.name, old), flush=True)
        return module
    fresh = types.ModuleType(module.__name__)
    fresh.__file__ = str(path)
    exec(compile(text.replace(old, new), str(path), 'exec'), fresh.__dict__)
    fresh.NAMES = module.NAMES
    return fresh


def main():
    # The arguments: the root, the zig, the seeds, the folder of the case, and the build folder of the store.
    root, zig, work = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[4])
    # The seeds are a file of 1 seed on each line, as {seeds} gives, or a list with commas.
    given = Path(sys.argv[3])
    listed = given.read_text(encoding='utf-8').split() if given.is_file() else sys.argv[3].split(',')
    seeds = [int(one) for one in listed]
    sys.path.insert(0, str(root / '.toolchain' / 'tools'))
    os.environ['MC23T_LOCKS'] = str(work / 'locks')
    # The temporary folder is of the case too, so the locks of the machine are in work/tmp/mc23t-locks.
    (work / 'tmp').mkdir(parents=True, exist_ok=True)
    tempfile.tempdir = os.environ['MC23T_MACHINE'] = str(work / 'tmp')
    rows = [line.strip() for line in sys.stdin]
    modes, names = {}, None
    for mode in dict.fromkeys(rows):
        for name in ('rewrite', 'build', 'scan'):
            sys.modules.pop(name, None)
        import rewrite
        import scan
        # The names of the headers of zig are 1 set for each mode, read 1 time before the threads.
        if names is None:
            scan.system_names(zig)
            names = scan.NAMES
        scan.NAMES = names
        # The dump is cut, so kept_tree needs no slot of the dumps of this machine.
        rewrite.SLOTS[0] = 64
        cut(rewrite, scan, mode)
        modes[mode] = rewrite
    reach = {mode: {kind: {'same': 0, 'other': 0, 'over': 0, 'edges': set()} for kind in KINDS} for mode in modes}
    failed = {mode: [] for mode in modes}
    failing = dict.fromkeys(modes, 0)
    memo = {}
    version = subprocess.run([zig, 'version'], capture_output=True, text=True).stdout.strip()
    store = {'zig': zig, 'version': version, 'folder': Path(sys.argv[5]) / 'keys' / 'oracle', 'ran': 0, 'read': 0,
             'first': seeds[0]}
    store['folder'].mkdir(parents=True, exist_ok=True)

    with concurrent.futures.ThreadPoolExecutor(len(modes)) as pool:
        for seed in seeds:
            for mode, found in checked(modes, store, seed, work / 'keys', reach, memo, pool).items():
                failed[mode] += found
                failing[mode] += bool(found)
    for number, mode in enumerate(rows):
        print('row %d:' % (number + 1), flush=True)
        print('the texts of zig: %d run, %d read from the store' % (store['ran'], store['read']))
        told(mode, seeds, failed[mode], failing[mode], reach[mode])
        print('row %d done' % (number + 1))
        print('', flush=True)


def told(mode, seeds, failed, failing, reach):
    for _, one in failed[:3]:
        print(one)
    pairs = sum(found['same'] + found['other'] for found in reach.values())
    counts = {kind: sum(1 for one, _ in failed if one == kind) for kind in ('text', 'promise', 'error')}
    print('the key rule, %s: %d seeds, %d pairs, %d fail in %d seeds: %d trees of another text, %d broken '
          'promises, %d errors of zig' % (mode, len(seeds), pairs, len(failed), failing, counts['text'],
                                         counts['promise'], counts['error']))
    print('reach: ' + ', '.join('%s %d same %d other %d over' % (kind, found['same'], found['other'], found['over'])
                                 for kind, found in reach.items()))
    edges = all(found['edges'] == set(KINDS[kind]) for kind, found in reach.items())
    print('the key rule, %s: each kind reaches its edges: %s' % (mode, 'yes' if edges else 'no'))
    print('the key rule, %s: fails in at least 1 pair: %s' % (mode, 'yes' if failed else 'no'))
    print('the key rule, %s: fails through another text: %s' % (mode, 'yes' if counts['text'] else 'no'))
    print('the key rule, %s: breaks a promise: %s' % (mode, 'yes' if counts['promise'] else 'no'))

if __name__ == '__main__':
    main()
