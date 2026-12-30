// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Probe is the part of a changed copy that its code calls.

	It is a part of each program and library there, so it holds only bytes and
	functions. Host adds the functions. Without a test program, it does nothing.

	Probe              It takes memory.
	Hits, Slots, Keys  changed_copy.py writes their real values into the copy.
	Refuse             Counts the call. RefuseSame asks for the same call
	                   again.
	Ran                The call at the place has ended. Pass gives its result.

===============================================================================
*/

using System;
using System.Collections.Generic;

namespace Toolchain;

internal static class Probe
{
	public static readonly byte[] Hits = new byte[1];
	public const int Slots = 1;
	public static readonly string[] Keys = [];
	public static readonly List<Func<string, string, bool, bool>> Asked = [];
	public static readonly List<Action<string>> Ended = [];
	public static readonly List<Action<string, int, object?>> Taken = [];
	public static readonly List<Action<object?>> Given = [];
	public static readonly List<Action<string, int, int>> Counted = [];

	public static bool Hit( int at )
	{
		Hits[at] = 1;
		return true;
	}

	public static T See<T>( int at, T value )
	{
		Hits[value is null ? at : at + 1] = 1;
		return value;
	}

	public static bool Refuse( string place, string key )
	{
		return Ask( place, key, true );
	}

	public static bool RefuseSame( string place, string key )
	{
		return Ask( place, key, false );
	}

	private static bool Ask( string place, string key, bool isNew )
	{
		foreach ( Func<string, string, bool, bool> one in Asked )
		{
			if ( one( place, key, isNew ) )
			{
				return true;
			}
		}
		return false;
	}

	public static void Ran( string place )
	{
		foreach ( Action<string> one in Ended )
		{
			one( place );
		}
	}

	public static T Pass<T>( string place, T value ) where T : allows ref struct
	{
		Ran( place );
		return value;
	}

	public static T Take<T>( string path, int kind, T value ) where T : class?
	{
		foreach ( Action<string, int, object?> one in Taken )
		{
			one( path, kind, value );
		}
		return value;
	}

	public static T Give<T>( string path, int kind, T value ) where T : class?
	{
		Count( path, kind, 0 );
		foreach ( Action<object?> one in Given )
		{
			one( value );
		}
		return value;
	}

	public static void Count( string path, int kind, int step )
	{
		foreach ( Action<string, int, int> one in Counted )
		{
			one( path, kind, step );
		}
	}
}
