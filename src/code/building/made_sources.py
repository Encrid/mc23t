# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""made_sources has the sources in {out}, which the build itself makes. A step of
zig waits for the output of its maker, and not for a file that the maker also
writes. So this says what each of them waits for.

need_makers   A source that is the output of an artifact needs that file in
              inputs. Else the compile can come first, or read an old file.
made_of       The made sources of 1 artifact. Such a pattern names 1 file.
need_there    A command or an artifact of inputs must have made the source by
              now. inputs can name an artifact that does not write it, so the
              text does not say that inputs is empty.
Made          What the steps of 1 build wait for. placed has the outputs that
              are sources: these go into their place at once, also if the other
              outputs wait for the end. beside has the files that an artifact
              can write beside its output, for a source that takes it.
ask_again     zig runs no step whose inputs are the same. If a file beside the
              output is gone, or is not the one that the last build read, its
              maker must run again. A new word in an input of the step does
              that.
keep          The files that this build read, for the next one.
"""
import dataclasses
import json
from pathlib import Path

from building.project_parts import artifacts
from building.step_inputs import arg, made_source, output_of, read
from core.files import sha256, write_whole
from core.own_writes import own_word, text_written
from core.report import die
from core.variables import expanded


@dataclasses.dataclass
class Made:
    placed: set = dataclasses.field(default_factory=set)
    beside: dict = dataclasses.field(default_factory=dict)


def made_of(values, artifact, mine):
    return [path for path in (made_source(values, one) for one in expanded(artifact['sources'], mine)) if path]


def need_makers(config, values):
    rows = [(artifact, *output_of(config, values, artifact)) for artifact in artifacts(config)]
    makers = {output.resolve(): mine['name'] for _, mine, output in rows}
    for artifact, mine, _ in rows:
        given = {Path(file).resolve() for file in read(artifact, mine)}
        for path in made_of(values, artifact, mine):
            full = Path(values['root'], path).resolve()
            if full in makers and full not in given:
                die('%s has the source %s, and the artifact %s makes it: name that file in inputs of %s too'
                    % (mine['name'], path, makers[full], mine['name']))


def need_there(name, root, path):
    if not (root / path).is_file():
        die('%s has the source %s, and that file is not there: run the command that makes it, or name in inputs of %s '
            'the output of an artifact that writes it' % (name, path, name))


def wanted_by(plans, makers, values):
    root, found = Path(values['root']).resolve(), Made()
    for artifact, _, mine, _ in plans:
        given = [makers.get(Path(file).resolve()) for file in read(artifact, mine)]
        for path in made_of(values, artifact, mine):
            full = (root / path).resolve()
            if full in makers:
                found.placed.add(full)
            elif given:
                for maker in given:
                    found.beside.setdefault(maker, set()).add(full)
            else:
                need_there(mine['name'], root, path)
    return found


def states_of(paths):
    return {path.as_posix(): sha256(path.read_bytes()) if path.is_file() else None for path in sorted(paths)}


def held_in(record):
    return json.loads(record.read_text(encoding='utf-8')) if record.is_file() else {}


def ask_again(mine, paths):
    if not paths:
        return
    held, now = held_in(Path(mine['work'] + '.beside')), states_of(paths)
    if None in now.values() or any(held.get(path) != state for path, state in now.items()):
        text_written(Path(mine['work'] + '.again'), own_word())


def word_of(mine):
    word = Path(mine['work'] + '.again')
    return [arg('input', word.resolve().as_posix())] if word.is_file() else []


def keep(mine, paths):
    if not paths:
        return
    record = Path(mine['work'] + '.beside')
    write_whole(record, json.dumps({**held_in(record), **states_of(paths)}, sort_keys=True))


def wait_for(steps, mine, made, inputs):
    waits = [arg('placed', maker) for maker in inputs]
    for step, source in zip(steps, mine['plain']):
        step['args'] += waits if source in made else []
    return waits if made else []
