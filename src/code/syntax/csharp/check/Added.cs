// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Added lists the rules that a project adds with [csharp] rules. Here is none.

	A project that has some gets a class made by csharp_program.py in place of this
	file.

===============================================================================
*/

using System;
using Microsoft.CodeAnalysis;

namespace Syntax;

public static class Added
{
	public static readonly Action<SyntaxNode, Report>[] Rules = [];
}
