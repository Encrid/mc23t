# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""csharp_program asks the C# program of this folder about the code of C#.

The program uses Roslyn, the compiler in the SDK of .NET. In its folders, check
finds faults, change writes changed copies for the tests, and both use common.
It reads 1 request and writes 1 answer. Request.cs and Answer.cs give their
keys.

program         It is in the store, so 1 is enough for all projects. Its folder
                has the digest of its files, so 2 runs that make it at the
                same time make the same bytes. The first folder that is ready
                wins. The place of the tools changes nothing in it.
rules_added     A project adds rules with the files of [csharp] rules. Each
                file has a class of its own name with the function Read, and
                can only find more faults. The names of our rules are taken.
compile_program A command of Windows ends at 32767 letters. A store with a long
                path passes that, so the paths go through a file.
fault_row       The program gives the parts of a fault, and not its text.
kept_answer     3 checks ask the same, so the first answer stays for the
                others. Only the newest answers stay, so another run can
                remove a file that is there. An answer stays only if no file
                changed while the program read it.
"""
import concurrent.futures
import contextlib
import json
import re
import subprocess
from pathlib import Path

from core import locks
from core.file_states import held_now
from core.files import files, only_newest, own_name, read_whole, sha256, write_whole
from core.folders import SOURCE, store_folder
from core.own_writes import cleared, copied_file, put_whole, text_written
from core.report import die
from core.variables import expanded

SOURCES = SOURCE / 'syntax' / 'csharp'
LIBRARIES = ('Microsoft.CodeAnalysis.dll', 'Microsoft.CodeAnalysis.CSharp.dll')
KEPT = 32
OURS = re.compile(r'Add\(\s*"((?:D|S|N|AV)\d+|recursion|data|results|adapter) ')
NONE = 'Rules => []'


def rules_added(config, values):
    root = Path(values['root'])
    paths = [root / path for path in files(root, config.get('csharp', {}).get('rules', []))]
    for path in paths:
        if OURS.search(path.read_text(encoding='utf-8')):
            die('%s: the name of a rule of the project is not D, S, N or AV with a number' % path.as_posix())
    text = (SOURCES / 'check' / 'Added.cs').read_text(encoding='utf-8')
    return paths, text.replace(NONE, 'Rules => [%s]' % ', '.join(path.stem + '.Read' for path in paths))


def program(config, values):
    more, text = rules_added(config, values)
    sources = [path for path in sorted(SOURCES.glob('*/*.cs'), key=Path.as_posix) if path.name != 'Added.cs'] + more
    argv = expanded(['{csharp_run}', '{csc}/csc.dll', '-target:exe', '{csharp}', '-optimize+', '-define:DEBUG'],
                    values)
    own = [Path(one) for one in argv if one.startswith(values['toolchain'])]
    held = held_now([*own, *sources])
    texts = [sha256(path.read_bytes()) for path in held.files]
    state = sha256(json.dumps([[one.replace(values['toolchain'], '') for one in argv], text, texts]).encode())
    folder = store_folder() / 'csharp_program' / state[:16]
    if not (folder / 'csharp_program.dll').is_file():
        folder.parent.mkdir(parents=True, exist_ok=True)
        fresh = own_name(folder)
        try:
            compile_program(argv, sources, text, fresh, values)
            held.sure()
            put_whole(fresh, folder, folder.is_dir)
        except OSError:
            if not (folder / 'csharp_program.dll').is_file():
                raise
        finally:
            cleared(fresh, sure=False)
    return folder / 'csharp_program.dll'


def compile_program(argv, sources, text, folder, values):
    folder.mkdir()
    for name in LIBRARIES:
        copied_file(Path(values['csc']) / name, folder / name)
    text_written(folder / 'Added.cs', text)
    libraries = [*values['system_libraries'], *((folder / name).as_posix() for name in LIBRARIES)]
    given = ['-r:' + path for path in libraries]
    given += ['-out:%s' % (folder / 'csharp_program.dll').as_posix(), (folder / 'Added.cs').as_posix()]
    text_written(folder / 'given.rsp', ''.join('"%s"\n' % one for one in [*given, *map(str, sources)]))
    done = subprocess.run([*argv, '@%s' % (folder / 'given.rsp').as_posix()], capture_output=True)
    if done.returncode:
        die('the program that reads C# does not compile:\n%s' % done.stdout.decode('utf-8', 'replace'))


def fault_row(fault):
    rule, _, what = fault['what'].partition(' ')
    return fault['path'], fault['line'], rule, what.replace('{name}', fault['name']).replace(
        '{count}', str(fault['count']))


def ask_csharp(config, values, request):
    return asked_program(values, request, program(config, values))


def asked_program(values, request, reader):
    root = Path(values['root']).resolve()
    given = {**request, 'references': [(root / path).as_posix() for path in request.get('references', [])]}
    done = subprocess.run([*expanded(['{csharp_run}'], values), str(reader)],
                          input=json.dumps(given).encode(), capture_output=True, cwd=root)
    if done.returncode:
        die('the code of C# cannot be read:\n%s' % done.stderr.decode('utf-8', 'replace').replace('\r\n', '\n'))
    return json.loads(done.stdout)


def answer_key(values, request, reader):
    root = Path(values['root'])
    texts = [sha256((root / path).read_bytes()) for path in request['files']]
    others = [(path, (root / path).stat().st_size, (root / path).stat().st_mtime_ns) for path in request['references']]
    return sha256(json.dumps([request, reader.as_posix(), texts, others], sort_keys=True).encode())


def kept_answer(values, request, jobs, reader):
    folder = Path(values['build']) / 'csharp_program' / 'answers'
    held = held_now([Path(values['root'], path) for path in [*request['files'], *request['references']]])
    path = folder / (answer_key(values, request, reader) + '.json')
    with locks.uses_locked(['csharp.' + path.stem[-2:]], 'the code of C#', folder / 'locks'):
        with contextlib.suppress(FileNotFoundError):
            return json.loads(read_whole(path))
        answer = json.dumps(asked_program(values, dict(request, jobs=jobs), reader))
        held.sure()
        write_whole(path, answer)
        only_newest(folder.glob('*.json'), KEPT)
        return json.loads(answer)


def ask_csharp_all(config, values, requests):
    reader, jobs = program(config, values), max(1, values['jobs'] // max(1, len(requests)))
    with concurrent.futures.ThreadPoolExecutor(values['jobs']) as pool:
        return list(pool.map(lambda one: kept_answer(values, one, jobs, reader) if one['mode'] == 'check'
                             else asked_program(values, dict(one, jobs=jobs), reader), requests))
