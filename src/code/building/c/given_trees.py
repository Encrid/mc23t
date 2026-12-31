# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""given_trees gives the jobs of the syntax trees for code that a build of
others compiles.

Given         The artifacts with no step each. files has their sources, and
              faults tells why commands are not there or are not usable.
claimed       The command whose flags a header gets. A header of such an
              artifact that no source includes gets the flags of the source
              that is nearest in the folders. A header of another artifact
              gets them only if no source of ours includes it.
tree_words    The command that writes a tree. All sources with the same flags
              share 1 compile of the headers that the build forces in.
"""
import concurrent.futures
import os
from pathlib import Path

from building.c.given_commands import LANGUAGE, NotGiven, commands_given, digests_beside, old_header, tracked_files
from building.c.taken_branches import Compile
from core.languages import language_named
from syntax.c.recorded_reads import FRONTS, Reads, precompiled, reads_key
from syntax.c.syntax_tree import TREE

INCLUDED = ('-I', '-isystem', '-iquote', '-idirafter')


def error_in(said):
    return next((one for one in said.splitlines() if ' error: ' in one), said.splitlines()[-1])


class Given:
    def __init__(self, values, found, every):
        self.root, self.values, self.every, self.faults = Path(values['root']), values, frozenset(every), []
        self.ours, self.files, self.rows = tracked_files(self.root, every), {}, []
        self.digests, self.reads = {}, Reads(values['zig'], Path(values['build']) / 'trees')
        for artifact, mine in found:
            mine = dict(mine, sources=[path for path in mine['sources'] if language_named(path) in LANGUAGE])
            self.files.update(dict.fromkeys(mine['sources'], artifact['name']) if mine['sources'] else {})
            if mine['sources']:
                self.give(artifact, mine)

    def give(self, artifact, mine):
        try:
            if 'commands' not in artifact:
                raise NotGiven('state in commands the file of the compile commands')
            path, commands = commands_given(artifact, mine, self.values, self.ours)
            if not commands:
                raise NotGiven('no command of %s compiles 1 of its sources' % path.as_posix())
            self.digests[path] = digests_beside(path)
            self.rows += [(artifact['name'], path, command) for command in commands]
        except NotGiven as why:
            self.faults.append('X2 no tree shows the %d files of the artifact %s: %s'
                               % (len(mine['sources']), artifact['name'], why))

    def claimed(self, header, reached, compiled):
        users, name = reached.get(header, set()), self.files.get(header)
        rows = [command for one, _, command in self.rows if name in (None, one)]
        users_of = [command for command in rows if command.files & users]
        if users_of or name is None:
            return users_of[0] if users_of and (name or not users & compiled) else None
        return max(rows, key=lambda one: max(len(os.path.commonprefix([header, path])) for path in one.files),
                   default=None)

    def old(self, headers):
        for header in headers:
            for name, path, command in self.rows:
                folders = [folder for word, folder in zip(command.flags, command.flags[1:]) if word in INCLUDED]
                made = old_header(self.root, header, path, self.digests[path], folders, self.ours) \
                    if name == self.files.get(header) else None
                if made:
                    yield '%s:1: X2 this header changed after %s, and the build makes %s: run the build again' % (
                        header, path.name, made)
                    break

    def tree_words(self, command, source, number):
        flags = [*command.flags, *TREE]
        made, forced, why = precompiled(self.reads, command.flags, command.language, command.forced,
                                        lambda path: os.path.normcase(os.path.normpath(path)) in self.ours)
        if why:
            raise NotGiven('the headers that the build forces into %s do not compile: %s' % (command.source, why))
        flags += ['-include-pch', made.as_posix()] if made else []
        for one in forced:
            flags += ['-include', one]
        work = Path(self.values['out']) / 'obj' / 'given' / ('%d.dump' % number)
        return [self.values['zig'], *FRONTS, *flags, '-x', command.language, '-o', work.as_posix(), source]

    def compiles(self, language, headers):
        wanted = [(command, command.source, command.files) for *_, command in self.rows
                  if command.language == LANGUAGE[language]]
        jobs = []
        for number, (command, source, files) in enumerate(wanted + headers):
            try:
                jobs.append((source, self.tree_words(command, source, number), files))
            except NotGiven as why:
                self.faults += ['X2 no tree shows a part of the code: %s' % why] * (not any(
                    str(why) in one for one in self.faults))
        with concurrent.futures.ThreadPoolExecutor(self.values['jobs']) as pool:
            keys = list(pool.map(self.key_of, [command for _, command, _ in jobs]))
        return [Compile(source, command, key, files, held, self.every)
                for (source, command, files), (key, held) in zip(jobs, keys)]

    def unusable(self, failed, headers):
        return ['X2 clang cannot read %s as the build does: %s' % (source, error_in(said))
                for source, said in failed.items() if said and source not in headers]

    def key_of(self, command):
        def unowned(path):
            path = os.path.normcase(os.path.normpath(path))
            top = os.path.normcase(os.path.normpath(self.root)) + os.sep
            return path.startswith((top + 'src' + os.sep, top + 'include' + os.sep)) and path not in self.ours
        return reads_key(self.reads, command, unowned)
