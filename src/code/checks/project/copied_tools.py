# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""copied_tools checks that a project holds no copy of a tool.

A copy can be changed, and then a rule is weaker in 1 project. A copy also gets
no repair that is made here.

ours       The code and the settings of the tools. The text of a license is
           neither: each project has its own.
code_lines The notice is no code: 2 projects can have the same holder. An
           import only says what a file uses. A line of 1 word or less, such
           as the frame of a header, is in each project.
line_runs  RUN lines of code of 1 language that follow each other. In 6
           projects, no file of their own shares 4 lines with a tool.
copy_of    A file with the bytes of ours is a copy with any name. A file that
           shares 1 run is a copy too, so a change or a part does not hide it.
           Settings have no runs: there, half of the lines count.
"""
import re
from pathlib import Path

from core.arguments import arguments
from core.file_classes import classes
from core.folders import HERE, SOURCE, holds_tools
from core.languages import language_named
from core.report import report

RUN = 4
WORD = re.compile(rb'\w+|[^\w\s]')
WORDS = re.compile(rb'\w.* \w')
IMPORT = re.compile(rb'import |from |using |# (?:include|import) ')
OURS = re.compile(r'.+\.(?:toml|def|globalconfig)')


def ours():
    paths = [path for path in sorted(SOURCE.rglob('*'), key=Path.as_posix) if path.is_file() and path.stat().st_size
             and (language_named(path.name) or OURS.fullmatch(path.name))]
    return {path.relative_to(HERE).as_posix(): path.read_bytes().replace(b'\r\n', b'\n') for path in paths}


def code_lines(data):
    lines = (b' '.join(WORD.findall(line)) for line in data.split(b'\n') if b'SPDX' not in line)
    return [line for line in lines if WORDS.search(line) and not IMPORT.match(line)]


def line_runs(path, data):
    lines = code_lines(data)
    return {(language_named(path), *lines[at:at + RUN]) for at in range(len(lines) - RUN + 1)}


def copy_of(path, data, tools, runs):
    whole = next((name for name, mine in tools.items() if data == mine), None)
    if whole or language_named(path):
        return whole or next((runs[run] for run in sorted(line_runs(path, data)) if run in runs), None)
    for name in [name for name in tools if Path(name).name == Path(path).name]:
        wanted = set(code_lines(tools[name]))
        if 2 * len(wanted.intersection(code_lines(data))) >= len(wanted) > 0:
            return name
    return None


def main():
    root = arguments().root
    if holds_tools(root):
        return report([], 0, absent='these are the tools themselves')
    tools, found = ours(), []
    runs = {run: name for name, mine in tools.items() if language_named(name) for run in line_runs(name, mine)}
    paths = list(classes(root))
    for path in paths:
        name = copy_of(path, (root / path).read_bytes().replace(b'\r\n', b'\n'), tools, runs)
        found += ['%s is a copy of %s of my_toolchain: remove it, and use {toolchain}' % (path, name)] if name else []
    return report(found, len(paths))
