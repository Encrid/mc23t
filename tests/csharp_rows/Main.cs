// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	The program of the rows for testing/runtime/csharp. say writes its words, and
	hold takes an object that nobody gives back.

===============================================================================
*/

using System;
using Toolchain;

return Rows.Run( words =>
{
	Console.WriteLine( string.Join( ' ', words ) );
	return words.Length;
} );
