// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Makings has each `new` that has not ended, if its class gives an object to
	`base`.

	Makings  It takes memory.
	Find     The newest row of a class. It has its object already, or not yet.
	Hold     The class gives its object to `base`.
	Drop     The class disposes itself before its constructor ended.
	Finish   The object of the row, which is over. A newer row in it threw, and
	         its object stays counted.
	_newest  The number of a row. It goes with the code over an `await`, also into
	         another thread.

===============================================================================
*/

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading;

namespace Toolchain;

public sealed class Makings
{
	private readonly AsyncLocal<long> _newest = new();
	private readonly Dictionary<long, Making> _rows = [];
	private readonly Lock _lock = new();
	private long _count;

	public long Begin( Type type )
	{
		using Lock.Scope scope = _lock.EnterScope();

		_count++;
		_rows[_count] = new Making( _newest.Value, type );
		_newest.Value = _count;
		return _count;
	}

	private long Find( Type maker, bool isFull )
	{
		long at = _newest.Value;

		while ( _rows.TryGetValue( at, out Making row )
			&& (row.IsFull != isFull || !maker.IsAssignableFrom( row.Type )) )
		{
			at = row.Outer;
		}
		return at;
	}

	public void Hold( Type maker, object? held )
	{
		using Lock.Scope scope = _lock.EnterScope();
		long at = Find( maker, false );

		if ( _rows.TryGetValue( at, out Making row ) )
		{
			_rows[at] = row with { Held = held, IsFull = true };
		}
	}

	public object? Drop( Type maker )
	{
		using Lock.Scope scope = _lock.EnterScope();
		long at = Find( maker, true );

		if ( !_rows.TryGetValue( at, out Making row ) )
		{
			return null;
		}
		_rows[at] = row with { Held = null };
		return row.Held;
	}

	public object? Finish( long mark )
	{
		using Lock.Scope scope = _lock.EnterScope();
		long at = _newest.Value;

		Debug.Assert( _rows.ContainsKey( mark ), "a `new` ends 1 time" );
		while ( at > mark && _rows.Remove( at, out Making lost ) )
		{
			at = lost.Outer;
		}
		if ( !_rows.Remove( mark, out Making row ) )
		{
			return null;
		}
		_newest.Value = row.Outer;
		return row.Held;
	}
}
