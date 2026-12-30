# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""compiler_flags checks that no command of the build hides a fault of our code.

A flag that turns a warning or a guard off hides a fault, and each other check
stays green. So this reads the commands as they run: compile_commands. It reads
the settings only for what a command cannot tell.

COMPILERS   [compilers] of the tools. A command that starts none of them obeys
            the rows of all.
weakens     1 flag of -Wno- is not in the row of clang: it speaks of the
            command, not of the code. zig has no runtime for vptr and function.
weakens_debug
            zig checks undefined behavior with no flag, so a build with no
            --debug turns that off. A build with --debug never does.
SYSTEM      The compiler gives no warning for a header of such a folder. So it
            is right for the headers of others, and wrong for our own.
strict      The flags of the language. Each command for our code has them. They
            come from the tools, so no table of a project makes them fewer.
folders_lost
            The compiler says nothing if a folder of headers is not there.
placed      A source of others that goes over our own files would free them of
            each rule.
imported    A language states imports if its compiler compiles a module with
            each source that imports it, with all its flags.
uncompiled  A source with no artifact has no syntax tree and no types, so a
            part of the checks never reads it. A check compiles the own
            rules of a project itself.
"""
import re
from pathlib import Path

from building.compile_commands import builds_of, commands_run
from core.arguments import arguments
from core.file_classes import CODE, OTHERS, TEST, classes, taken
from core.files import files
from core.languages import HEADERS, LANGUAGES, language_module, language_named
from core.other_builds import other_builds
from core.report import report
from core.settings import config_of, tools_table

COMPILERS = tools_table()['compilers']
SILENT = '|'.join(flag for row in COMPILERS.values() for flag in row['silent'])
SYSTEM, FOLDER = re.compile('(%s)(.*)' % SILENT), re.compile('(-I|%s)(.*)' % SILENT)
PLACE = re.compile(r'(?:\{build\}|(?:\{root\}/)?(?:build|third_party))/(?!.*\.\.)')


def ours_of(found, sources):
    return [path for path in sources if found.get(path, (OTHERS, None))[0] != OTHERS]


def hidden(command, strict, root, found, debug):
    known = compiler_of(command)
    rows = [known] if known else COMPILERS.values()
    weak = [one for row in rows for one in row['weakens'] + row['weakens_debug'] * debug]
    said = [flag for flag in command if flag not in strict and any(re.fullmatch(one, flag) for one in weak)]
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
    languages = sorted({found[path][1] for path in mine if found[path][1]})
    for language in languages if mine else []:
        strict = config['variables'].get(language, [])
        yield from ('%s hides a fault of our own code: remove it' % flag
                    for flag in hidden(command, strict, root, found, debug))
        absent = [flag for flag in strict if flag not in command]
        if compiles and absent and compiler_of(command):
            yield 'the kind %s compiles our own code with no %s' % (artifact['kind'], ' '.join(absent))
    for path in mine:
        one, language = found[path]
        if compiles and compiler_of(command) and not language:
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
    names = {Path(word).stem for word in command[:3]}
    return next((row for row in COMPILERS.values() if names & set(row['names'])), None)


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


def placed(config):
    return ['the source %s goes over the files of the project: write into = "{build}/third_party/%s"'
            % (source['name'], source['name']) for source in config.get('source', [])
            if not PLACE.match(source['into'])]


def main():
    args = arguments()
    config, found = config_of(args.root), classes(args.root)
    met, compiled, count, memo, top = {}, set(), 0, {}, args.root.as_posix() + '/'
    for built in builds_of(args, config):
        for artifact, sources, command, compiles in commands_run(config, built[1], memo):
            count, compiled = count + 1, compiled.union(
                sources, [word[len(top):] for word in command if word.startswith(top)],
                imported(args.root, sources, command) if compiles else ())
            for fault in [*flag_faults(config, built, found, artifact, sources, command, compiles),
                          *folders_lost(built[1], command)]:
                met.setdefault(fault, {})[artifact['name']] = True
    absent = None if config.get('artifact') or config.get('modules') else 'the project states no artifact'
    report(placed(config) + uncompiled(config, args.root, compiled) + [
        '%s (%d artifacts, the first is %s)' % (one, len(names), min(names)) for one, names in sorted(met.items())],
        count, 'commands', absent)
