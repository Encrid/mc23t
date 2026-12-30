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
using System.Threading;

namespace Toolchain;

public static class Outcomes
{
	private static readonly ConcurrentBag<byte[]> Watched = [];

	public static void Watch( byte[] hits )
	{
		Watched.Add( hits );
	}

	public static void Keep()
	{
		string? path = Environment.GetEnvironmentVariable( "C23_BRANCHES" );

		if ( path is not null )
		{
			KeepHits( path );
		}
	}

	private static void KeepHits( string path )
	{
		using FileStream file = OpenAlone( path );
		byte[] whole = new byte[file.Length];

		file.ReadExactly( whole );
		foreach ( byte[] hits in Watched )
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

	public static FileStream OpenAlone( string path )
	{
		FileStream? file = null;

		while ( file is null )
		{
			try
			{
				file = new FileStream( path, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None );
			}
			catch ( IOException ) when ( File.Exists( path ) )
			{
				Thread.Sleep( 1 );
			}
		}
		return file;
	}
}
