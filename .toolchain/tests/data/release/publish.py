import glob
import os
import re
import shlex
import sys
from pathlib import Path

STEP = 'name: Publish the release with its notes and the digests of its archives'
ENV = {'TAG': 'v0.1.1', 'REPO': 'owner/repo'}
FILES = {'release/repo-v0.1.1.zip': 'zip', 'release/sha256.txt': 'sum', 'release/title.txt': 'v0.1.1\n',
         'release/latest.txt': 'true\n', 'release/notes.txt': '- the fix of the notes of a release\n'}
FLAGS = {'--repo', '--title', '--notes-file', '--latest', '--notes'}


def script_of(workflow):
    lines = Path(workflow).read_text(encoding='utf-8').splitlines()
    at = next(i for i, line in enumerate(lines) if line.strip() == '- ' + STEP or line.strip() == STEP)
    run = next(i for i in range(at, len(lines)) if lines[i].strip() == 'run: |')
    depth = len(lines[run + 1]) - len(lines[run + 1].lstrip())
    body = []
    for line in lines[run + 1:]:
        if line.strip() and len(line) - len(line.lstrip()) < depth:
            break
        body.append(line[depth:])
    return '\n'.join(body).replace('\\\n', ' ')


def words_of(script, folder):
    script = re.sub(r'\$\(cat ([^)]+)\)', lambda m: (folder / m.group(1)).read_text(encoding='utf-8').strip(), script)
    words = []
    for word in shlex.split(script):
        word = re.sub(r'\$(\w+)', lambda m: ENV[m.group(1)], word)
        matched = sorted(glob.glob(word, root_dir=folder)) if '*' in word else [word]
        words += [one.replace(os.sep, '/') for one in matched]
    return words


def gh(args, folder):
    if args[:2] != ['release', 'create']:
        return 'gh: only release create is known', 1
    tag, options, files, at = args[2], {}, [], 3
    while at < len(args):
        word = args[at]
        name, _, value = word.partition('=')
        if name in FLAGS and not value:
            options[name], at = args[at + 1], at + 2
            continue
        options[name] = value or 'true'
        if not word.startswith('--'):
            files.append(word)
        at += 1
    if 'true' == options.get('--notes-from-tag') and '--repo' in options:
        return 'using `--notes-from-tag` with `--repo` is not supported', 1
    if 'true' == options.get('--notes-from-tag') and not (folder / '.git').exists():
        return 'unable to read the tag: not a git repository', 1
    notes = options.get('--notes-file')
    if notes and not (folder / notes).is_file():
        return 'open %s: no such file' % notes, 1
    missing = [name for name in files if not (folder / name).is_file()]
    if missing:
        return 'no matches found for %s' % ' '.join(missing), 1
    text = (folder / notes).read_text(encoding='utf-8').strip() if notes else options.get('--notes', '')
    return ('release %s: title %s, latest %s, notes %s, files %s'
            % (tag, options.get('--title'), options.get('--latest'), text, ' '.join(Path(f).name for f in files))), 0


def main():
    workflow, folder = sys.argv[1], Path(sys.argv[2])
    for name, text in FILES.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding='utf-8')
    words = words_of(script_of(workflow), folder)
    if words[0] != 'gh':
        raise SystemExit('the step runs %s, and not gh' % words[0])
    line, status = gh(words[1:], folder)
    print(line)
    sys.exit(status)


if __name__ == '__main__':
    main()
