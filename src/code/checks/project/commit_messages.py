# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""commit_messages checks the message of each commit, and the title and the text
of a pull request.

The hook of git runs it before a commit is made. It cannot see a flag of the
command line, so CI checks again what git recorded.

own_span         Only the commits that neither branch holds. A branch cannot
                 repair a commit that is already there.
message_of       Reads the message as git will record it, without the lines
                 that git takes out.
cleaned_by_git   git gives GIT_EDITOR=: to a hook when it opens no editor. Then
                 it keeps each line that starts with #.
attributed       Finds a line that names a tool as an author, also inside of a
                 list, a table or a tag.
"""
import codecs
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

from core.arguments import arguments
from core.git import repository
from core.report import die, report
from core.settings import config_of

SCISSORS = ' ------------------------ >8 ------------------------'
AUTO = '#;@!$%^&|:'
STEPS = ('CHERRY_PICK_HEAD', 'REVERT_HEAD')
LINE = re.compile(r'(\w+)\([^()\s]+\): (\S.*)')


def faults(message, rules):
    line = LINE.fullmatch(message.split('\n')[0])
    found = ['the message has more than 1 line'] if '\n' in message else []
    if not line:
        found.append('the line is not type(scope): description')
    elif line.group(1) not in rules['types']:
        found.append('the type %s is not in the list' % line.group(1))
    if line and len(line.group(2).split()) > rules['words']:
        found.append('the description has %d words, and %d is the most' % (len(line.group(2).split()), rules['words']))
    found += ['the message has a character that is not ASCII: %s' % wide for wide in not_ascii(message)[:1]]
    first = line.group(2).split()[0] if line else ''
    if line and first not in rules['verbs']:
        found.append("the description starts with '%s', which is not a verb of [commit_messages] verbs" % first)
    return found


def git_setting(root, name, default):
    done = subprocess.run(['git', '-C', str(root), 'config', '--get', name], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 and done.stdout.strip() else default


def cleaned_by_git(root, lines, char, hooked):
    cleanup = git_setting(root, 'commit.cleanup', 'default')
    if cleanup != 'default':
        return cleanup == 'strip'
    if not hooked:
        return char in [line.rstrip() for line in lines]
    if os.environ.get('GIT_EDITOR') != ':':
        return True
    done = subprocess.run(['git', '-C', str(root), 'rev-parse', '--absolute-git-dir'], capture_output=True, text=True)
    folder = Path(done.stdout.strip()) if done.returncode == 0 else None
    return bool(folder) and any((folder / name).is_file() for name in STEPS)


def message_of(path, root, hooked=False):
    encoding = git_setting(root, 'i18n.commitEncoding', 'utf-8')
    try:
        codecs.lookup(encoding)
    except LookupError:
        encoding = 'utf-8'
    lines = Path(path).read_bytes().decode(encoding, errors='replace').replace('\r', '').split('\n')
    char = git_setting(root, 'core.commentChar', '#')
    if char == 'auto':
        char = next((one for one in AUTO if one + SCISSORS in lines or one in lines), '#')
    lines = lines[:lines.index(char + SCISSORS)] if char + SCISSORS in lines else lines
    worded = any(line.startswith(char) and re.search(r'\w', line[len(char):]) for line in lines)
    noted = worded and not cleaned_by_git(root, lines, char, hooked)
    kept = '\n'.join(line.rstrip() for line in lines if not line.startswith(char)).strip('\n')
    return kept, ['a line that starts with %s may be kept by git: remove it' % char] if noted else []


def pull_request_faults(event, rules):
    starts, anywhere = texts_of(rules, 'attribution'), texts_of(rules, 'attribution_anywhere')
    pull = event.get('pull_request') or {}
    title, body = pull.get('title') or '', re.sub(r'\r\n?', '\n', pull.get('body') or '')
    found = ['the title: %s' % fault for fault in faults(title.strip(), rules)]
    heads = [line[3:].strip() for line in body.split('\n') if line.startswith('## ')]
    wanted = rules['headings']
    found += ['the description has no heading ## %s' % head for head in wanted if head not in heads]
    if not found and [head for head in heads if head in wanted] != wanted:
        found.append('the headings of the description are not in the order %s' % ', '.join(wanted))
    for number, text in enumerate(body.split('\n'), 1):
        found += ['the description line %d has a character that is not ASCII: %s' % (number, wide)
                  for wide in not_ascii(text)[:1]]
        found += ['the description line %d is a line of attribution: %s' % (number, mark)
                  for mark in attributed(text, starts, anywhere)[:1]]
    return found


def texts_of(rules, key):
    value = rules.get(key)
    if not isinstance(value, list):
        die('[commit_messages] %s is not a list of texts' % key)
    if not value:
        die('[commit_messages] %s is an empty list: name at least 1 text' % key)
    if not all(isinstance(text, str) and flat(text) for text in value):
        die('[commit_messages] %s has a value that is not a text, or a text that is empty' % key)
    return value


def flat(text):
    return re.sub(r'[\s-]+', '', text).casefold()


def mark_pattern(mark):
    chars = [char for char in mark if not char.isspace() and char != '-']
    end = r'(?![A-Za-z0-9])' if chars[-1].isalnum() else ''
    return re.compile(r'[\s-]*'.join(re.escape(char) for char in chars) + end, re.I)


def attributed(line, starts, anywhere):
    marks = r'(?:[\s>*_#+|-]|\[[ xX]\]|<(?:[^<>"\']|"[^"]*"|\'[^\']*\')*>)*'
    start = re.sub(r'^' + marks + r'(?:[0-9]+[.)]' + marks + r')?', '', line)
    return ([mark for mark in starts if mark_pattern(mark).match(start)]
            + [mark for mark in anywhere if mark_pattern(mark).search(line)])


def not_ascii(text):
    return ['U+%04X' % ord(char) for char in text if ord(char) > 127]


def branch_refs(root, branches):
    found = []
    for branch in (branches['work'], branches['release']):
        for name in ('origin/' + branch, branch):
            done = subprocess.run(['git', '-C', str(root), 'rev-parse', '--verify', '-q', name + '^{commit}'],
                                  capture_output=True)
            if done.returncode == 0:
                found.append(name)
                break
    return found


def own_span(root, branches):
    refs = branch_refs(root, branches)
    if not refs:
        return ['-1', 'HEAD']
    done = subprocess.run(['git', '-C', str(root), 'rev-list', '-1', 'HEAD', '--not'] + refs,
                          capture_output=True, text=True)
    return ['HEAD', '--not'] + refs if done.stdout.strip() else ['-1', 'HEAD']


def main():
    args = arguments('--commits', '--event', '--message', '--hook')
    if args.hook is not None and (args.commits, args.event, args.message) != (None, None, None):
        die('--hook <file> is the run of the hook commit-msg, and takes no --commits, --event or --message')
    if args.message is not None or args.hook is not None:
        flag, path = ('--hook', args.hook) if args.hook is not None else ('--message', args.message)
        if not path or not Path(path).is_file():
            die("%s names no file of a commit message: '%s'" % (flag, path))
        message, noted = message_of(path, args.root, args.hook is not None)
        return report(noted + faults(message, config_of(args.root)['commit_messages']), 1, 'commit message')
    if args.event is not None:
        with open(args.event, encoding='utf-8') as file:
            event = json.load(file)
        return report(pull_request_faults(event, config_of(args.root)['commit_messages']), 1, 'pull request')
    if not shutil.which('git'):
        if args.commits is not None:
            die('no program git')
        return report([], 0, 'commits', 'this folder has no commit of git')
    head = subprocess.run(['git', '-C', str(args.root), 'rev-parse', '--verify', '-q', 'HEAD'], capture_output=True)
    if args.commits is None and not (repository(args.root) and head.returncode == 0):
        return report([], 0, 'commits', 'this folder has no commit of git')
    settings = config_of(args.root)
    span = [args.commits] if args.commits is not None else own_span(args.root, settings['branches'])
    done = subprocess.run(['git', '-C', str(args.root), 'log', '-z', '--format=%h%n%B'] + span,
                          capture_output=True, text=True, encoding='utf-8')
    if done.returncode:
        die('git log %s: %s' % (' '.join(span), done.stderr.strip()))
    commits = [entry.strip('\n').partition('\n') for entry in done.stdout.split('\0') if entry.strip()]
    rules = settings['commit_messages']
    report(['%s: %s' % (name, fault) for name, _, message in commits for fault in faults(message.strip(), rules)],
           len(commits), 'commits', 'the branch has no new commit')
