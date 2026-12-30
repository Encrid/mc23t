// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Counts keeps what the code takes until it gives it back.

	Keep  Writes it in the form of counts.h: the path, then a count for each
	      kind.
	Take  An object counts 1 time, also if 2 calls give it back.

===============================================================================
*/

using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;

namespace Toolchain;

public static class Counts
{
	private static readonly ConcurrentDictionary<(string Path, int Kind), long> Kept = new();
	private static readonly ConcurrentDictionary<object, (string Path, int Kind)> Held =
		new( ReferenceEqualityComparer.Instance );
	private static int _slots;

	public static void Open( int slots )
	{
		_slots = int.Max( _slots, slots );
	}

	public static void Add( string path, int kind, int step )
	{
		_ = Kept.AddOrUpdate( (path, kind), step, ( _, count ) => count + step );
	}

	public static void Take( string path, int kind, object? value )
	{
		if ( value is not null )
		{
			Add( path, kind, 0 );
			Held[value] = (path, kind);
		}
	}

	public static void Give( object? value )
	{
		if ( value is not null )
		{
			_ = Held.TryRemove( value, out _ );
		}
	}

	public static void Keep()
	{
		string? path = Environment.GetEnvironmentVariable( "C23_LEAKS" );
		StringBuilder lines = new();

		if ( path is null || _slots == 0 )
		{
			return;
		}
		foreach ( (string file, int kind) in Held.Values )
		{
			Add( file, kind, 1 );
		}
		foreach ( string file in Kept.Keys.Select( one => one.Path ).Distinct() )
		{
			_ = lines.Append( file ).Append( ' ' ).AppendJoin( ' ', Enumerable.Range( 0, _slots )
				.Select( kind => Kept.GetValueOrDefault( (file, kind) ) ) ).Append( '\n' );
		}
		Write( path, lines.ToString() );
	}

	private static void Write( string path, string lines )
	{
		using FileStream file = Outcomes.OpenAlone( path );

		_ = file.Seek( 0, SeekOrigin.End );
		file.Write( Encoding.UTF8.GetBytes( lines ) );
	}
}
