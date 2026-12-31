# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""git_repository runs git in a drawn repository, for the rules of this folder.

started   Runs a program, and gives True if it ended well, with its output.
fresh_variables
          The variables of a person at a prompt. Those of this run would tell
          the tools where the project of the rule is.
git_run   The author of each commit is a name of the rule, so the settings of
          the person do not count.
git_done  Breaks the rule with the claim GIT if git refuses what the rule needs.
"""
import os
import subprocess

from projects.claims import claim

REMOVED = ('GIT_EDITOR', 'C23_')
GIT = 'git does what the rule asks'
NAMED = ('-c', 'user.name=a', '-c', 'user.email=a@example.org')


def started(words, root, env=None):
    done = subprocess.run(words, cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True, encoding='utf-8',
                          errors='replace')
    return done.returncode == 0, done.stdout + done.stderr


def fresh_variables():
    env = {**os.environ}
    for name in [one for one in env if one.startswith(REMOVED)]:
        del env[name]
    return env


def git_run(root, *words, env=None):
    return started(['git', '-C', str(root), *NAMED, *words], root, env)


def git_done(root, *words):
    passes, said = git_run(root, *words)
    claim(passes, '%s: %s fails: %s' % (GIT, ' '.join(words), said))
    return said.strip()
