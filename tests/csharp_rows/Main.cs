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

Rows rows = new();

while ( rows.Read() )
{
	for ( int at = 0; at < rows.Count; at++ )
	{
		Console.Out.Write( at == 0 ? "" : " " );
		Console.Out.Write( rows[at] );
	}
	Console.WriteLine();
	rows.Status = rows.Count;
}
return 0;
