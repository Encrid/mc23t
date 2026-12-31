// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Outcomes adds the branches that ran to the file of the run, under a lock.

	Outcomes  It takes memory.
	Join      The file can be longer than the bytes of 1 library, and it can be
	          shorter.

===============================================================================
*/

using System;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.IO;

namespace Toolchain;

public sealed class Outcomes
{
	private const int Part = 4096;

	private readonly ConcurrentBag<byte[]> _watched = [];
	private readonly string _path = Environment.GetEnvironmentVariable( "C23_BRANCHES" ) ?? "";

	public void Watch( byte[] hits )
	{
		_watched.Add( hits );
	}

	public void Keep()
	{
		if ( _path.Length > 0 )
		{
			KeepHits();
		}
	}

	private void KeepHits()
	{
		using FileStream file = LockedFile.Open( _path );

		while ( _watched.TryTake( out byte[]? hits ) )
		{
			Join( file, hits );
		}
	}

	private static void Join( FileStream file, byte[] hits )
	{
		Span<byte> whole = stackalloc byte[Part];
		int size = (int)long.Min( file.Length, hits.Length );

		for ( int start = 0; start < size; start += Part )
		{
			Span<byte> part = whole[..int.Min( Part, size - start )];

			file.Position = start;
			file.ReadExactly( part );
			Mix( part, hits.AsSpan( start, part.Length ) );
			file.Position = start;
			file.Write( part );
		}
		Debug.Assert( file.Length >= size, "the file keeps its size" );
	}

	private static void Mix( Span<byte> part, ReadOnlySpan<byte> hits )
	{
		for ( int at = 0; at < part.Length; at++ )
		{
			part[at] |= hits[at];
		}
	}
}
