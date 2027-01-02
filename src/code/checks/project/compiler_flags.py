# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""compiler_flags checks that no command of the build hides a fault of our code.

A flag can turn a warning or a guard off, or change the language. Then each
other check stays green. So this reads the commands as they run:
compile_commands. It reads the settings only for what a command cannot tell.

COMPILERS   [compilers] of the tools. Its name can stand behind the program
            that starts it.
allows      The flags that hide nothing. A compiler has too many that do, and
            each new version brings more. So each other flag is a fault. 1 flag
            of -Wno- speaks of the command, not of the code. zig has no runtime
            for vptr and function.
allows_release
            zig checks undefined behavior with no flag, so a build with no
            --debug turns that off. A build with --debug never does.
FLAG        A file of flags starts with `@`. A path of Linux starts with `/`,
            as a flag of csc does.
unjudged    Each flag of the language stands in the command 1 time. A second
            one of a project would change it. The tools give NDEBUG to a build
            with no --debug, also 1 time. From a project it is a fault, since
            each assert goes then, in the tests too. The command that links a
            program of C++ also compiles a file of C, with the flags of C.
SYSTEM      The compiler gives no warning for a header of such a folder. So it
            is right for the headers of others, and wrong for our own.
strict      The flags of the language. Each command for our code has them. They
            come from the tools, so no table of a project makes them fewer.
folders_lost
            The compiler says nothing if a folder of headers is not there.
imported    A language states imports if its compiler compiles a module with
            each source that imports it, with all its flags.
uncompiled  A source with no artifact has no syntax tree and no types, so a
            part of the checks never reads it. A program that is no compiler of
            the tools reads a source, and tells nothing of it. A check compiles
            the own rules of a project itself.
"""
import re
from pathlib import Path

from building.compile_commands import builds_of, commands_run
from core.arguments import arguments
from core.file_classes import CODE, OTHERS, SHARING, TEST, classes, taken
from core.files import files
from core.languages import HEADERS, LANGUAGES, language_module, language_named
from core.other_builds import other_builds
from core.report import report
from core.settings import config_of, tools_table

COMPILERS = tools_table()['compilers']
RELEASES = [flag for flag in tools_table()['variables']['optimize'] if flag.startswith('-D')]
SILENT = '|'.join(flag for row in COMPILERS.values() for flag in row['silent'])
FLAG = re.compile(r'-.+|@.+|/\w+[+-]?(?::.*)?')
SYSTEM, FOLDER = re.compile('(%s)(.*)' % SILENT), re.compile('(-I|%s)(.*)' % SILENT)


def ours_of(found, sources):
    return [path for path in sources if found.get(path, (OTHERS, None))[0] != OTHERS]


def unjudged(command, strict, debug):
    row, at = compiler_of(command)
    allowed = row['allows'] + row['allows_release'] * (not debug) + [one + '.*' for one in row['silent']]
    waiting = strict + RELEASES * (not debug)
    for flag in command[at + 1:]:
        if flag in waiting:
            waiting.remove(flag)
        elif FLAG.fullmatch(flag) and not any(re.fullmatch(one, flag) for one in allowed):
            yield flag


def hidden(command, strict, root, found, debug):
    said = list(unjudged(command, strict, debug))
    for at, flag in enumerate(command):
        match = SYSTEM.fullmatch(flag)
        folder = Path(root, match.group(2) or ''.join(command[at + 1:at + 2])) if match else None
        if folder and folder.is_relative_to(root):
            inside = folder.relative_to(root).as_posix() + '/'
            said += ['%s %s' % (match.group(1), inside[:-1])] if any(
                path.startswith(inside) and one != OTHERS for path, (one, _) in found.items()) else []
    return said


def flag_faults(config, built, found, artifact, sources, command, compiles):
    debug, values = built
    root, mine = Path(values['root']), ours_of(found, sources)
    known = compiler_of(command)
    languages = sorted({found[path][1] for path in mine if found[path][1]})
    for language in languages if known else []:
        strict = config['variables'].get(language, [])
        both = SHARING if language in SHARING else (language,)
        stated = list(dict.fromkeys(flag for one in both for flag in config['variables'].get(one, [])))
        yield from ('%s can hide a fault of our own code: remove it' % flag
                    for flag in hidden(command, stated, root, found, debug))
        absent = [flag for flag in strict if flag not in command]
        if compiles and absent:
            yield 'the kind %s compiles our own code with no %s' % (artifact['kind'], ' '.join(absent))
    for path in mine:
        one, language = found[path]
        if compiles and known and not language:
            yield '%s is compiled, and no check reads it: give it the end of its language' % path
        if one == TEST and not artifact.get('test'):
            yield '%s is shipped, and no check of the style reads it: move it to src, or write test = true' % path


def folders_lost(values, command):
    root, out, found = Path(values['root']), Path(values['out']), []
    for at, flag in enumerate(command):
        match = FOLDER.fullmatch(flag)
        folder = Path(root, match.group(2) or ''.join(command[at + 1:at + 2])) if match else None
        if folder and not folder.is_dir() and not folder.is_relative_to(out):
            found.append('%s %s: that folder is not there' % (match.group(1), folder.as_posix()))
    return found


def compiler_of(command):
    names = [re.sub(r'\.(?:exe|dll)$', '', word.replace('\\', '/').rpartition('/')[2]) for word in command]
    return next(((row, at) for at, name in enumerate(names) for row in COMPILERS.values()
                 if name in row['names']), None)


def imported(root, sources, command):
    known = {language_named(path) for path in sources} - {None}
    return {path for language in known if LANGUAGES[language].get('imports')
            for path in language_module(language, 'file_uses').compiled_with(root, sources, command)}


def uncompiled(config, root, compiled):
    others = other_builds(root)
    for name in sorted(set(others.values())):
        print('an other build system compiles the %d files of %s, so no check reads their types'
              % (list(others.values()).count(name), name))
    built = {name.partition('.')[2] for name in config['kinds']} - {''}
    rules = {path for language in built for path in files(root, config.get(language, {}).get('rules', []))}
    return ['%s: no artifact compiles this file, so not each check reads it' % path
            for path in taken(root, (CODE,), built)
            if not path.endswith(HEADERS) and path not in others and path not in compiled and path not in rules]


def main():
    args = arguments('--out', '--set')
    config, found = config_of(args.root), classes(args.root)
    met, compiled, count, memo, top = {}, set(), 0, {}, args.root.as_posix() + '/'
    for built in builds_of(args, config):
        for artifact, sources, command, compiles in commands_run(config, built[1], memo):
            count, compiled = count + 1, compiled.union(
                sources, [word[len(top):] for word in command if word.startswith(top)],
                imported(args.root, sources, command) if compiles else ()) if compiler_of(command) else compiled
            for fault in [*flag_faults(config, built, found, artifact, sources, command, compiles),
                          *folders_lost(built[1], command)]:
                met.setdefault(fault, {})[artifact['name']] = True
    absent = None if config.get('artifact') or config.get('modules') else 'the project states no artifact'
    report(uncompiled(config, args.root, compiled) + [
        '%s (%d artifacts, the first is %s)' % (one, len(names), min(names)) for one, names in sorted(met.items())],
        count, 'commands', absent)
