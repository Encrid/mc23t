# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'shared'))

import toolset

# The caches of zig in another folder: prepared of build.py sets the variables of the caches of zig. Then zig runs a
# compile in the folder <case>/other, as a step with cwd or a test program does. The rule: each variable of the caches
# is a whole path, and the compile writes no cache of zig in <case>/other. The mode relative sets the local cache to
# its path from the root after prepared, as before.


def main():
    root, case, mode = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    build = toolset.Tools(root).view('build')
    config, values = build.prepared(argparse.Namespace(root=root, target=None, debug=False, out=None, set=[],
                                                       part=None, toolchain=True), True)
    if mode == 'relative':
        os.environ['ZIG_LOCAL_CACHE_DIR'] = 'build/zig-cache/local'
    names = ('ZIG_GLOBAL_CACHE_DIR', 'ZIG_LOCAL_CACHE_DIR')
    print('the caches are whole paths: %s' % ('yes' if all(Path(os.environ[name]).is_absolute() for name in names)
                                              else 'no'))
    other = case / 'other'
    other.mkdir(parents=True, exist_ok=True)
    (other / 'one.c').write_text('int one(void) { return 1; }\n', encoding='utf-8')
    done = subprocess.run([values['zig'], 'build-obj', 'one.c', '-lc', '-femit-bin=one.o'], cwd=other,
                          capture_output=True, text=True)
    print('the compile ends with %d' % done.returncode)
    made = sorted(path.relative_to(other).as_posix() for path in other.rglob('*') if 'zig-cache' in path.name)
    print('the caches of zig in the other folder: %s' % (', '.join(made) or 'none'))


if __name__ == '__main__':
    main()
