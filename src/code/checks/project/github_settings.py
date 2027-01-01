# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""github_settings checks the settings of the repository on GitHub.

No file of the repository shows them, so a change of them is seen nowhere else.

DEMAND     check runs it only with --remote.
checks_of  A ruleset that asks for a check that no workflow gives blocks each
           pull request. A check that no ruleset asks for blocks none. The
           tools have 1 job that waits for all others: github_workflows.
CALLED     The name of a check is the job of the project, then the job of the
           tools. It holds the branch, so a pull request that gets a
           different base waits for a new run.
faults     A pull request into the branch of the releases makes a merge commit,
           and each other one merges by rebase. The only branch of a project
           takes changes, so it merges by rebase too. A token of a run cannot
           read each setting. The check then names the setting, and that is no
           fault.
STRICT     With it, a pull request must hold the last commit of its branch. So
           the files that its run tested are the files that land. MOVED and
           BLOCKED tell which branch needs it, and which one it would close.
ask        With --answers, a file gives the answers, and no gh runs.
"""
import json
import subprocess
from pathlib import Path

from core.arguments import arguments
from core.folders import holds_tools
from core.report import report
from core.settings import branches_of, config_of

DEMAND = 'it needs gh and a login: check --remote'
FOLDER = '.github/workflows/'
CLA = FOLDER + 'cla.yml'
CALLED = {FOLDER + 'ci.yml': 'ci / check (%s)', FOLDER + 'pull_request.yml': 'pull_request / description'}
OWN = ['toolchain', 'description']
SIGNATURES = 'cla-signatures'
SETTINGS = {'allow_squash_merge': False, 'allow_rebase_merge': True, 'allow_merge_commit': True,
            'delete_branch_on_merge': True, 'merge_commit_title': 'PR_TITLE', 'merge_commit_message': 'BLANK'}
PROTECTS = ('deletion', 'non_fast_forward')
STRICT = 'strict_required_status_checks_policy'
MOVED = ('the ruleset of %s lets a pull request merge after the branch moved, so no run has tested the result: '
         'set %s to true')
BLOCKED = ('the ruleset of %s asks for a pull request that holds its last commit. That one is a merge commit, and the '
           'branch of the changes never gets it, so no release can merge: set %s to false')


def ask(root, path, answers):
    if answers is not None:
        return answers.get(path)
    done = subprocess.run(['gh', 'api', path], cwd=root, capture_output=True, encoding='utf-8')
    return json.loads(done.stdout) if done.returncode == 0 else None


def checks_of(root, active, cla, branch):
    if holds_tools(root):
        names = OWN
    else:
        names = [name.replace('%s', branch) for path, name in CALLED.items() if path in active]
    return names + (['cla'] if cla and CLA in active else [])


def ruleset_of(rulesets, refs):
    for ruleset in rulesets:
        if set(refs) & set(ruleset.get('conditions', {}).get('ref_name', {}).get('include', [])):
            return ruleset
    return None


def rule_faults(branch, ruleset, kinds, merge=None, checks=None):
    if not ruleset or ruleset.get('enforcement') != 'active':
        return ['no active ruleset protects the branch %s' % branch]
    rules = {rule['type']: rule.get('parameters') or {} for rule in ruleset.get('rules', [])}
    found = ['the ruleset of %s has no rule %s' % (branch, kind) for kind in kinds if kind not in rules]
    methods = rules.get('pull_request', {}).get('allowed_merge_methods')
    if merge and 'pull_request' in rules and methods != [merge]:
        found.append('the ruleset of %s allows the merge methods %s, and only %s is allowed'
                     % (branch, ' '.join(methods or []), merge))
    if checks is not None and 'required_status_checks' in rules:
        asks = rules['required_status_checks']
        if asks.get(STRICT, False) != (merge == 'rebase'):
            found.append((MOVED if merge == 'rebase' else BLOCKED) % (branch, STRICT))
        asked = sorted(one['context'] for one in asks.get('required_status_checks', []))
        found += ['the ruleset of %s does not ask for the check %s' % (branch, name) for name in sorted(checks)
                  if name not in asked]
        found += ['the ruleset of %s asks for the check %s, which no active workflow gives' % (branch, name)
                  for name in asked if name not in checks]
    return found


def faults(root, settings, answers=None):
    branches, cla = branches_of(settings), (root / 'cla.md').is_file()
    repo = ask(root, 'repos/{owner}/{repo}', answers)
    if repo is None:
        return ['gh api cannot read the repository: log in with gh auth login'], []
    found, unread = [], []
    if repo.get('default_branch') != branches['release']:
        found.append('the default branch is %s, and it must be %s' % (repo.get('default_branch'), branches['release']))
    for key, value in SETTINGS.items():
        if key not in repo:
            unread.append(key)
        elif repo[key] != value:
            found.append('the setting %s is %s, and it must be %s' % (key, json.dumps(repo[key]), json.dumps(value)))
    flows = ask(root, 'repos/{owner}/{repo}/actions/workflows', answers)
    active = {flow['path'] for flow in (flows or {}).get('workflows', []) if flow.get('state') == 'active'}
    rulesets = [ask(root, 'repos/{owner}/{repo}/rulesets/%d' % one['id'], answers)
                for one in ask(root, 'repos/{owner}/{repo}/rulesets', answers) or []]
    rulesets = [ruleset for ruleset in rulesets if ruleset]
    for branch in dict.fromkeys(branches.values()):
        refs = ['refs/heads/' + branch] + ['~DEFAULT_BRANCH'] * (branch == branches['release'])
        rebased = branch == branches['work']
        kinds = PROTECTS + ('required_linear_history',) * rebased + ('pull_request', 'required_status_checks')
        found += rule_faults(branch, ruleset_of(rulesets, refs), kinds, 'rebase' if rebased else 'merge',
                             checks_of(root, active, cla, branch))
    if cla:
        found += rule_faults(SIGNATURES, ruleset_of(rulesets, ['refs/heads/' + SIGNATURES]), PROTECTS)
    reporting = ask(root, 'repos/{owner}/{repo}/private-vulnerability-reporting', answers)
    if reporting is None:
        unread.append('private-vulnerability-reporting')
    elif not reporting.get('enabled'):
        found.append('the private reports of vulnerabilities are off, and the section Security of readme.md needs them')
    return found, unread


def main():
    args = arguments('--answers')
    answers = json.loads(Path(args.answers).read_text(encoding='utf-8')) if args.answers else None
    found, unread = faults(args.root, config_of(args.root), answers)
    for name in unread:
        print('not read with this token: %s' % name)
    report(found, 1, 'repositories')
