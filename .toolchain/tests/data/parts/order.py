# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import subprocess
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import guard

CUTS = {'kept': ('', ''), 'own-folder': ('    out = build / FOLDER\n', '    out = build / FOLDER / part\n'),
        'left-files': ('    shutil.rmtree(out, ignore_errors=True)\n    out.mkdir(parents=True)\n',
                       '    out.mkdir(parents=True, exist_ok=True)\n')}


def main():
    # The arguments: the root, the project and the folder of the case.
    root, project, case = (Path(one) for one in sys.argv[1:])
    path = root / '.toolchain' / 'tools' / 'parts.py'
    sys.path.insert(0, str(path.parent))
    for number, mode in enumerate(sys.stdin, 1):
        old, new = CUTS[mode.strip()]
        text = path.read_text(encoding='utf-8')
        if old not in text:
            print('the cut text is not in parts.py: %s' % old)
        parts = types.ModuleType('parts')
        exec(compile(text.replace(old, new) if old else text, str(path), 'exec'), parts.__dict__)
        build, seen = case / str(number), []
        (build / 'third_party').mkdir(parents=True)
        # A run that a kill ended left its file.
        (build / 'alone').mkdir()
        (build / 'alone' / 'old.a').write_text('', encoding='utf-8')

        def packed(command, **given):
            out = Path(command[command.index('--out') + 1])
            seen.append((out, sorted(one.name for one in out.iterdir())))
            (out / 'made.a').write_text('', encoding='utf-8')
            return subprocess.CompletedProcess(command, 0, '', '')
        # Windows makes no junction for a program with the guard, and the rule needs only the name.
        parts.link, parts.unlink = lambda source, place: place.mkdir(), Path.rmdir
        parts.subprocess = types.SimpleNamespace(run=packed)
        for part in ('a', 'b', 'c'):
            parts.alone(project, build, 'x86_64-linux-gnu', part)
        print('row %d:' % number)
        print('the packs use 1 folder: %s' % ('yes' if len({out for out, _ in seen}) == 1 else 'no'))
        print('each pack starts with third_party only: %s' % (
            'yes' if [names for _, names in seen] == [['third_party']] * 3 else 'no'))
        print('row %d done' % number, flush=True)


if __name__ == '__main__':
    guard.guarded(sys.argv[3])
    main()
