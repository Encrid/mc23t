# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""whole_release: a release holds only what its tag names and what passed on each
target, with its notes and its digests.

The rule runs the steps of release.yml for 2 drawn projects: 1 with parts, and 1
with none. Each job gets only what the job before it uploads. The program `gh`
is a stand-in that writes down what it gets, so nothing leaves the machine.

job_faults  A job starts only after the ones that it needs. The job that
            publishes has no copy of the repository, since only it can write.
packed_of   The jobs make 1 package for each target, with the command that the
            step names.
zip_faults  The release holds the bytes of these packages. A tag of a part gives
            the zip of that part with all targets, and nothing of another part.
            A target with no package stops the release.
tag_faults  Only a tag with a text, on a merge in the branch of the releases,
            makes a release. The shell of the step decides that, so Windows
            does not prove it.
            The merge has the words of the tag in its message. Without a text
            in the tag, git shows that message, and it looks right.
sent_faults What `gh` gets: the tag, the title, the notes of the tag, the zips
            and their digests. Also only on Linux.
aimed       A planted fault runs only the project with parts, and only the steps
            of its claim. A fault of a tag needs no package.
JOINED      The claims of the steps after the packages. A planted fault of one of
            them gets small zips that the rule writes, since only a compiler
            takes time there. A true run gives these steps the real packages.
