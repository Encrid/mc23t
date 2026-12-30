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
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;

namespace Toolchain;

public sealed class Counts
{
	private readonly ConcurrentDictionary<(string Path, int Kind), long> _kept = new();
	private readonly ConcurrentDictionary<object, (string Path, int Kind)> _held =
		new( ReferenceEqualityComparer.Instance );
	private int _slots;

	public void Open( int slots )
	{
		_slots = int.Max( _slots, slots );
	}

	public void Add( string path, int kind, int step )
	{
		long now = _kept.AddOrUpdate( (path, kind), step, ( _, count ) => count + step );

		Debug.Assert( now is > long.MinValue and < long.MaxValue, "the count has room" );
	}

	public void Take( string path, int kind, object? value )
	{
		if ( value is not null )
		{
			Add( path, kind, 0 );
			_held[value] = (path, kind);
		}
	}

	public void Give( object? value )
	{
		if ( value is not null )
		{
			bool isHeld = _held.TryRemove( value, out _ );

			Debug.Assert( isHeld || !_held.ContainsKey( value ), "a value that is given is not held" );
		}
	}

	public void Keep()
	{
		string? path = Environment.GetEnvironmentVariable( "C23_LEAKS" );
		List<string> lines = [];

		if ( path is null || _slots == 0 )
		{
			return;
		}
		foreach ( (string file, int kind) in _held.Values )
		{
			Add( file, kind, 1 );
		}
		Debug.Assert( _kept.Keys.All( one => one.Kind < _slots ), "each kind has a count" );
		foreach ( string file in _kept.Keys.Select( one => one.Path ).Distinct() )
		{
			lines.Add( $"{file} {string.Join( ' ', Enumerable.Range( 0, _slots )
				.Select( kind => _kept.GetValueOrDefault( (file, kind) ) ) )}\n" );
		}
		Write( path, string.Concat( lines ) );
	}

	private static void Write( string path, string lines )
	{
		using FileStream file = LockedFile.Open( path );

		file.Position = file.Length;
		file.Write( Encoding.UTF8.GetBytes( lines ) );
	}
}
