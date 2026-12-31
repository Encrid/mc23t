// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	CountPage is the counts of a program at its end, in the order of their files.
	It has the form of counts.h: the path, then a count for each kind.

	Write      It takes memory.
	CountPage  It takes memory.

===============================================================================
*/

using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;

namespace Toolchain;

public sealed class CountPage( ConcurrentDictionary<(string Path, int Kind), long> kept, int kinds )
{
	private readonly KeyValuePair<(string Path, int Kind), long>[] _rows = [.. kept];

	public void Write( string path )
	{
		using FileStream file = LockedFile.Open( path );
		using StreamWriter lines = new( file );
		int row = 0;

		file.Position = file.Length;
		Array.Sort( _rows, Compare );
		while ( row < _rows.Length )
		{
			row = WriteLine( row, lines );
		}
	}

	private static int Compare( KeyValuePair<(string Path, int Kind), long> left,
		KeyValuePair<(string Path, int Kind), long> right )
	{
		int order = string.CompareOrdinal( left.Key.Path, right.Key.Path );

		return order == 0 ? left.Key.Kind.CompareTo( right.Key.Kind ) : order;
	}

	private int WriteLine( int row, StreamWriter lines )
	{
		string path = _rows[row].Key.Path;
		int at = row;

		lines.Write( path );
		for ( int kind = 0; kind < kinds; kind++ )
		{
			bool isCounted = at < _rows.Length && _rows[at].Key == (path, kind);

			lines.Write( ' ' );
			lines.Write( isCounted ? _rows[at].Value : 0L );
			at += isCounted ? 1 : 0;
		}
		Debug.Assert( at > row, "each kind of a file has a count" );
		lines.Write( '\n' );
		return at;
	}
}
