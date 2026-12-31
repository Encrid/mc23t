// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Counts keeps what the code takes until it gives it back.

	Keep    It takes memory.
	Counts  It takes memory.
	Take    An object counts 1 time, also if 2 calls give it back.

===============================================================================
*/

using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;

namespace Toolchain;

public sealed class Counts
{
	private readonly ConcurrentDictionary<(string Path, int Kind), long> _kept = new();
	private readonly ConcurrentDictionary<object, (string Path, int Kind)> _held =
		new( ReferenceEqualityComparer.Instance );
	private readonly string _path = Environment.GetEnvironmentVariable( "C23_LEAKS" ) ?? "";
	private int _slots;

	public void Open( int slots )
	{
		_slots = int.Max( _slots, slots );
	}

	public void Add( string path, int kind, int step )
	{
		long now = _kept.AddOrUpdate( (path, kind), static ( _, one ) => one,
			static ( _, count, one ) => count + one, step );

		Debug.Assert( now is > long.MinValue and < long.MaxValue, "the count has room" );
	}

	public void Take( string path, int kind, object? value )
	{
		if ( value is not null )
		{
			Give( value );
			Add( path, kind, _held.TryAdd( value, (path, kind) ) ? 1 : 0 );
		}
	}

	public void Give( object? value )
	{
		if ( value is not null && _held.TryRemove( value, out (string Path, int Kind) one ) )
		{
			Add( one.Path, one.Kind, -1 );
		}
	}

	public void Keep()
	{
		if ( _path.Length > 0 && _slots > 0 )
		{
			new CountPage( _kept, _slots ).Write( _path );
		}
	}
}
