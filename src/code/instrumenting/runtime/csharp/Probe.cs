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
	Enter              A lambda ran that the code reads as a tree.
	Keep               `a ??= b` ended. A variable of the copy has the place that
	                   counts. Turn gives b, after its first argument ran.
	Take, Give         Counts knows an object again. A structure is a copy each
	                   time, so its type stands for it.
	Own                The outer object exists, so it can own what it got.
	Doubt              No line shows who frees the object. If it stays, the report
	                   names the place.
	Begin              A `new` starts, and its class can own an object through
	                   `base`. Finish gives what `new` gave.
	Lend               An object goes into `base`. Drop frees it, since the class
	                   disposes itself in its constructor.
	GetName            It takes memory.
	IsNothing          A call that gives null or only zeros took nothing.
	Load               A file with counts is there. .NET starts a library
	                   before Host can listen, so Host reads Loaded then.
	Hear               The code takes something, and nobody listens: the
	                   program that loaded this library is not ours. So the
	                   library says it itself, 1 time. It takes memory.
	Open               As in LockedFile, which no library has. It takes memory.
	TakeScope          A structure that lives only on the stack.

===============================================================================
*/

using System;
using System.Collections.Generic;
using System.IO;
using System.Threading;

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
	public static readonly List<Action<string, object?>> Doubted = [];
	public static readonly List<Func<Type, long>> Begun = [];
	public static readonly List<Action<Type, string, object?>> Lent = [];
	public static readonly List<Action<Type>> Dropped = [];
	public static readonly List<Action<long>> Finished = [];
	public static readonly List<string> Loaded = [];

	private static readonly string Into = Environment.GetEnvironmentVariable( "C23_LEAKS" ) ?? "";
	private static int _told;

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

	public static T Enter<T>( int at, T value )
	{
		Hits[at + 1] = 1;
		return value;
	}

	public static T Keep<T>( bool _, T value, int at )
	{
		Hits[at] = 1;
		return value;
	}

	public static T Turn<T>( bool _, T value )
	{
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

	private static bool IsNothing<T>( T value )
	{
		return EqualityComparer<T>.Default.Equals( value, default );
	}

	public static T Take<T>( string path, int kind, T value )
	{
		return IsNothing( value ) ? value : TakeNew( path, kind, value );
	}

	public static T TakeNew<T>( string path, int kind, T value )
	{
		AddTaken( path, kind, GetName( value ) );
		return value;
	}

	public static T TakeScope<T>( string path, int kind, T value ) where T : allows ref struct
	{
		AddTaken( path, kind, typeof( T ) );
		return value;
	}

	public static T TakeNewScope<T>( string path, int kind, T value ) where T : allows ref struct
	{
		return TakeScope( path, kind, value );
	}

	public static T Give<T>( string path, int kind, T value )
	{
		AddGiven( path, kind, GetName( value ) );
		return value;
	}

	public static T GiveScope<T>( string path, int kind, T value ) where T : allows ref struct
	{
		AddGiven( path, kind, typeof( T ) );
		return value;
	}

	private static object? GetName<T>( T value )
	{
		return value is ValueType ? value.GetType() : value;
	}

	private static void AddTaken( string path, int kind, object? name )
	{
		Hear( path );
		foreach ( Action<string, int, object?> one in Taken )
		{
			one( path, kind, name );
		}
	}

	private static void AddGiven( string path, int kind, object? name )
	{
		Count( path, kind, 0 );
		Free( name );
	}

	private static void Free( object? name )
	{
		foreach ( Action<object?> one in Given )
		{
			one( name );
		}
	}

	public static T Own<T>( T owner, object? freed )
	{
		Free( freed );
		return owner;
	}

	public static T Doubt<T>( string place, T value ) where T : class?
	{
		foreach ( Action<string, object?> one in Doubted )
		{
			one( place, value );
		}
		return value;
	}

	public static long Begin( Type type )
	{
		long mark = 0;

		foreach ( Func<Type, long> one in Begun )
		{
			mark = one( type );
		}
		return mark;
	}

	public static bool Lend( Type maker, string place, object? freed )
	{
		foreach ( Action<Type, string, object?> one in Lent )
		{
			one( maker, place, freed );
		}
		return true;
	}

	public static void Drop( Type maker )
	{
		foreach ( Action<Type> one in Dropped )
		{
			one( maker );
		}
	}

	public static T Finish<T>( long mark, T value ) where T : allows ref struct
	{
		foreach ( Action<long> one in Finished )
		{
			one( mark );
		}
		return value;
	}

	public static T Gain<T>( string path, int kind, T value )
	{
		Count( path, kind, IsNothing( value ) ? 0 : 1 );
		return value;
	}

	public static T Lose<T>( string path, int kind, T value )
	{
		Count( path, kind, IsNothing( value ) ? 0 : -1 );
		return value;
	}

	public static void Load( string path )
	{
		Loaded.Add( path );
		Count( path, 0, 0 );
	}

	private static void Hear( string path )
	{
		if ( Counted.Count > 0 || Into.Length == 0 || Interlocked.Exchange( ref _told, 1 ) != 0 )
		{
			return;
		}
		using StreamWriter lines = new( Open() );

		lines.Write( "unheard " );
		lines.Write( path );
		lines.Write( '\n' );
	}

	private static FileStream Open()
	{
		while ( true )
		{
			try
			{
				return new FileStream( Into, FileMode.Append, FileAccess.Write, FileShare.None );
			}
			catch ( IOException ) when ( File.Exists( Into ) )
			{
				Thread.Sleep( 1 );
			}
		}
	}

	public static void Count( string path, int kind, int step )
	{
		if ( step > 0 )
		{
			Hear( path );
		}
		foreach ( Action<string, int, int> one in Counted )
		{
			one( path, kind, step );
		}
	}
}
