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
"""
import hashlib
import json
import platform
import shutil
import tomllib
import zipfile

from projects.claims import claim
from projects.small_projects import draw_project
from projects.toml_text import toml_text
from setup.git_repository import GIT, git_done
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
          *(NO_TAG % one for one in TAGS), RIGHT_TAG, TAG, VERSION, GIT, *READABLE)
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
        'building/pack.py', 'joining.writestr(copy, packing.read(member), zipfile.ZIP_DEFLATED)',
        "joining.writestr(copy, b'', zipfile.ZIP_DEFLATED)", BYTES),
    **(SHELL if LINUX else {})}
GH = '#!/bin/sh\nfor one in "$@"; do printf "%s\\n" "$one"; done > sent.txt\n'
PART = '\n[parts.%s]\nname = "%s_kit"\nfolder = "%s"\nuses = []\nthird_party = []\n'
LOCAL = '[toolchain]\nfolder = "%s"\nstore = "%s"\n'


def needed(jobs, name):
    before = jobs[name].get('needs', [])
    before = [before] if isinstance(before, str) else before
    return {*before, *(far for one in before for far in needed(jobs, one))}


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
        text = toml_text(table) + ''.join(PART % (one.name, one.name, one.folder.rpartition('/')[2])
                                          for one in project.programs)
        (config / 'artifacts.toml').write_text(text, encoding='utf-8')
    for one in project.programs:
        page = root / 'docs' / 'usage' / (one.name + '.md')
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text('# %s\n\nIt writes a number.\n' % one.name, encoding='utf-8')
    stated = root / '.toolchain' / 'project.toml'
    lines = stated.read_text(encoding='utf-8').splitlines()
    stated.write_text('\n'.join('targets = %s' % json.dumps(targets) if line.startswith('targets = ') else line
                                for line in lines) + '\n', encoding='utf-8')
    (config / 'toolchain.local.toml').write_text(LOCAL % (world.tools.home.as_posix(), world.tools.store.as_posix()),
                                                 encoding='utf-8')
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
            (kept / path.name).write_bytes(made[path.name])
    ends = sorted(target for target in targets for name in made if name.endswith('-%s.zip' % target))
    claim(ends == sorted(targets) and len(made) == len(targets), '%s: not 1 for each of %s: %s'
          % (TARGETS, ' '.join(sorted(targets)), ' '.join(sorted(made))))
    return made, kept


def members(data):
    with zipfile.ZipFile(data) as held:
        return {one: held.read(one) for one in held.namelist()}


def version_faults(made, kept, targets, tag):
    for name, target in ((name, target) for name in made for target in targets if name.endswith('-%s.zip' % target)):
        said = members(kept / name).get('package.txt', b'').decode()
        if said != 'package %s\ntarget %s\nversion %s\n' % (name.removesuffix('-%s.zip' % target), target, tag):
            yield '%s: %s says %s, and the tag is %s' % (VERSION, name, said, tag)


def zip_faults(jobs_file, root, names, env, made, kept, part):
    assets = root / 'assets'
    if part:
        shutil.copytree(kept, assets)
        lost = next(iter(sorted(assets.iterdir())))
        lost.unlink()
        passes, said = Job(jobs_file, 'join', root, names, env).step('Join the zips of a part')
        if passes or lost.name not in said:
            yield '%s: or it does not name %s: %s' % (LOST, lost.name, said)
        shutil.rmtree(assets)
        shutil.rmtree(root / 'release', ignore_errors=True)
    shutil.copytree(kept, assets)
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


def tagged(draw, root, tag):
    far, notes = root.with_name('far'), 'The notes of %s.\n\n- 1 more line.' % draw.word()
    text = '%s\n\n%s' % (tag, notes)
    git_done(root, 'init', '-q', '-b', 'main')
    git_done(root, 'init', '-q', '--bare', far.as_posix())
    git_done(root, 'remote', 'add', 'origin', far.as_posix())
    git_done(root, 'add', '-A')
    git_done(root, 'commit', '-q', '-m', 'one')
    git_done(root, 'switch', '-q', '-c', 'side')
    git_done(root, 'commit', '-q', '--allow-empty', '-m', 'two')
    git_done(root, 'switch', '-q', 'main')
    git_done(root, 'merge', '-q', '--no-ff', '-m', text, 'side')
    git_done(root, 'switch', '-q', '-c', 'far_side', 'side')
    git_done(root, 'merge', '-q', '--no-ff', '-m', 'four', 'main')
    git_done(root, 'commit', '-q', '--allow-empty', '-m', 'five')
    git_done(root, 'switch', '-q', 'main')
    rows = {'a tag that is only a name': ('tag', '-f', tag, 'main'),
            'a tag on another branch': ('tag', '-f', '-a', '-m', text, tag, 'far_side~1'),
            'a tag on no merge': ('tag', '-f', '-a', '-m', text, tag, 'side'),
            'a tag with another name in its text': ('tag', '-f', '-a', '-m', 'other\n\n' + notes, tag, 'main'),
            'a tag with no notes': ('tag', '-f', '-a', '-m', tag, tag, 'main')}
    return far, rows, ('tag', '-f', '-a', '-m', text, tag, 'main'), notes


def tag_faults(draw, jobs_file, root, names, env, tag):
    far, rows, right, notes = tagged(draw, root, tag)
    for what, words in (*draw.order(rows.items()), ('a right tag', right)):
        git_done(root, *words)
        git_done(root, 'push', '-q', '-f', far.as_posix(), 'refs/tags/' + tag, 'main', 'far_side')
        git_done(root, 'fetch', '-q', 'origin')
        passes, said = Job(jobs_file, 'verify', root, names, env).step('The tag')
        if passes != (words == right):
            yield '%s: %s' % (RIGHT_TAG if words == right else NO_TAG % what, said)
    passes, said = Job(jobs_file, 'join', root, names, env).step('The notes of the tag')
    held = (root / 'release' / 'notes.txt').read_text(encoding='utf-8')
    if not passes or held.strip() != notes:
        yield '%s: it has %s: %s' % (NOTES, held, said)


def sent_faults(jobs_file, root, names, env, tag, part):
    place = root.with_name('publish') / 'work'
    shutil.copytree(root / 'release', place / 'release')
    runner = place.parent / 'runner'
    runner.mkdir()
    (runner / 'gh').write_text(GH, encoding='utf-8')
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
    for name, parts in draw.order((('whole', False), ('parts', True))):
        project, root = project_of(draw, world, name, parts, targets)
        part = draw.pick(project.programs).name if parts else ''
        tag = '%sv%d.%d.%d' % (part + '-' if parts else '', draw.below(9), draw.below(9), draw.below(99))
        names = {'github.ref_name': tag}
        env = {'MC23T_LOCKS': str(tools.store), 'MC23T_MACHINE': str(tools.store)}
        world.good(root, 'fetch')
        made, kept = packed_of(jobs_file, root, names, env, targets)
        wrong += version_faults(made, kept, targets, tag)
        wrong += zip_faults(jobs_file, root, names, env, made, kept, part)
        if LINUX:
            wrong += [*tag_faults(draw, jobs_file, root, names, env, tag),
                      *sent_faults(jobs_file, root, names, env, tag, part)]
        answers.append([name, tag, targets])
    claim(not wrong, *wrong)
    print('bash ran each step' if LINUX else SAID)
    return repr(answers)
