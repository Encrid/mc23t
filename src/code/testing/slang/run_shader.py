# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""run_shader runs the shaders of a case on the processor, and writes what they
wrote. A case starts it with {slang_run}.

    {slang_run} compute <file> <entry> <x>x<y>x<z>
    {slang_run} draw <file> <vertex> <file> <fragment> <count> <w>x<h>
        [--with <inputs>] [--seeds <file>]

It runs the file that the project ships, byte for byte. Several passes can
stand one after the other.

PASSES      The words of each pass, after its name.
seeds_judged
            Before the tested code, a pass fills its buffers from seed. After
            it, a pass writes a number into fault if the rule is false. A seed
            with a fault ends the run with 1.
inputs_said The digest is over all that the last pass can read, but not over
            the seed. So it shows the inputs and what the tested code answers.
main        A fault of the case or of the driver ends with 2. It is no answer.
"""
import hashlib
import sys
from pathlib import Path

from testing.slang.driver_features import lacking_in
from testing.slang.reached_places import Reached
from testing.slang.row_answers import USAGE, Refused, answer_rows, named_inputs, said
from testing.slang.shader_inputs import Inputs
from testing.slang.shader_layouts import Shader
from testing.slang.shader_passes import Compute, Draw
from testing.slang.vulkan_driver import Driver

PASSES, OPTIONS = {'compute': 3, 'draw': 6}, ('--with', '--seeds')
SEED, FAULT, LOW, DIGITS = 'seed', 'fault', 0xffffffff, 16


def passes_named(words):
    passes, options, at = [], {}, 0
    while at < len(words):
        name = words[at]
        count = PASSES.get(name, 1 if name in OPTIONS and name not in options else None)
        if count is None or at + count >= len(words):
            raise Refused('%s: write compute, draw, --with or --seeds, and its words' % name)
        if name in PASSES:
            passes.append((name, words[at + 1:at + 1 + count]))
        else:
            options[name] = words[at + 1]
        at += 1 + count
    if not passes:
        raise Refused('the case names no pass')
    return passes, options


def passes_of(driver, rows):
    shaders, found = {}, []
    for name, words in rows:
        paths = [words[0]] if name == 'compute' else [words[0], words[2]]
        for path in paths:
            if path not in shaders:
                shaders[path] = Shader(path)
                lacking_in(shaders[path], driver.features)
        if name == 'compute':
            found.append(Compute(driver, shaders[words[0]], *words[1:]))
        else:
            found.append(Draw(driver, (shaders[words[0]], words[1]), (shaders[words[2]], words[3]), *words[4:]))
    return found


def answered_by(driver, passes, reached, text):
    inputs = Inputs(driver, named_inputs(text))
    try:
        for one in passes:
            one.run_pass(inputs, reached)
        inputs.unused()
        said('\n'.join(inputs.shown_lines()))
        return 0
    finally:
        driver.release()


def inputs_said(inputs):
    whole = hashlib.sha256()
    for name in sorted(set(inputs.held) - {SEED, FAULT}):
        whole.update(name.encode() + inputs.bytes_of(name))
    return whole.hexdigest()[:DIGITS]


def seeds_judged(driver, passes, reached, given, seeds):
    digests, faults = [], 0
    if len(passes) < 2 or SEED in given or FAULT in given:
        raise Refused('a rule has a pass that makes the inputs from %s, and a last pass that writes %s' % (SEED, FAULT))
    for seed in seeds:
        inputs = Inputs(driver, {**given, SEED: [str(seed & LOW), str(seed >> 32)], FAULT: ['0']})
        for one in passes[:-1]:
            one.run_pass(inputs, reached)
        digests.append(inputs_said(inputs))
        passes[-1].run_pass(inputs, reached)
        inputs.unused()
        fault = next(line for line in inputs.shown_lines() if line.split()[0] == FAULT).split()[1:]
        if any(word != '0' for word in fault):
            faults += 1
            said('seed %d: the fault %s' % (seed, ' '.join(fault)))
        driver.release()
    said('inputs: %s' % ' '.join(digests))
    said('%d seeds' % len(digests))
    return min(faults, 1)


def run_passes(path, words):
    rows, options = passes_named(words)
    driver = Driver(path)
    said(driver.told)
    passes, reached, given = passes_of(driver, rows), Reached(driver), options.get('--with', '')
    if '--seeds' in options:
        return seeds_judged(driver, passes, reached, named_inputs(given), [int(one) for one in Path(
            options['--seeds']).read_text(encoding='utf-8').split()])
    if not answer_rows(lambda line: answered_by(driver, passes, reached, given + ';' + line)):
        return answered_by(driver, passes, reached, given)
    return 0


def main():
    try:
        status = run_passes(sys.argv[1], sys.argv[2:])
    except (Refused, OSError) as why:
        said('run_shader: %s' % why)
        status = USAGE
    sys.exit(status)
