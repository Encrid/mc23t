# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""compiler_flags checks that no setting makes the compiler accept more.

A flag that turns a warning or a guard off hides a fault of the code, and each
other check stays green. So the code of the project gets each flag of
{language}, and no flag of WEAK. The code of others is what a [[source]]
brings, and what lies in third_party. It can have any flag, since the project
does not repair it.

WEAK     1 flag is left out: it speaks of the command, and not of the code.
SYSTEM   The compiler gives no warning for a header of such a folder. So it is
         right for the headers of others, and wrong for our own.
own_of   The settings that this project states. The flags that my_toolchain
         gives are not a choice of the project.
unfolded Replaces each list of the project that a command names, so a flag in
         a variable of a variable is seen too.
"""
import re
import tomllib

from building.project_parts import artifacts
from core.arguments import arguments
from core.folders import SOURCE
from core.report import report
from core.settings import config_of

WEAK = re.compile(r'-w|-Wno-(?!unused-command-line-argument$).+|-fno-sanitize.*|-fsanitize-recover.*|-fpermissive'
                  r'|-fno-stack-.+|-fno-ubsan.*|-U_FORTIFY_SOURCE|-D_FORTIFY_SOURCE=0')
NAMED = re.compile(r'\{([a-z_][a-z0-9_]*)(?::[^{}]*)?\}')
COMPILES = ('{source}', '{sources}')
SYSTEM = '-isystem'


def own_of(config):
    given = tomllib.loads((SOURCE / 'toolchain.toml').read_text(encoding='utf-8'))
    return {name: value for name, value in config.get('variables', {}).items() if name not in given['variables']}


def unfolded(items, own, above=()):
    found = []
    for item in items:
        named = [name for name in NAMED.findall(item) if name in own and name not in above]
        found.append(item)
        for name in named:
            value = own[name]
            found += unfolded(value if isinstance(value, list) else str(value).split(), own, above + (name,))
    return found


def placed(text, own):
    for _ in own:
        text = NAMED.sub(lambda m: own[m.group(1)] if isinstance(own.get(m.group(1)), str) else m.group(), text)
    return text


def of_others(config, own):
    return ('third_party/', *(placed(source['into'], own).rstrip('/') + '/' for source in config.get('source', [])))


def commands(kind):
    each = kind.get('each', {})
    steps = [each] if isinstance(each, dict) else each
    return [step['run'] for step in steps + kind.get('steps', []) if 'run' in step]


def flags_given(kind, artifact, own):
    written = [unfolded(run, own) for run in commands(kind)]
    return written, [placed(one, own) for one in unfolded(artifact.get('flags', []) + kind.get('flags', []), own)
                     + sum(written, [])]


def hidden(flags, others):
    found = [flag for flag in flags if WEAK.fullmatch(flag)]
    for at, flag in enumerate(flags):
        folder = flag.removeprefix(SYSTEM) or ''.join(flags[at + 1:at + 2]) if flag.startswith(SYSTEM) else None
        if folder is not None and not (folder.removeprefix('{root}/') + '/').startswith(others):
            found.append('%s %s' % (SYSTEM, folder))
    return found


def faults(config):
    own, met = own_of(config), {}
    others = of_others(config, own)
    for artifact in artifacts(config):
        mine = [text for text in artifact.get('sources', []) if not placed(text, own).startswith(others)]
        if not mine or artifact.get('kind') not in config['kinds']:
            continue
        written, flags = flags_given(config['kinds'][artifact['kind']], artifact, own)
        what = ['%s hides a fault of our own code: remove it' % flag for flag in hidden(flags, others)]
        if any(text.endswith('.c') for text in mine):
            what += ['the kind %s compiles our own C with no {language}' % artifact['kind'] for run in written
                     if 'cc' in run and set(COMPILES) & set(run) and '{language}' not in run]
        for one in what:
            met.setdefault(one, {})[artifact.get('name', '?')] = True
    return ['%s (%d artifacts, the first is %s)' % (one, len(names), min(names)) for one, names in sorted(met.items())]


def main():
    config = config_of(arguments().root)
    report(faults(config), len(artifacts(config)), 'artifacts')
