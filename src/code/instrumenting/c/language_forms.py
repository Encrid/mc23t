# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""language_forms names what differs between C and C++ in a changed copy.

language   The sources whose trees the writers read.
headers    The ends of the headers of this language.
prefix     The start of the names in a header. A source of C++ can read headers
           of both languages.
own        A mark of the modules that write these forms, for the kept trees.
asked      More names that a run of the leaks looks for in a source.
walked     Finds the probes of a tree.
found      Finds the calls of a tree that need a wrapper.
worded     Writes the layer of a source in the words of the language.
top, map   The text of the probes, before and after the code of a file.
wraps      The text before and after a part of the code, for each kind of edit.
           It can hold the prefix, the number of the probe and the part.
condition  Finds a condition in the text of a file that no tree names.
"""
import dataclasses


@dataclasses.dataclass(frozen=True)
class Forms:
    language: str
    headers: tuple
    prefix: str
    own: str
    asked: tuple
    walked: object
    found: object
    worded: object
    top: str
    map: str
    wraps: dict
    condition: object
