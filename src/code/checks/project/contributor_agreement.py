# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""contributor_agreement decides if the author of a pull request has signed
cla.md, and keeps the list of the signatures.

The workflow cla runs it from the default branch, with the right to write. So
it reads a pull request as data, and never runs code of it.

DEMAND      check never runs it.
call        Each answer that is no success stops the run. A caller names the
            statuses that are a true answer for it, as 404 for a list that
            nobody has made.
decide      Only the author signs, with 1 exact sentence. The words of another
            person do not count.
record      GitHub refuses a write if another run wrote first. So it reads the
            list again, and tries again.
signatures  An account is known by its number, since a login can change its
            owner. A changed cla.md has a new digest, so each author signs it
            again.
pulls       GitHub does not name the pull request of a fork in the event. The
            commit finds it.
"""
import base64
import datetime
import hashlib
import json
import os
import urllib.error
import urllib.parse
import urllib.request

from core.arguments import read_options
from core.report import die

DEMAND = 'it is a command, and it writes to the repository on GitHub'
SENTENCE = 'I have read cla.md and I sign it.'
BRANCH, RECORD, PAGE, TRIES = 'cla-signatures', 'signatures.json', 100, 3
ASK = '''Thank you for this pull request.
Before we can merge it, @%s must sign the agreement cla.md at the root of this repository.
The agreement is a licence. You keep the copyright of your work.
The holder can also sell the project under different terms, and these terms can include your contribution.
Read cla.md before you sign it.
To sign it, write a comment that contains only this sentence:

    %s
'''


def decide(author, signed, by=None, said=None):
    if author in signed:
        return 'nothing', True, '%s has signed cla.md' % author
    if by == author and said is not None and said.strip() == SENTENCE:
        return 'record', True, '%s signs cla.md' % author
    return 'ask', False, '%s has not signed cla.md' % author


def call(method, path, body=None, empty=()):
    request = urllib.request.Request(
        '%s/repos/%s%s' % (os.environ.get('GITHUB_API_URL', 'https://api.github.com'), os.environ['GITHUB_REPOSITORY'],
                           path), method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={'Authorization': 'Bearer ' + os.environ['GITHUB_TOKEN'],
                 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'})
    try:
        with urllib.request.urlopen(request) as answer:
            return json.loads(answer.read() or b'null')
    except urllib.error.HTTPError as wrong:
        if wrong.code in empty:
            return None
        die('%s %s answered %d: %s' % (method, path, wrong.code, wrong.read().decode('utf-8', 'replace')))


def need_made(path, body):
    if call('POST', path, body) is None:
        die('POST %s made nothing' % path)


def agreement():
    with open('cla.md', 'rb') as text:
        return hashlib.sha256(text.read()).hexdigest()


def signatures():
    found = call('GET', '/contents/%s?ref=%s' % (RECORD, BRANCH), empty=(404,))
    if found is None:
        return [], None
    return json.loads(base64.b64decode(found['content'])), found['sha']


def record(user, digest, number):
    if call('GET', '/git/ref/heads/%s' % BRANCH, empty=(404,)) is None:
        default = call('GET', '')['default_branch']
        tip = call('GET', '/git/ref/heads/%s' % default)['object']['sha']
        need_made('/git/refs', {'ref': 'refs/heads/' + BRANCH, 'sha': tip})
    item = {'name': user['login'], 'id': user['id'], 'cla': digest, 'day': datetime.date.today().isoformat(),
            'pull_request': number}
    for _ in range(TRIES):
        signed, version = signatures()
        body = {'message': 'docs: record the agreement of %s' % user['login'], 'branch': BRANCH,
                'content': base64.b64encode((json.dumps(signed + [item], indent=2) + '\n').encode()).decode()}
        if version:
            body['sha'] = version
        if call('PUT', '/contents/' + RECORD, body, (404, 409)) is not None:
            return
    die('%s changed %d times during the record: run the workflow cla again' % (RECORD, TRIES))


def asked(number, question):
    page = 1
    while True:
        comments = call('GET', '/issues/%d/comments?per_page=%d&page=%d' % (number, PAGE, page))
        if any(question in one['body'] for one in comments):
            return True
        if len(comments) < PAGE:
            return False
        page += 1


def pulls(event):
    if 'issue' in event:
        return [call('GET', '/pulls/%d' % event['issue']['number'])]
    run = event['workflow_run']
    head = '%s:%s' % (run['head_repository']['owner']['login'], run['head_branch'])
    found = call('GET', '/pulls?state=open&per_page=%d&head=%s' % (PAGE, urllib.parse.quote(head)))
    return [pull for pull in found if pull['head']['sha'] == run['head_sha']]


def settle_pull(pull, comment, digest, signed):
    user, number, tip = pull['user'], pull['number'], pull['head']['sha']
    names = [user['login']] if any(one.get('id') == user['id'] and one.get('cla') == digest for one in signed) else []
    what, passes, why = decide(user['login'], names, comment.get('user', {}).get('login'), comment.get('body'))
    if what == 'record':
        record(user, digest, number)
    question = ASK % (user['login'], SENTENCE)
    if what == 'ask' and not asked(number, question):
        need_made('/issues/%d/comments' % number, {'body': question})
    need_made('/statuses/' + tip, {'state': 'success' if passes else 'failure', 'context': 'cla', 'description': why})
    print('#%d: %s' % (number, why))


def decided(words):
    if len(words) not in (2, 4):
        die('usage: contributor_agreement.py --decide <author> <signed> [<by> <said>]')
    what, passes, why = decide(words[0], [name for name in words[1].split(',') if name], *words[2:])
    print('%s, %s: %s' % (what, 'passes' if passes else 'fails', why))


def main():
    words = read_options([('--decide', {'nargs': '+'})]).decide
    if words:
        return decided(words)
    event = json.load(open(os.environ['GITHUB_EVENT_PATH'], encoding='utf-8'))
    found = pulls(event)
    if not found:
        print('no open pull request has this commit')
    digest = agreement()
    signed, _ = signatures()
    for pull in found:
        settle_pull(pull, event.get('comment', {}), digest, signed)
