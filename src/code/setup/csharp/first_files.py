# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""first_files is a small program of C# for `new`. .NET starts it from its DLL.
A namespace with only the name of the project could hide one of .NET.
"""
SOURCE = 'src/Program.cs'
RUN = ('{csharp_run}', '{out}/{name}.dll')
TEXT = '''// SPDX-FileCopyrightText: {year} {holder}
//
// SPDX-License-Identifier: {license}

/*
{bar}

	Program writes the name of the project.

{bar}
*/

using System;

namespace {title}Program;

public static class Program
{{
	public static void Main()
	{{
		Console.WriteLine( "{name}" );
	}}
}}
'''
