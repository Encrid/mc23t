# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""own_errors finds the errors with which a tool of this repository stopped.

A planted fault can make a tool stop by accident. Each claim is red then, and
that proves nothing. So rule.py looks for such an error in all that the tools
said.

TRACE      The lines of Python from its first place to its error. The last line of a
           traceback is the error, and it can have each name, since a library
           chooses its own ones. A list of the places where a program waits has no
           error, and it writes no comma after the number of a line. The first
           line can be cut off, and a tool that shows the output of another one
           puts spaces before each line. KeyboardInterrupt does not count: only a
           signal that somebody sends brings it.
LATER      Python tells another error after this one. Only the last one counts.
COMPILER   An error of a compiler with its file, in the forms of zig and clang, of
           C# and of Slang.
DOTNET     An error that ended the program of these tools that reads C#. All its code
           has the name space of READER, and no drawn project has it.
ours       A file of this repository, in any copy of it. A file of a drawn project
           has another name. The instrumented copy of a project stands in a
           folder `tree`, and an error there is the work of the false tool.
"""
import re

from projects.small_projects import HERE

TRACE = re.compile(r'^(?P<more>[ \t|+]*)  File "[^"\n]+", line \d+(?:, in .*)?\n(?:(?P=more)  .*\n)*'
                   r'(?P<error>(?P=more)(?!KeyboardInterrupt\b)[\w.<>]+(?:: .*)?)$', re.M)
PLACE = re.compile(r'^[ \t|+]*File "([^"\n]+)", line \d+', re.M)
LATER = re.compile(r'\n\s*\n\s*(?:During handling of the above exception|The above exception was)')
COMPILER = re.compile(r'^[ \t]*((?:[A-Za-z]:)?[^\s:("][^\n:("]*)[:(]\d+[^\n]*?: (?:fatal )?error\b.*'
                      r'|^[ \t]*(?:fatal )?error\[\w+\]: .*\n\s*--> ((?:[A-Za-z]:)?[^\n:]+):\d+.*', re.M)
DOTNET = re.compile(r'^[ \t]*Unhandled exception\. (.*)\n(?:.*\n){0,5}?(?:[ \t]*at .*(?:\n|$))+', re.M)
READER = re.compile(r'^[ \t]*at Syntax\.', re.M)
TREES, TOPS = re.compile(r'/tree[^/]*/'), ('src', 'tools')


def ours(path):
    parts = path.replace('\\', '/').split('/')
    return not TREES.search('/'.join(parts)) and any(
        part in TOPS and (HERE / '/'.join(parts[at:])).is_file() for at, part in enumerate(parts))


def own_errors(text):
    found = [one['error'].strip() for one in TRACE.finditer(text)
             if any(map(ours, PLACE.findall(one[0]))) and not LATER.match(text, one.end())]
    found += [one[1] for one in DOTNET.finditer(text) if READER.search(one[0])]
    return found + [one[0].strip() for one in COMPILER.finditer(text) if ours(one[1] or one[2])]


def wrong_end(texts, stated):
    found = [one for text in texts for one in own_errors(text)]
    other = [one for one in found if not stated or stated not in one]
    if other:
        return 'red by an error and not by its claim: %s' % other[0]
    return 'the error that the fault states did not come: %s' % stated if stated and not found else ''
