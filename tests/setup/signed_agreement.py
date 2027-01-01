# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""signed_agreement: only an author who signed cla.md passes, and each one who
signed does.

The rule is a small GitHub on this machine: a program that answers the requests
of `cla` and keeps what it gets. Nothing leaves the machine. Each row of ROWS is
1 pull request, and the events come in a drawn order. After each event, the last
status of the commit must be the one of the row.

ROWS     What the list of the signatures has of the author, what is said in the
         comments, by whom, and if the pull request then passes.
          other id   The login has a new owner, and the old one signed.
          other name The author changed the login after the signature.
          old text   cla.md changed after the signature.
AGAIN    An event can come more than 1 time, and the question only 1 time. Some
         pull requests have more comments than 1 page of GitHub.
judged   The first run has no list and no branch for it. The second one has both.
races    Another run writes the list between the read and the write. Then GitHub
         refuses the write, and both signatures must stay. If no row signs, no
         run writes, so no other run comes between.
settled  The rule tells each wrong row, since a fault can break more than 1.
Hub      The answers. It refuses a write with the version of an older list.
aimed    A planted fault runs only the rows of its claim, and 1 row with a
         signature, so that the list has its branch.
stopped  The list changes before each write. Then the run is red and says why, and
         nobody passes.
broken   GitHub answers with an error to a request whose answer can be empty. An
         author who signed must not get the answer of one who did not.
refused  GitHub answers 404 to 1 kind of request, as it does for a token with
         too few rights. The run is red, since that request made nothing.
