// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Outcomes adds the branches that ran to the file of the run, under a lock.

===============================================================================
*/

using System;
using System.Collections.Concurrent;
using System.IO;

namespace Toolchain;

public sealed class Outcomes
{
	private readonly ConcurrentBag<byte[]> _watched = [];

	public void Watch( byte[] hits )
	{
		_watched.Add( hits );
	}

	public void Keep()
	{
		string? path = Environment.GetEnvironmentVariable( "C23_BRANCHES" );

		if ( path is not null )
		{
			KeepHits( path );
		}
	}

	private void KeepHits( string path )
	{
		using FileStream file = LockedFile.Open( path );
		byte[] whole = new byte[file.Length];

		file.ReadExactly( whole );
		foreach ( byte[] hits in _watched )
		{
			Join( whole, hits );
		}
		file.Position = 0;
		file.Write( whole );
	}

	private static void Join( byte[] whole, byte[] hits )
	{
		for ( int at = 0; at < int.Min( whole.Length, hits.Length ); at++ )
		{
			whole[at] |= hits[at];
		}
	}
}