"""
import hashlib
import json
import platform
import shutil
import tomllib
import zipfile
from pathlib import Path

from building.drawn_package import NOTE, summed, written_zip
from projects.claims import claim
from projects.drawn_repository import committed, configured, pointed, repository, tagged
from projects.put_files import put_data, put_folder, put_text
from projects.small_projects import draw_project, proof_of
from projects.toml_text import toml_text
from setup.workflow_files import LINUX, READABLE, SAID, Job, workflow_read

FLOW = '../../.github/workflows/release.yml'
TARGETS, BYTES = 'each target gives 1 package', 'the release has the bytes of the packages'
NEED, WRITER = 'the last job needs the job %s', 'only the last job can write, and it has no code of the project'
GREEN, LOST = 'each job runs only after a green one', 'a release with a lost package is red'
STEPS, NOTES = 'each step of a good release is green', 'the release has the notes of its tag'
SUMS, TITLE = 'the release has the digests of its zips', 'the release has its title'
NO_TAG = 'no release comes of %s'
NEEDS = ('verify', 'jobs', 'pack', 'join')
TAGS = ('a tag that is only a name', 'a tag on another branch', 'a tag on no merge',
        'a tag with another name in its text', 'a tag with no notes')
VERSION = 'each package has the version of its tag'
RIGHT_TAG, TAG = 'a right tag makes a release', 'the release has its tag'
CLAIMS = (TARGETS, BYTES, *(NEED % one for one in NEEDS), WRITER, GREEN, LOST, STEPS, NOTES, SUMS, TITLE,
          *(NO_TAG % one for one in TAGS), RIGHT_TAG, TAG, VERSION, *READABLE)
TAGGED = [NO_TAG % one for one in TAGS]
JOINED, SAYS = (LOST, BYTES, NOTES, SUMS, TITLE), 'package %s\ntarget %s\nversion %s\n'
SHELL = {
    'a tag with no text of its own makes a release': (
        FLOW, 'if [ "$(git cat-file -t "refs/tags/$TAG")" != tag ]', 'if false', NO_TAG % 'a tag that is only a name'),
    'a tag on another branch makes a release': (
        FLOW, 'if ! git merge-base --is-ancestor "$commit" origin/main', 'if false',
        NO_TAG % 'a tag on another branch'),
    'a tag on a single commit makes a release': (
        FLOW, 'if [ "$(git rev-list --parents -n 1 "$commit" | wc -w)" -lt 3 ]', 'if false',
        NO_TAG % 'a tag on no merge'),
    'a tag with another name in its text makes a release': (
        FLOW, """if [ "$(git tag -l --format='%(contents:subject)' "$TAG")" != "$TAG" ]""", 'if false',
        NO_TAG % 'a tag with another name in its text'),
    'a release needs no notes': (
        FLOW, """if [ -z "$(git tag -l --format='%(contents:body)' "$TAG" | tr -d '[:space:]')" ]""", 'if false',
        NO_TAG % 'a tag with no notes'),
    'the release has no notes': (FLOW, '--notes-file release/notes.txt ', '', NOTES),
    'the release has no digests': (
        FLOW, 'release/*.zip release/sha256.txt\n', 'release/*.zip\n', SUMS),
    'a release of a part is the latest one': (
        FLOW, 'echo false > latest.txt', 'echo true > latest.txt', TITLE)}
FAULTS = {
    'the packages need no test': (
        FLOW, '  jobs:\n    needs: verify\n', '  jobs:\n', NEED % 'verify'),
    'a release needs no package of each target': (
        FLOW, '  join:\n    needs: pack\n', '  join:\n    needs: jobs\n', NEED % 'pack'),
    'a red job lets the release go on': (
        FLOW, '  join:\n    needs: pack\n', '  join:\n    needs: pack\n    if: always()\n',
        GREEN),
    'each package is for the machine that builds': (
        FLOW, 'pack --target ${{ matrix.target }} --tag', 'pack --tag', TARGETS),
    'a release has the packages of 1 target': (
        FLOW, 'gate --jobs --into "$INTO" --gate test', 'gate --jobs --into "$INTO" --gate sanitize',
        TARGETS),
    'the tag names no part': (
        'core/arguments.py', 'if tag and tag.group(1):', 'if False:', STEPS),
    'a release lacks a target and nobody says it': (
        'building/pack.py', '        if missing:\n', '        zips = {each: one for each, one in zips.items() '
        'if one.is_file()}\n        if False:\n', LOST),
    'a package has the version of the last release': (
        'building/pack.py', "tag or 'none'", "'v9.9.99'", VERSION),
    'the zip of a release has other bytes than the packages': (
        'building/pack.py', 'joining.writestr(copy, packing.read(member))',
        "joining.writestr(copy, b'')", BYTES)}
FAULTS_OF = {'Linux': SHELL}
GH = '#!/bin/sh\nfor one in "$@"; do printf "%s\\n" "$one"; done > sent.txt\n'
PART = '\n[parts.%s]\nname = "%s_kit"\nfolder = "%s"\nuses = []\nthird_party = []\n\n[parts.%s.package]\nrun = [\n%s]\n'
LOCAL = '[toolchain]\nfolder = "%s"\nstore = "%s"\n'


def needed(jobs, name):
    found, left = set(), [name]
    while left:
        before = jobs[left.pop()].get('needs', [])
        new = {before} if isinstance(before, str) else set(before)
        left += new - found
        found |= new
    return found


def job_faults(jobs):
    for name in sorted(set(NEEDS) - needed(jobs, 'publish')):
        yield NEED % name + ': it does not'
    for name in (*NEEDS, 'publish'):
        if 'if' in jobs[name]:
            yield '%s: %s runs if %s' % (GREEN, name, jobs[name]['if'])
    writers = [name for name, job in jobs.items() if job.get('permissions', {}).get('contents') == 'write']
    code = [step['uses'] for step in jobs['publish']['steps'] if 'checkout' in step.get('uses', '')]
    if writers != ['publish'] or code:
        yield '%s: %s' % (WRITER, writers + code)


def project_of(draw, world, name, parts, targets):
    project = draw_project(draw, least=2, languages=('c', 'slang'))
    root = world.folder(name + '/work', project)
    config = root / '.toolchain' / 'config'
    if parts:
        table = tomllib.loads((config / 'artifacts.toml').read_text(encoding='utf-8'))
        for row, program in zip(table['artifact'], project.programs):
            row['part'] = program.name
        text = toml_text(table) + ''.join(PART % (one.name, one.name, one.folder.rpartition('/')[2],
                                                  one.name, proof_of(one)) for one in project.programs)
        put_text(config / 'artifacts.toml', text)
    for one in project.programs:
        page = root / 'docs' / 'usage' / (one.name + '.md')
        page.parent.mkdir(parents=True, exist_ok=True)
        put_text(page, '# %s\n\nIt writes a number.\n' % one.name)
    stated = root / '.toolchain' / 'project.toml'
    lines = stated.read_text(encoding='utf-8').splitlines()
    put_text(stated, '\n'.join('targets = %s' % json.dumps(targets) if line.startswith('targets = ') else line
                                for line in lines) + '\n')
    put_text(config / 'toolchain.local.toml', LOCAL % (world.tools.home.as_posix(), world.tools.store.as_posix()))
    return project, root


def packed_of(jobs_file, root, names, env, targets):
    listed = Job(jobs_file, 'jobs', root, names, env)
    passes, said = listed.step('The jobs of this project')
    claim(passes, '%s: the list of jobs: %s' % (STEPS, said))
    made, kept = {}, root.parent / 'uploads'
    kept.mkdir()
    for row in json.loads(listed.outputs()['rows']):
        for old in (root / 'build').glob('*.zip'):
            old.unlink()
        passes, said = Job(jobs_file, 'pack', root, {**names, 'matrix.target': row['target']}, env).step('Pack')
        claim(passes, '%s: Pack for %s: %s' % (STEPS, row['target'], said[-2000:]))
        for path in (root / 'build').glob('*.zip'):
            made[path.name] = path.read_bytes()
            put_data(kept / path.name, made[path.name])
    ends = sorted(target for target in targets for name in made if name.endswith('-%s.zip' % target))
    claim(ends == sorted(targets) and len(made) == len(targets), '%s: not 1 for each of %s: %s'
          % (TARGETS, ' '.join(sorted(targets)), ' '.join(sorted(made))))
    return made, kept


def written_of(draw, root, part, tag, targets):
    kept, whole = root.parent / 'uploads', part + '_kit'
    kept.mkdir()
    for target in targets:
        rows = (NOTE, SAYS % (whole, target, tag), 0o100644), ('lib/%s.txt' % draw.word(), draw.word(), 0o100644)
        put_data(kept / ('%s-%s.zip' % (whole, target)), summed(written_zip(rows)))
    return {path.name: path.read_bytes() for path in kept.iterdir()}, kept


def members(data):
    with zipfile.ZipFile(data) as held:
        return {one: held.read(one) for one in held.namelist()}


def version_faults(made, kept, targets, tag):
    for name, target in ((name, target) for name in made for target in targets if name.endswith('-%s.zip' % target)):
        said = members(kept / name).get(NOTE, b'').decode()
        if said != SAYS % (name.removesuffix('-%s.zip' % target), target, tag):
            yield '%s: %s says %s, and the tag is %s' % (VERSION, name, said, tag)


def downloaded(kept, place):
    for old in place.glob('*.zip'):
        old.unlink()
    return [Path(shutil.copy(path, place)) for path in sorted(kept.glob('*.zip'), key=Path.as_posix)]


def zip_faults(jobs_file, root, names, env, made, kept, part):
    assets = root / 'build'
    if part:
        lost = downloaded(kept, assets)[0]
        lost.unlink()
        passes, said = Job(jobs_file, 'join', root, names, env).step('Join the zips of a part')
        if passes or lost.name not in said:
            yield '%s: or it does not name %s: %s' % (LOST, lost.name, said)
        shutil.rmtree(root / 'release', ignore_errors=True)
    claim(downloaded(kept, assets), STEPS + ': no zip is kept')
    passes, said = Job(jobs_file, 'join', root, names, env).step('Join the zips of a part')
    claim(passes, '%s: the join: %s' % (STEPS, said))
    folder = root / 'release' if LINUX else assets
    held = {path.name: path for path in folder.glob('*.zip')}
    if part and not LINUX:
        held = {name: path for name, path in held.items() if name not in made}
    if not part:
        if {name: path.read_bytes() for name, path in held.items()} != made:
            yield '%s: it holds %s' % (BYTES, ' '.join(sorted(held)))
        return
    start, wanted = part + '_kit-', {}
    for name in made:
        target = name.removeprefix(start).removesuffix('.zip')
        wanted.update({'%s/%s' % (target, path): data for path, data in members(kept / name).items()})
    if list(held) != [part + '_kit.zip'] or members(held[part + '_kit.zip']) != wanted:
        yield '%s: it holds %s' % (BYTES, ' '.join(sorted(held)))


def tag_rows(draw, root, tag):
    far, notes = root.with_name('far'), 'The notes of %s.\n\n- 1 more line.' % draw.word()
    text = '%s\n\n%s' % (tag, notes)
    repository(root)
    one = committed(root, 'one')
    side = committed(root, 'two', one)
    main = committed(root, text, one, side)
    beside = committed(root, 'four', side, main)
    rows = {'a tag that is only a name': main,
            'a tag on another branch': tagged(root, tag, beside, text),
            'a tag on no merge': tagged(root, tag, side, text),
            'a tag with another name in its text': tagged(root, tag, main, 'other\n\n' + notes),
            'a tag with no notes': tagged(root, tag, main, tag)}
    names = {'heads/main': main, 'heads/far_side': committed(root, 'five', beside), 'remotes/origin/main': main}
    right = tagged(root, tag, main, text)
    configured(root, **{'remote "origin"': {'url': far.as_posix(), 'fetch': '+refs/heads/*:refs/remotes/origin/*'}})
    put_folder(root / '.git', far / '.git')
    return far, rows, right, names, notes


def tag_faults(draw, jobs_file, root, names, env, tag, aimed):
    far, rows, right, names_there, notes = tag_rows(draw, root, tag)
    chosen = {what: commit for what, commit in rows.items() if aimed in ('', NO_TAG % what)}
    for what, commit in (*draw.order(chosen.items()), ('a right tag', right)):
        for place in (root, far):
            pointed(place, 'main', {**names_there, 'tags/' + tag: commit})
        passes, said = Job(jobs_file, 'verify', root, names, env).step('The tag')
        if passes != (commit == right):
            yield '%s: %s' % (RIGHT_TAG if commit == right else NO_TAG % what, said)
    if aimed in TAGGED:
        return
    passes, said = Job(jobs_file, 'join', root, names, env).step('The notes of the tag')
    held = (root / 'release' / 'notes.txt').read_text(encoding='utf-8')
    if not passes or held.strip() != notes:
        yield '%s: it has %s: %s' % (NOTES, held, said)


def sent_faults(jobs_file, root, names, env, tag, part):
    place = root.with_name('publish') / 'work'
    put_folder(root / 'release', place / 'release')
    runner = place.parent / 'runner'
    runner.mkdir()
    put_text(runner / 'gh', GH)
    (runner / 'gh').chmod(0o755)
    names = {**names, 'github.token': 'none', 'github.repository': 'someone/work'}
    passes, said = Job(jobs_file, 'publish', place, names, env).step(
        'Publish the release with its notes and the digests of its archives')
    claim(passes, '%s: the last one: %s' % (STEPS, said))
    sent = (place / 'sent.txt').read_text(encoding='utf-8').splitlines()
    zips = sorted('release/' + path.name for path in (place / 'release').glob('*.zip'))
    title = '%s_kit v%s' % (part, tag.rpartition('-v')[2]) if part else tag
    if sent[:3] != ['release', 'create', tag] or '--verify-tag' not in sent:
        yield '%s: gh gets %s' % (TAG, sent)
    if sent[-len(zips) - 1:] != [*zips, 'release/sha256.txt']:
        yield '%s: gh gets %s' % (SUMS, sent)
    if '--notes-file' not in sent or sent[sent.index('--notes-file') + 1] != 'release/notes.txt':
        yield '%s: gh gets %s' % (NOTES, sent)
    if '--title' not in sent or sent[sent.index('--title') + 1] != title or '--latest=%s' % (
            'false' if part else 'true') not in sent:
        yield '%s: gh gets %s' % (TITLE, sent)
    right = {'%s  %s' % (hashlib.sha256((place / one).read_bytes()).hexdigest(), one[8:]) for one in zips}
    if set((place / 'release' / 'sha256.txt').read_text(encoding='utf-8').splitlines()) != right:
        yield '%s: the file differs' % SUMS


def holds(draw, world):
    tools = world.tools = world.tools.copied(world.place / 'tools')
    jobs_file = workflow_read(tools.home / '.github' / 'workflows' / 'release.yml')
    table = tomllib.loads((tools.home / 'src' / 'code' / 'toolchain.toml').read_text(encoding='utf-8'))['targets']
    here = next(name for name, row in table.items() if row['runs_on'] == [platform.system(), platform.machine()])
    system = 'linux' if 'windows' in here else 'windows'
    other = draw.pick([one for one in table if system in one])
    targets, wrong, answers = draw.order((here, other)), [*job_faults(jobs_file['jobs'])], []
    claim(not wrong, *wrong)
    for name, parts in draw.order((('whole', False), ('parts', True))[bool(world.aimed):]):
        project, root = project_of(draw, world, name, parts, targets)
        part = draw.pick(project.programs).name if parts else ''
        tag = '%sv%d.%d.%d' % (part + '-' if parts else '', draw.below(9), draw.below(9), draw.below(99))
        names = {'github.ref_name': tag}
        env = {'MC23T_LOCKS': str(tools.store), 'MC23T_MACHINE': str(tools.store)}
        if world.aimed in TAGGED:
            claim(False, *tag_faults(draw, jobs_file, root, names, env, tag, world.aimed))
        world.need_good(root, 'fetch')
        made, kept = written_of(draw, root, part, tag, targets) if world.aimed in JOINED else packed_of(
            jobs_file, root, names, env, targets)
        wrong += version_faults(made, kept, targets, tag)
        claim(not world.aimed or not wrong, *wrong)
        wrong += zip_faults(jobs_file, root, names, env, made, kept, part)
        if LINUX:
            wrong += [*tag_faults(draw, jobs_file, root, names, env, tag, world.aimed),
                      *sent_faults(jobs_file, root, names, env, tag, part)]
        answers.append([name, tag, targets])
    claim(not wrong, *wrong)
    print('bash ran each step' if LINUX else SAID)
    return repr(answers)
