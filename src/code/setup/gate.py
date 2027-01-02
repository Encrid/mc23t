# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""gate runs what the CI runs for a pull request. Thus a person can find each
fault before the push:

    python project.py gate --into main
    python project.py gate --gate break

[gates.<gate>] of the settings of the tools holds the commands. No other place
names them, so the CI and a person run the same.

job_rows   1 row for each gate and target. The CI makes 1 job of each row, so
          no target of the project can be left out.
into      The keys of [branches] that the pull request goes to. The only branch
          of a project has both of them, so it gets each gate.
languages, needs
          A gate can be for some languages only, or for the targets that have a
          value for 1 key.
commands  A gate that needs groups does not run if no group tests the change.
          One that measures no file can pass only if the command measures.
TAKES     The rows are the same for each range of commits.
main      --jobs writes the rows for the CI, and runs nothing. A command that
          fails does not stop the next one, so 1 run shows all faults.
"""
import json
import subprocess

from core.arguments import arguments, mode_in
from core.file_classes import languages_in
from core.git import base, changed_files
from core.own_writes import text_written
from core.report import die
from core.settings import branches_of, config_of, tools_table
from core.tool_commands import tool_command
from core.variables import this_target

TAKES, NO_FILE, MEASURES = {'--jobs': (), '': ('--commits',)}, '--unmeasured', {'--branches', '--leaks'}


def job_rows(config, languages, into, only):
    branches = branches_of(config)
    sides = {side for side, branch in branches.items() if branch == into} or die(
        'no gate is for the branch %s: name %s' % (into, ' or '.join(dict.fromkeys(branches.values()))))
    gates = tools_table()['gates']
    unknown = [name for name in only or () if name not in gates]
    if unknown:
        die('no gate %s; the gates: %s' % (unknown[0], ' '.join(gates)))
    return [{'gate': name, 'target': target, 'runner': row['runner'], 'architecture': row['architecture']}
            for name, gate in gates.items() for target, row in config['targets'].items()
            if sides & set(gate['into']) and name in (only or gates) and ('needs' not in gate or row[gate['needs']])
            and set(gate.get('languages', languages)) & set(languages)]


def changed_groups(root, commits, into):
    since, _, to = commits.partition('..')
    listed = root / tools_table()['build']['folder'] / 'tmp' / 'changed.txt'
    text_written(listed, '\n'.join(changed_files(root, since, to or 'HEAD')))
    asked = subprocess.run([*tool_command('affected_tests'), '--root', str(root), '--changed', str(listed),
                            '--into', into], stdout=subprocess.PIPE)
    if asked.returncode:
        die('the groups of the change are not known')
    return asked.stdout.decode('utf-8').split()


def commands(name, target, commits, groups):
    gate, found = tools_table()['gates'][name], []
    for line in gate['run']:
        words = line.split()
        if '{groups}' not in words:
            found.append([word.format(target=target, commits=commits) for word in words])
        elif groups:
            found.append(words[:-1] + [one for one in groups if one != NO_FILE or MEASURES & {*words}])
    return found


def ran(root, words):
    print('python project.py ' + ' '.join(words), flush=True)
    return subprocess.run([*tool_command(words[0]), *words[1:], '--root', str(root)]).returncode == 0


def main():
    args = arguments('--into', *TAKES[mode_in(TAKES)], ('--gate', str, 'append'), jobs='--jobs')
    config = config_of(args.root)
    into = args.into or branches_of(config)['work']
    rows = job_rows(config, languages_in(args.root), into, args.gate)
    if args.jobs:
        print(json.dumps(rows))
        return
    target = this_target(config['targets'])
    names = [row['gate'] for row in rows if row['target'] == target] or die('no gate is for this machine')
    shared = base(args.root, into)
    commits = args.commits or (shared + '..HEAD' if shared else die('no branch %s: name --commits' % into))
    options = [option for name in names for option in tools_table()['gates'][name].get('fetch', ())]
    if not ran(args.root, ['fetch', *dict.fromkeys(options)]):
        die('the tools of the gate are not there')
    groups = changed_groups(args.root, commits, into)
    if not groups:
        print('no group of cases tests this change')
    failed = [' '.join(words) for name in names for words in commands(name, target, commits, groups)
              if not ran(args.root, words)]
    return die('failed: ' + ', '.join(failed)) if failed else print('each gate passes: ' + ' '.join(names))
