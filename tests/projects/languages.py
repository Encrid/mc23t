# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""languages has 1 row for each language of the small projects. A new language
needs only a row here, and each rule then draws it.

Each program of a small project has 2 files. The part holds a number, and the
source reads it from there. So a change of 1 file must reach the program.

NOTICE   The start of each file, with the marks of the comments of the language.
SHADER   A shader writes no line. It adds its number to a buffer, and the case
         reads the buffer.
NEAR     The folders where the compiler looks for the part, one after the other.
         A second part in the first of them hides the one in the last. A
         language with no such folders has none.
built    False if no artifact makes the program: the language needs no compiler.
line     What the program of a case writes for a number. The one in C# also
         sorts and formats, and that gives the same line on each machine.
"""
import dataclasses

BAR = '=' * 79
C_NOTICE = '/*\n** SPDX-FileCopyrightText: 2026 A Holder\n**\n** SPDX-License-Identifier: AGPL-3.0-only\n*/\n\n'
SHARP_NOTICE = '// SPDX-FileCopyrightText: 2026 A Holder\n//\n// SPDX-License-Identifier: AGPL-3.0-only\n\n'
C_PART = C_NOTICE + '''/*
{bar}

{name}_part.{header} has the number that {name} writes.

{bar}
*/

#ifndef {upper}_PART_{ending}
    #define {upper}_PART_{ending}

    #include <stdint.h>

constexpr int32_t {upper}_NUMBER = {number};

#endif
'''
C_SOURCE = C_NOTICE + '''/*
{bar}

{name} writes its name and its number.

{bar}
*/

#include "{name}_part.{header}"

#include <stdio.h>

int main(void)
{{
    return (printf("{name} %d\\n", {upper}_NUMBER) < 0);
}}
'''
SHARP_PART = SHARP_NOTICE + '''/*
{bar}

	{title}Part has the number that {title} writes.

{bar}
*/

namespace {title}Space;

public static class {title}Part
{{
	public const int Number = {number};
}}
'''
SHARP_SOURCE = SHARP_NOTICE + '''/*
{bar}

	{title} writes its name and its number.

{bar}
*/

using System;
using System.Globalization;

namespace {title}Space;

public static class {title}
{{
	public static void Main()
	{{
		string[] words = ["{name}", "a", "B"];
		int number = {title}Part.Number;

		Array.Sort( words, StringComparer.CurrentCulture );
		Console.WriteLine( string.Create( CultureInfo.CurrentCulture,
			$"{name} {{number}} {{number:N1}} {{DateTime.MinValue:d}} {{words[0]}}" ) );
	}}
}}
'''
SHADER_PART = C_NOTICE + '''/*
{bar}

{name}_part has the number that {name} adds.

{bar}
*/

module {name}_part;

public static const int {upper}_NUMBER = {number};
'''
SHADER = C_NOTICE + '''/*
{bar}

{name} adds its number to each value of a buffer.

{bar}
*/

module {name};

import {name}_part;

[[vk::binding(0, 0)]]
RWStructuredBuffer<int> values;

[shader("compute")]
[numthreads(2, 1, 1)]
void add_number(uint3 id: SV_DispatchThreadID)
{{
    values[id.x] += {upper}_NUMBER;
}}
'''
PYTHON_NOTICE = '# SPDX-FileCopyrightText: 2026 A Holder\n#\n# SPDX-License-Identifier: AGPL-3.0-only\n'
PYTHON_PART = PYTHON_NOTICE + '''"""{name}_part has the number that {name} writes.
"""
{upper}_NUMBER = {number}
'''
PYTHON_SOURCE = PYTHON_NOTICE + '''"""{name} writes its name and its number.
"""
from {name}_part import {upper}_NUMBER


def main():
    print('{name} %d' % {upper}_NUMBER)


if __name__ == '__main__':
    main()
'''
NEAR = ('{folder}/near', '{folder}/far')


@dataclasses.dataclass(frozen=True)
class Language:
    name: str
    source: tuple
    part: tuple
    run: str
    line: str = '{name} {number}'
    given: str = ''
    near: tuple = ()
    built: bool = True


LANGUAGES = {row.name: row for row in (
    Language('c', ('{folder}/{name}.c', C_SOURCE), ('{folder}/far/{name}_part.h', C_PART), '"{{out}}/{name}{{exe}}"',
             near=NEAR),
    Language('cxx', ('{folder}/{name}.cpp', C_SOURCE), ('{folder}/far/{name}_part.hpp', C_PART),
             '"{{out}}/{name}{{exe}}"', near=NEAR),
    Language('csharp', ('{folder}/{title}.cs', SHARP_SOURCE), ('{folder}/{title}Part.cs', SHARP_PART),
             '"{{csharp_run}}", "{{out}}/{name}.dll"', line='{name} {number} {number:,}.0 01/01/0001 B'),
    Language('slang', ('{folder}/{name}.slang', SHADER), ('{folder}/far/{name}_part.slang', SHADER_PART),
             '"{{slang_run}}", "compute", "{{out}}/{name}.spv", "add_number", "1x1x1", "--with", "values 0 1"',
             'values {number} {next}', near=NEAR),
    Language('python', ('{folder}/{name}.py', PYTHON_SOURCE), ('{folder}/{name}_part.py', PYTHON_PART),
             '"{{python}}", "{folder}/{name}.py"', built=False))}