"""
import base64
import contextlib
import hashlib
import http.server
import json
import threading
import urllib.parse

from projects.claims import claim
from projects.put_files import put_data, put_text, send_data

TOOL = 'checks/project/contributor_agreement.py'
SIGNED, NEW_OWNER = 'only an author who signed passes', 'a signature is of an account'
OLD_TEXT = 'a signature is of 1 text'
PART, OTHER, ONCE = 'only the whole sentence signs', 'only the author signs', 'the question comes 1 time'
ENDS, LIST = 'each event gets its answer', 'the list keeps each signature'
PASSES, SIGNS = 'each author who signed passes', 'the sentence signs'
COMMIT, BRANCH = 'only the commit of the event gets a status', 'the list has a branch of its own'
BUSY, BROKEN = 'a list that changes at each try ends red', 'an error of the server ends red'
LOST = 'a request that GitHub refuses ends red'
CLAIMS = SIGNED, NEW_OWNER, OLD_TEXT, PART, OTHER, ONCE, ENDS, LIST, PASSES, SIGNS, COMMIT, BRANCH, BUSY, BROKEN, LOST
MANY = 50
FAULTS = {
    'the words of another person sign': (
        TOOL, 'if by == author and said is not None', 'if said is not None', OTHER),
    'the sentence can be a part of a comment': (TOOL, 'said.strip() == SENTENCE', 'SENTENCE in said', PART),
    'a signature of an older text counts': (TOOL, " and one.get('cla') == digest", '', OLD_TEXT),
    'a login is an account': (TOOL, "one.get('id') == user['id']", "one.get('name') == user['login']", NEW_OWNER),
    'only the first page of the comments is read': (TOOL, 'if len(comments) < PAGE:', 'if True:', ONCE),
    'a list that changed ends the record': (TOOL, '(404, 409)', '(404,)', ENDS),
    'the list keeps only the new signature': (TOOL, 'signed + [item]', '[item]', LIST),
    'each open pull request of a branch counts': (
        TOOL, "if pull['head']['sha'] == run['head_sha']", 'if pull', COMMIT),
    'nobody makes the branch of the list': (
        TOOL, "if call('GET', '/git/ref/heads/%s' % BRANCH, empty=(404,)) is None:", 'if False:', BRANCH),
    'a list that never rests is no fault': (
        TOOL, "die('%s changed %d times during the record", "print('%s changed %d times during the record", BUSY),
    'each error of the server is an empty answer': (TOOL, 'if wrong.code in empty:', 'if True:', BROKEN),
    'a request that made nothing is no fault': (
        TOOL, "if call('POST', path, body) is None:", "if call('POST', path, body, (404,)) is False:", LOST),
    'an author who did not sign passes': (TOOL, "'success' if passes else 'failure'", "'success'", SIGNED)}
SENTENCE = 'I have read cla.md and I sign it.'
ROWS = (
    ('nothing', None, None, False, SIGNED), ('signed', None, None, True, PASSES),
    ('other id', None, None, False, NEW_OWNER), ('other name', None, None, True, NEW_OWNER),
    ('old text', None, None, False, OLD_TEXT), ('nothing', 'author', '%s', True, SIGNS),
    ('nothing', 'author', '  %s\r\n', True, SIGNS),
    ('old text', 'author', '%s', True, SIGNS), ('nothing', 'author', 'No. %s', False, PART),
    ('nothing', 'other', '%s', False, OTHER), ('signed', 'other', 'Good work.', True, OTHER))
AGAIN, PAGE, RECORD = 2, 100, '/contents/signatures.json'
REQUESTS = (('POST', '/git/refs', '%s'), ('POST', '/issues/', 'No.'), ('POST', '/statuses/', 'No.'),
            ('GET', '/pulls', 'No.'), ('GET', '/issues/', 'No.'))


class Hub(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, signed, races):
        super().__init__(('127.0.0.1', 0), Answers)
        self.signed, self.races, self.branch = signed, races, bool(signed)
        self.pulls, self.comments, self.states = {}, {}, {}
        self.wrong, self.broken, self.refused = [], None, None

    def version(self):
        return hashlib.sha256(json.dumps(self.signed).encode()).hexdigest()

    def read(self, path, asked):
        if self.broken and path.startswith(self.broken):
            return 500, {'message': 'broken'}
        if path == RECORD:
            return (200, {'content': base64.b64encode(json.dumps(self.signed).encode()).decode(),
                          'sha': self.version()}) if self.signed else (404, {})
        if path.startswith('/git/ref/heads/'):
            known = path.endswith('/main') or self.branch
            return (200, {'object': {'sha': 'f' * 40}}) if known else (404, {})
        if path == '/pulls':
            return 200, [pull for pull in self.pulls.values() if pull['from'] == asked['head'][0]]
        if path.startswith('/issues/'):
            size, page = int(asked['per_page'][0]), int(asked['page'][0])
            return 200, self.comments[int(path.split('/')[2])][size * (page - 1):size * page]
        return 200, self.pulls[int(path.split('/')[2])] if path else {'default_branch': 'main'}

    def write(self, path, body):
        if path == RECORD:
            if self.races:
                self.signed.append(self.races.pop())
            if body.get('sha') != (self.version() if self.signed else None):
                return 409, {}
            self.signed = json.loads(base64.b64decode(body['content']))
        elif path == '/git/refs':
            self.branch = True
        elif path.startswith('/issues/'):
            self.comments[int(path.split('/')[2])].append({'body': body['body']})
        elif path.startswith('/statuses/'):
            self.states.setdefault(path.split('/')[2], []).append(body['state'])
        else:
            self.wrong.append(path)
        return 201, {}


class Answers(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def answer(self):
        parts = urllib.parse.urlsplit(self.path)
        path, size = parts.path.removeprefix('/repos/someone/work'), int(self.headers.get('Content-Length') or 0)
        body, denied = self.rfile.read(size), self.server.refused
        if denied and self.command == denied[0] and path.startswith(denied[1]):
            code, said = 404, {}
        else:
            code, said = self.server.write(path, json.loads(body)) if size else self.server.read(
                path, urllib.parse.parse_qs(parts.query))
        data = json.dumps(said).encode()
        self.send_response(code)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        send_data(self.wfile, data)

    do_GET = do_POST = do_PUT = answer


def signature(name, number, digest):
    return {'name': name, 'id': number, 'cla': digest, 'day': '2026-01-01', 'pull_request': 1}


def signatures_of(rows, people, digest):
    old = hashlib.sha256(b'an older text').hexdigest()
    forms = {'signed': lambda name, number: (name, number, digest),
             'old text': lambda name, number: (name, number, old),
             'other id': lambda name, number: (name, number + 5000, digest),
             'other name': lambda name, number: (name + '-old', number, digest)}
    return [signature(*forms[row[0]](*person)) for row, person in zip(rows, people) if row[0] in forms]


def event_of(draw, hub, row, pull):
    _, by, said, *_ = row
    if by is None:
        return {'workflow_run': {'head_repository': {'owner': {'login': pull['from'].partition(':')[0]}},
                                 'head_branch': pull['from'].partition(':')[2], 'head_sha': pull['head']['sha']}}
    comment = {'user': {'login': pull['user']['login'] if by == 'author' else draw.word()},
               'body': said.replace('%s', SENTENCE)}
    hub.comments[pull['number']].append(comment)
    return {'issue': {'number': pull['number'], 'pull_request': {}}, 'comment': comment}


def pulls_of(draw, hub, people):
    for at, (name, number) in enumerate(people):
        sha, branch = '%040x' % draw.number(), '%s:%s' % (name, draw.word())
        hub.pulls[at + 1] = {'number': at + 1, 'user': {'login': name, 'id': number}, 'head': {'sha': sha},
                             'from': branch}
        hub.comments[at + 1] = [{'body': 'Comment %d.' % one} for one in range(draw.pick((0, 3, PAGE, PAGE + 7)))]
    first = hub.pulls[1]
    hub.pulls[len(people) + 1] = {**first, 'number': len(people) + 1, 'head': {'sha': 'e' * 40}}
    hub.comments[len(people) + 1] = []


def asked_hub(world, root, hub, event):
    put_text(root / 'event.json', json.dumps(event))
    return world.run(root, 'cla', more={
        'GITHUB_API_URL': 'http://127.0.0.1:%d' % hub.server_port, 'GITHUB_REPOSITORY': 'someone/work',
        'GITHUB_TOKEN': 'none', 'GITHUB_EVENT_PATH': str(root / 'event.json'), 'NO_PROXY': '127.0.0.1'})


def settled(world, root, hub, event, row, pull):
    said = asked_hub(world, root, hub, event)
    if said.status:
        return ['%s: the row %s ends with %d: %s' % (ENDS, row, said.status, said.text)]
    state, wanted = hub.states.get(pull['head']['sha'], ['no status'])[-1], 'success' if row[3] else 'failure'
    wrong = ['%s: the row %s gets %s, and not %s' % (row[4], row, state, wanted)] if state != wanted else []
    asked = sum('must sign the agreement' in one['body'] for one in hub.comments[pull['number']])
    return wrong + (['%s: the row %s has it %d times' % (ONCE, row, asked)] if asked > 1 or not asked and not row[3]
                    else [])


def unknown_commit(world, root, hub):
    before = json.dumps([hub.states, hub.comments])
    event = {'workflow_run': {'head_repository': {'owner': {'login': 'nobody'}}, 'head_branch': 'gone',
                              'head_sha': 'a' * 40}}
    said = asked_hub(world, root, hub, event)
    if said.status or json.dumps([hub.states, hub.comments]) != before:
        return ['%s: a commit with no pull request ends with %d: %s' % (COMMIT, said.status, said.text)]
    return []


@contextlib.contextmanager
def served(hub):
    threading.Thread(target=hub.serve_forever, daemon=True).start()
    try:
        yield hub
    finally:
        hub.shutdown()
        hub.server_close()


def stopped(draw, world, root):
    row = next(row for row in ROWS if row[1] == 'author' and row[3])
    with served(Hub([], [signature(draw.word(), 9000 + at, 'none') for at in range(MANY)])) as hub:
        pulls_of(draw, hub, [(draw.word().replace('_', '-'), 100)])
        said = asked_hub(world, root, hub, event_of(draw, hub, row, hub.pulls[1]))
        claim(said.status and 'run the workflow cla again' in said.text and not hub.states,
              '%s: it ends with %d and gives %s: %s' % (BUSY, said.status, hub.states, said.text))


def broken(draw, world, root):
    digest, person = hashlib.sha256((root / 'cla.md').read_bytes()).hexdigest(), (draw.word().replace('_', '-'), 100)
    for path, signed, row in ((RECORD, [signature(*person, digest)], ('signed', None, None)),
                              ('/git/ref/', [], ('nothing', 'author', '%s'))):
        with served(Hub(signed, [])) as hub:
            pulls_of(draw, hub, [person])
            hub.broken = path
            said = asked_hub(world, root, hub, event_of(draw, hub, row, hub.pulls[1]))
            claim(said.status and 'answered 500' in said.text and not hub.states, (
                '%s: %s: it ends with %d and gives %s: %s' % (BROKEN, path, said.status, hub.states, said.text)))


def refused(draw, world, root):
    for method, path, words in REQUESTS:
        with served(Hub([], [])) as hub:
            pulls_of(draw, hub, [(draw.word().replace('_', '-'), 100)])
            hub.refused = method, path
            said = asked_hub(world, root, hub, event_of(draw, hub, ('nothing', 'author', words), hub.pulls[1]))
            claim(said.status and 'answered 404' in said.text, '%s: %s %s ends with %d: %s' % (
                LOST, method, path, said.status, said.text))


def judged(draw, world, root, rows, old, races):
    digest = hashlib.sha256((root / 'cla.md').read_bytes()).hexdigest()
    people, wrong = [(draw.word().replace('_', '-'), 100 + at) for at in range(len(rows))], []
    signed = signatures_of(rows, people, digest) if old else []
    signs = any(row[1] == 'author' and row[3] for row in rows)
    races = [signature(draw.word(), 9000 + at, digest) for at in range(races if signs else 0)]
    with served(Hub(list(signed), list(races))) as hub:
        pulls_of(draw, hub, people)
        for at in draw.order(range(len(rows))):
            pull, silent = hub.pulls[at + 1], rows[at][:2] == ('nothing', None)
            if silent:
                hub.comments[at + 1] = [{'body': 'Comment %d.' % one} for one in range(PAGE + 7)]
            event = event_of(draw, hub, rows[at], pull)
            for _ in range(AGAIN if silent else 1):
                wrong += settled(world, root, hub, event, rows[at], pull)
        wrong += unknown_commit(world, root, hub)
        claim(not hub.wrong and hub.branch, '%s: cla writes to %s, or makes no branch' % (BRANCH, hub.wrong))
        wrong += [COMMIT + ': another one gets it'] * ('e' * 40 in hub.states)
        new = [(name, number) for (name, number), row in zip(people, rows) if row[3] and row[1] == 'author']
        found = sorted((one['name'], one['id'], one['cla']) for one in hub.signed)
        right = sorted([(one['name'], one['id'], one['cla']) for one in signed + races] + [(*one, digest)
            for one in new])
        wrong += ['%s: it has %s, and not %s' % (LIST, found, right)] if found != right else []
        claim(not wrong, *wrong)
    return people


def of_claim(rows, aimed):
    chosen = {ONCE: lambda row: row[1] is None and not row[3], COMMIT: lambda row: row[1] is None and not row[3],
              ENDS: lambda row: row[4] == SIGNS, LIST: lambda row: row[4] == SIGNS}.get(aimed,
              lambda row: row[4] == aimed)
    return [row for row in rows if not aimed or row[4] == PASSES or chosen(row)]


def holds(draw, world):
    root, rows = world.folder('project'), of_claim(draw.order(ROWS), world.aimed)
    put_data(root / 'cla.md', ('The agreement of %s.\n' % draw.word()).encode())
    first = [row for row in ROWS if row[2] == '%s' and row[0] == 'nothing' and row[3]]
    people = [rows]
    if world.aimed in ('', BRANCH):
        people.append(judged(draw, world, root, first, False, 0))
    if world.aimed not in (BRANCH, BUSY, BROKEN, LOST):
        people.append(judged(draw, world, root, rows, True, 2))
    if world.aimed in ('', BUSY):
        stopped(draw.inner('stopped'), world, root)
    if world.aimed in ('', BROKEN):
        broken(draw.inner('broken'), world, root)
    if world.aimed in ('', LOST):
        refused(draw.inner('refused'), world, root)
    return repr(people)
