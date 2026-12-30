// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Probe is the part of a changed copy that its code calls.

	It is a part of each program and library there, so it holds only bytes and
	functions. Host sets the functions. Without a test program, it does nothing.

	Hits, Slots, Keys  csharp_rewriter.py writes their real values into the copy.
	Refuse             Counts the call. RefuseSame asks for the same call again.


===============================================================================
*/

#nullable disable
#pragma warning disable CS0649
namespace Toolchain;

internal static class Probe
{
	public static readonly byte[] Hits = new byte[1];
	public const int Slots = 1;
	public const string Keys = "";
	public static System.Func<string, string, bool, bool> Asked;
	public static System.Action<string, int, object> Taken;
	public static System.Action<object> Given;
	public static System.Action<string, int, int> Counted;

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

	public static bool Refuse( string call, string key )
	{
		return Asked is not null && Asked( call, key, true );
	}

	public static bool RefuseSame( string call, string key )
	{
		return Asked is not null && Asked( call, key, false );
	}

	public static T Take<T>( string path, int kind, T value )
	{
		Taken?.Invoke( path, kind, value );
		return value;
	}

	public static T Give<T>( string path, int kind, T value )
	{
		Counted?.Invoke( path, kind, 0 );
		Given?.Invoke( value );
		return value;
	}

	public static void Count( string path, int kind, int step )
	{
		Counted?.Invoke( path, kind, step );
	}
}
