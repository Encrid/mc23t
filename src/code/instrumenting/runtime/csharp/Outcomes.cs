// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Outcomes adds the branches that ran to the file of the run. Programs of all
	languages write that file at the same time, and none of them waits. So a
	program writes only the bytes of its own branches that ran.

	Outcomes  It takes memory.
	KeepHits  A file that is open for 1 program alone would stop the others.
	          A file with no place for each branch ends the program.

===============================================================================
*/

using System;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.IO;

using Microsoft.Win32.SafeHandles;

namespace Toolchain;

public sealed class Outcomes
{
	private readonly ConcurrentBag<byte[]> _watched = [];
	private readonly string _path = Environment.GetEnvironmentVariable( "MTC_BRANCHES" ) ?? "";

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
		using SafeFileHandle file = LockedFile.OpenShared( _path );
		long size = RandomAccess.GetLength( file );

		while ( _watched.TryTake( out byte[]? hits ) )
		{
			if ( hits.Length > size )
			{
				LockedFile.TellStop( "find the places of its branches in: ", _path );
				throw new InvalidDataException( _path );
			}
			Join( file, hits );
		}
	}

	private static void Join( SafeFileHandle file, ReadOnlySpan<byte> hits )
	{
		int start = 0;

		while ( start < hits.Length )
		{
			int free = hits[start..].IndexOfAnyExcept( (byte)0 );
			int from = free < 0 ? hits.Length : start + free;
			int count = hits[from..].IndexOf( (byte)0 );

			start = count < 0 ? hits.Length : from + count;
			RandomAccess.Write( file, hits[from..start], from );
		}
		Debug.Assert( start == hits.Length, "each byte is read 1 time" );
	}
}
