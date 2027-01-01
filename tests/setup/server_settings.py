# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""server_settings: `check --remote` finds each setting of the repository on
GitHub that differs from the one that the rules need, and no other.

A file gives the answers of GitHub, so no request leaves the machine.

right_answers  What GitHub says of a repository with the right settings. The
             repository of the tools has checks of its own.
FORMS        A package of the project or of 1 of its parts gives it releases, so
             it has 2 branches. With no package it has only 1.
wrong_rows     1 change of these answers each, and the words that the check must
               say. Each method of a merge that the rule does not state is
               wrong. The rule makes each one, and reads each result.
             A workflow that is off gives no check to each branch, so 2 branches
             are 2 faults.
strict_rows  A branch that changes merge into by rebase is strict. A branch that
             gets merge commits cannot be strict, or no release could merge.
unread_rows    A token of a run cannot read each setting. The check then names
               it, and that is no fault.
"""
import copy
import json

from projects.claims import claim
from projects.put_files import put_text
from projects.small_projects import PACKAGE, draw_project
from projects.toml_text import toml_text
from setup.drawn_messages import table_rules

TOOL, KNOWN = 'checks/project/github_settings.py', 'core/settings.py'
FOUND, UNREAD = 'the check finds %s', 'a setting that nobody can read is no fault'
TOLD = 'the check says which setting it did not read'
RIGHT = {'allow_squash_merge': False, 'allow_rebase_merge': True, 'allow_merge_commit': True,
         'delete_branch_on_merge': True, 'merge_commit_title': 'PR_TITLE', 'merge_commit_message': 'BLANK'}
KINDS = ('deletion', 'non_fast_forward', 'required_linear_history', 'pull_request', 'required_status_checks')
WRONG = ('the first branch', 'private reports', 'the branch of the signatures', 'a ruleset that is off',
         'a merge method too many', 'a lost check', 'a check too many', 'a workflow that is off')
STRICT, LOOSE, CLOSED = ('strict_required_status_checks_policy', 'a branch of changes that is not strict',
                         'a branch of merge commits that is strict')
RIGHT_PASSES, ONE = 'the right settings are no fault for a project with %s', '1 wrong setting is 1 fault'
FORMS = WHOLE, PART, NONE = 'a package', 'a package of a part', 'no package'
CLAIMS = (*(FOUND % one for one in (*RIGHT, *WRONG, LOOSE, CLOSED)),
          *(FOUND % ('a lost rule ' + one) for one in KINDS), UNREAD, TOLD,
          *(RIGHT_PASSES % one for one in FORMS), ONE)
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
    'each project has releases': (
        KNOWN, 'return named if released else', 'return named if True else', RIGHT_PASSES % NONE),
    'a package of a part gives no releases': (
        KNOWN, "for table in (config, *config.get('parts', {}).values())", 'for table in (config,)',
        RIGHT_PASSES % PART),
    'a branch of changes can move after the last run': (
        TOOL, "if asks.get(STRICT, False) != (merge == 'rebase'):", "if asks.get(STRICT, False) and merge != 'rebase':",
        FOUND % LOOSE),
    'a branch of merge commits can be closed for each release': (
        TOOL, "if asks.get(STRICT, False) != (merge == 'rebase'):",
        "if merge == 'rebase' and not asks.get(STRICT, False):",
        FOUND % CLOSED),
    'the only branch gets a merge commit': (
        TOOL, "rebased = branch == branches['work']", "rebased = branch != branches['release']", RIGHT_PASSES % NONE),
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
                   'parameters': {STRICT: merge == 'rebase',
                                  'required_status_checks': [{'context': one} for one in checks]}}]
    return {'id': number, 'enforcement': 'active', 'conditions': {'ref_name': {'include': ['refs/heads/' + branch]}},
            'rules': rules}


def right_answers(draw, branches, own=None):
    kinds, flows = ('deletion', 'non_fast_forward'), ['ci', 'pull_request', 'cla', 'release', 'warm']
    names = {side: own or ['ci / check (%s)' % branch, 'pull_request / description', 'cla']
             for side, branch in branches.items()}
    rows = {branches['release']: ruleset(2, branches['release'], kinds, 'merge', draw.order(names['release']))}
    rows[branches['work']] = ruleset(1, branches['work'], (*kinds, 'required_linear_history'), 'rebase',
                                     draw.order(names['work']))
    sets = [*rows.values(), ruleset(3, CLA, kinds)]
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


def strict_rows(answers, branches):
    sides = [('release', CLOSED, 2, 'asks for a pull request that holds its last commit')] * (
        branches['work'] != branches['release'])
    for side, what, number, words in [*sides, ('work', LOOSE, 1, 'lets a pull request merge after the branch moved')]:
        given = changed(answers, '%s/rulesets/%d' % (REPO, number), lambda one, what=what: one['rules'][-1][
            'parameters'].update({STRICT: what == CLOSED}))
        yield what, given, 'the ruleset of %s %s' % (branches[side], words)


def wrong_rows(draw, answers, branches):
    rows = [(key, changed(answers, REPO, lambda one, key=key, value=value: one.update(
        {key: OTHER.get(key, not value)})), 'the setting %s is' % key) for key, value in RIGHT.items()]
    rows.append(('the first branch', changed(answers, REPO, lambda one: one.update(default_branch=draw.word())),
                 'the default branch is'))
    rows.append(('private reports', changed(answers, REPO + '/private-vulnerability-reporting', lambda one: one.update(
        enabled=False)), 'the private reports of vulnerabilities are off'))
    rows.append(('the branch of the signatures', changed(answers, REPO + '/rulesets', lambda one: one.remove(
        {'id': 3})), 'protects the branch ' + CLA))
    branch, number = draw.pick({branches['release']: 2, branches['work']: 1}.items())
    path = '%s/rulesets/%d' % (REPO, number)
    checks = next(one for one in answers[path]['rules'] if one['type'] == 'required_status_checks')
    at = answers[path]['rules'].index(checks)
    lost = draw.pick(checks['parameters']['required_status_checks'])
    more = draw.word()
    right = answers[path]['rules'][at - 1]['parameters']['allowed_merge_methods']
    method = draw.pick([one for one in ('merge', 'rebase', 'squash') if one not in right])

    def asked(one):
        return one['rules'][at]['parameters']['required_status_checks']
    rows.append(('a ruleset that is off', changed(answers, path, lambda one: one.update(enforcement='disabled')),
                 'no active ruleset protects the branch ' + branch))
    rows.append(('a merge method too many', changed(answers, path, lambda one: one['rules'][at - 1]['parameters'][
        'allowed_merge_methods'].append(method)), 'the ruleset of %s allows the merge methods' % branch))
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
    return [*rows, *strict_rows(answers, branches)]


def answered_by(world, root, answers):
    put_text(root / 'answers.json', json.dumps(answers))
    return world.run(root, 'github_settings', '--answers', str(root / 'answers.json'))


def stated(draw, form):
    package = {'run': []}
    part = {'name': draw.word(), 'folder': draw.word(), 'uses': [], 'third_party': [], 'package': package}
    return toml_text({WHOLE: {'package': package}, PART: {'parts': {draw.word(): part}}, NONE: {}}[form])


def judged(draw, world, root, answers, branches):
    rows, wrong = draw.order(wrong_rows(draw, answers, branches)), []
    for what, given, words in rows:
        said = answered_by(world, root, given)
        if not said.status or words not in said.text:
            wrong.append('%s: %s' % (FOUND % what, said.text))
        elif 'faults: %d' % (len({*branches.values()}) if what == WRONG[-1] else 1) not in said.lines():
            wrong.append('%s: %s: %s' % (ONE, what, said.text))
    key = draw.pick(RIGHT)
    given = copy.deepcopy(answers)
    del given[REPO][key], given[REPO + '/private-vulnerability-reporting']
    said = answered_by(world, root, given)
    wrong += ['%s: %s' % (UNREAD, said.text)] if said.status else []
    wrong += ['%s: not %s: %s' % (TOLD, one, said.text) for one in (
        key, 'private-vulnerability-reporting') if 'not read with this token: ' + one not in said.lines()]
    claim(not wrong, *wrong)
    return [what for what, *_ in rows]


def holds(draw, world):
    named, root = table_rules(world, 'branches'), world.folder('project', draw_project(draw, languages=('python',)))
    put_text(root / 'cla.md', '# The agreement\n')
    answered = []
    for form in draw.order(FORMS):
        put_text(root / PACKAGE, stated(draw, form))
        branches = dict.fromkeys(named, named['release']) if form == NONE else named
        answers = right_answers(draw, branches)
        said = answered_by(world, root, answers)
        claim(said.status == 0, '%s: %s' % (RIGHT_PASSES % form, said.text))
        answered.append((form, judged(draw, world, root, answers, branches) if form != PART else []))
    return repr(answered)
