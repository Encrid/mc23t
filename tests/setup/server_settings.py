# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""server_settings: `check --remote` finds each setting of the repository on
GitHub that differs from the one that the rules need, and no other.

A file gives the answers of GitHub, so no request leaves the machine.

right_answers  What GitHub says of a repository with the right settings. The
             repository of the tools has checks of its own.
wrong_rows     1 change of these answers each, and the words that the check must
               say. The rule makes each one, and reads each result.
             A workflow that is off gives no check to 2 branches, so it is 2.
unread_rows    A token of a run cannot read each setting. The check then names
               it, and that is no fault.
"""
import copy
import json
import tomllib

from projects.claims import claim
from projects.put_files import put_text
from projects.small_projects import draw_project

TOOL = 'checks/project/github_settings.py'
FOUND, UNREAD = 'the check finds %s', 'a setting that nobody can read is no fault'
TOLD = 'the check says which setting it did not read'
RIGHT = {'allow_squash_merge': False, 'allow_rebase_merge': True, 'allow_merge_commit': True,
         'delete_branch_on_merge': True, 'merge_commit_title': 'PR_TITLE', 'merge_commit_message': 'BLANK'}
KINDS = ('deletion', 'non_fast_forward', 'required_linear_history', 'pull_request', 'required_status_checks')
WRONG = ('the first branch', 'private reports', 'the branch of the signatures', 'a ruleset that is off',
         'a merge method too many', 'a lost check', 'a check too many', 'a workflow that is off')
RIGHT_PASSES, ONE = 'the right settings are no fault', '1 wrong setting is 1 fault'
CLAIMS = (*(FOUND % one for one in (*RIGHT, *WRONG)), *(FOUND % ('a lost rule ' + one) for one in KINDS), UNREAD, TOLD,
          RIGHT_PASSES, ONE)
FAULTS = {
    'a setting of the repository can have any value': (
        TOOL, 'elif repo[key] != value:', 'elif False:', FOUND % 'allow_squash_merge'),
    'any branch can be the first one': (
        TOOL, "if repo.get('default_branch') != branches['release']:", 'if False:', FOUND % 'the first branch'),
    'a ruleset that is off protects a branch': (
        TOOL, "if not ruleset or ruleset.get('enforcement') != 'active':", 'if not ruleset:',
        FOUND % 'a ruleset that is off'),
    'a ruleset needs no rule': (
        TOOL, 'for kind in kinds if kind not in rules]', 'for kind in ()]', FOUND % 'a lost rule deletion'),
    'a ruleset can allow each merge': (
        TOOL, "and methods != [merge]:", 'and False:', FOUND % 'a merge method too many'),
    'a check that nobody gives is no fault': (
        TOOL, 'for name in asked if name not in checks]', 'for name in ()]', FOUND % 'a check too many'),
    'a check that no ruleset asks for is no fault': (
        TOOL, "for name in sorted(checks)\n                  if name not in asked]", 'for name in ()]',
        FOUND % 'a lost check'),
    'a workflow that is off gives its check': (
        TOOL, "if flow.get('state') == 'active'}", 'if flow}', FOUND % 'a workflow that is off'),
    'the branch of the signatures needs no ruleset': (
        TOOL, '    if cla:\n        found +=', '    if False:\n        found +=',
        FOUND % 'the branch of the signatures'),
    'the private reports can be off': (
        TOOL, "elif not reporting.get('enabled'):", 'elif False:', FOUND % 'private reports'),
    'a setting that the token cannot read is a fault': (
        TOOL, '            unread.append(key)', "            found.append(key)",
        UNREAD),
    'nobody says that a setting was not read': (
        TOOL, "        print('not read with this token: %s' % name)", '        pass', TOLD)}
REPO = 'repos/{owner}/{repo}'
OTHER = {'merge_commit_title': 'MERGE_MESSAGE', 'merge_commit_message': 'PR_BODY'}
CLA = 'cla-signatures'


def ruleset(number, branch, kinds, merge=None, checks=()):
    rules = [{'type': kind} for kind in kinds]
    if merge:
        rules += [{'type': 'pull_request', 'parameters': {'allowed_merge_methods': [merge]}},
                  {'type': 'required_status_checks',
                   'parameters': {'required_status_checks': [{'context': one} for one in checks]}}]
    return {'id': number, 'enforcement': 'active', 'conditions': {'ref_name': {'include': ['refs/heads/' + branch]}},
            'rules': rules}


def right_answers(draw, branches, own=None):
    kinds, flows = ('deletion', 'non_fast_forward'), ['ci', 'pull_request', 'cla', 'release', 'warm']
    names = {side: own or ['ci / check (%s)' % branch, 'pull_request / description', 'cla']
             for side, branch in branches.items()}
    sets = [ruleset(1, branches['work'], (*kinds, 'required_linear_history'), 'rebase', draw.order(names['work'])),
            ruleset(2, branches['release'], kinds, 'merge', draw.order(names['release'])), ruleset(3, CLA, kinds)]
    return {REPO: {'default_branch': branches['release'], **RIGHT},
            REPO + '/actions/workflows': {'workflows': [
                {'path': '.github/workflows/%s.yml' % one, 'state': 'active'} for one in draw.order(flows)]},
            REPO + '/rulesets': [{'id': one['id']} for one in draw.order(sets)],
            REPO + '/private-vulnerability-reporting': {'enabled': True},
            **{'%s/rulesets/%d' % (REPO, one['id']): one for one in sets}}


def changed(answers, path, change):
    answers = copy.deepcopy(answers)
    if change(answers[path]) is not None:
        raise OSError('the change of %s gives a value' % path)
    return answers


def wrong_rows(draw, answers, branches):
    rows = [(key, changed(answers, REPO, lambda one, key=key, value=value: one.update(
        {key: OTHER.get(key, not value)})), 'the setting %s is' % key) for key, value in RIGHT.items()]
    rows.append(('the first branch', changed(answers, REPO, lambda one: one.update(default_branch=draw.word())),
                 'the default branch is'))
    rows.append(('private reports', changed(answers, REPO + '/private-vulnerability-reporting', lambda one: one.update(
        enabled=False)), 'the private reports of vulnerabilities are off'))
    rows.append(('the branch of the signatures', changed(answers, REPO + '/rulesets', lambda one: one.remove(
        {'id': 3})), 'protects the branch ' + CLA))
    number, branch = draw.pick(((1, branches['work']), (2, branches['release'])))
    path = '%s/rulesets/%d' % (REPO, number)
    checks = next(one for one in answers[path]['rules'] if one['type'] == 'required_status_checks')
    at = answers[path]['rules'].index(checks)
    lost = draw.pick(checks['parameters']['required_status_checks'])
    more = draw.word()

    def asked(one):
        return one['rules'][at]['parameters']['required_status_checks']
    rows.append(('a ruleset that is off', changed(answers, path, lambda one: one.update(enforcement='disabled')),
                 'no active ruleset protects the branch ' + branch))
    rows.append(('a merge method too many', changed(answers, path, lambda one: one['rules'][at - 1]['parameters'][
        'allowed_merge_methods'].append('squash')), 'the ruleset of %s allows the merge methods' % branch))
    rows.append(('a lost check', changed(answers, path, lambda one: asked(one).remove(lost)),
                 'does not ask for the check ' + lost['context']))
    rows.append(('a check too many', changed(answers, path, lambda one: asked(one).append({'context': more})),
                 'asks for the check %s, which no active workflow gives' % more))
    off = draw.pick(('ci', 'pull_request', 'cla'))
    rows.append(('a workflow that is off', changed(answers, REPO + '/actions/workflows', lambda one: next(
        flow for flow in one['workflows'] if flow['path'].endswith('/%s.yml' % off)).update(
            state='disabled_manually')), 'which no active workflow gives'))
    for rule in answers[path]['rules']:
        rows.append(('a lost rule ' + rule['type'], changed(answers, path, lambda one, rule=rule: one['rules'].remove(
            rule)), 'the ruleset of %s has no rule %s' % (branch, rule['type'])))
    return rows


def answered_by(world, root, answers):
    put_text(root / 'answers.json', json.dumps(answers))
    return world.run(root, 'github_settings', '--answers', str(root / 'answers.json'))


def holds(draw, world):
    text = (world.tools.home / 'src' / 'code' / 'toolchain.toml').read_text(encoding='utf-8')
    branches, wrong = tomllib.loads(text)['branches'], []
    root = world.folder('project', draw_project(draw, languages=('python',)))
    put_text(root / 'cla.md', '# The agreement\n')
    answers = right_answers(draw, branches)
    said = answered_by(world, root, answers)
    claim(said.status == 0, '%s: %s' % (RIGHT_PASSES, said.text))
    rows = draw.order(wrong_rows(draw, answers, branches))
    for what, given, words in rows:
        said = answered_by(world, root, given)
        if not said.status or words not in said.text:
            wrong.append('%s: %s' % (FOUND % what, said.text))
        elif 'faults: %d' % (1 + (what == WRONG[-1])) not in said.lines():
            wrong.append('%s: %s: %s' % (ONE, what, said.text))
    key = draw.pick(RIGHT)
    given = copy.deepcopy(answers)
    del given[REPO][key], given[REPO + '/private-vulnerability-reporting']
    said = answered_by(world, root, given)
    wrong += ['%s: %s' % (UNREAD, said.text)] if said.status else []
    wrong += ['%s: not %s: %s' % (TOLD, one, said.text) for one in (
        key, 'private-vulnerability-reporting') if 'not read with this token: ' + one not in said.lines()]
    claim(not wrong, *wrong)
    return repr([what for what, *_ in rows])
